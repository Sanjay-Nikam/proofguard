"""HTTP API for the bundled ProofGuard business examples."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any, AsyncIterator, Callable, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from tree_sitter import Language, Node, Parser
import tree_sitter_typescript

from .finance_ir import UnsupportedSyntax, _check_tree_limits, insert_positive_amount_guard, parse_finance
from .models import Verdict, VerificationReport
from .order_verifier import _terminal_guard, parse_order, verify_order
from .quota_verifier import _expiry_guard, parse_quota, verify_quota
from .spike_cli import verify_finance

Domain = Literal["finance", "subscription", "order_state"]
RequestedDomain = Literal["auto", "finance", "subscription", "order_state"]
ROOT = Path(__file__).resolve().parents[3]
MAX_CODE_BYTES = 15 * 1024
CACHE_SIZE = 128
HEARTBEAT_SECONDS = 10.0

PRESET_METADATA: tuple[tuple[str, str, Domain, str, str], ...] = (
    ("finance-01", "Negative transfer", "finance",
     "A transfer accepts a nonpositive amount.", "finance_01_negative_transfer.ts"),
    ("subscription-01", "Expired plan", "subscription",
     "A quota request ignores the plan expiration day.", "subscription_01_expired_plan.ts"),
    ("order-01", "Cancelled to refunded", "order_state",
     "An order permits a transition from a terminal state.", "order_01_cancelled_to_refunded.ts"),
)


class VerifyRequest(BaseModel):
    code: str
    domain: RequestedDomain = "auto"
    include_fuzzer: bool = False
    include_edge_checks: bool = False


@dataclass(frozen=True)
class Preset:
    id: str
    title: str
    domain: Domain
    description: str
    filename: str
    code: str

    def public(self) -> dict[str, str]:
        return {"id": self.id, "title": self.title, "domain": self.domain,
                "description": self.description, "code": self.code}


def _load_presets() -> tuple[Preset, ...]:
    return tuple(Preset(identifier, title, domain, description, filename,
                        (ROOT / "benchmarks" / "dev" / filename).read_text(encoding="utf-8"))
                 for identifier, title, domain, description, filename in PRESET_METADATA)


def _example_shape(code: str) -> tuple | None:
    """Compare known example syntax independently of formatting and comments."""
    root = Parser(Language(tree_sitter_typescript.language_typescript())).parse(code.encode("utf-8")).root_node
    if root.has_error:
        return None
    try:
        _check_tree_limits(root)
    except UnsupportedSyntax:
        return None

    def shape(node: Node) -> tuple | None:
        if node.type in {"comment", ";"}:
            return None
        if not node.children:
            return node.type, node.text
        children = tuple(value for child in node.children if (value := shape(child)) is not None)
        return node.type, children

    return shape(root)


def _replace_example(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError("Bundled example changed; update its documented variants")
    return source.replace(old, new, 1)


def _load_variants(presets: tuple[Preset, ...]) -> dict[tuple, Preset]:
    finance, quota, order = presets
    finance_fixed = insert_positive_amount_guard(finance.code)
    quota_fixed = _expiry_guard(quota.code)
    order_fixed = _terminal_guard(order.code)
    # Every executable variant is derived from a bundled local example.
    variants = [
        finance, replace(finance, code=finance_fixed),
        replace(finance, code=_replace_example(
            finance.code, "  if (amount > senderBalance) {",
            "  if (amount < 0) return { ok: false, senderBalance, receiverBalance };\n  if (amount > senderBalance) {")),
        quota, replace(quota, code=quota_fixed),
        replace(quota, code=_replace_example(quota_fixed, "currentDay > planExpiresDay", "currentDay >= planExpiresDay")),
        order, replace(order, code=order_fixed),
        replace(order, code=_replace_example(order.code,
            'nextStatus === "REFUNDED") return true;', 'nextStatus === "PAID") return true;')),
    ]
    result = {_example_shape(item.code): item for item in variants}
    if None in result or len(result) != len(variants):
        raise ValueError("Example variants must have distinct valid syntax")
    return result


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.presets = _load_presets()
    app.state.variants = _load_variants(app.state.presets)
    app.state.slots = asyncio.Semaphore(2)
    app.state.cache = OrderedDict()
    app.state.inflight = {}
    yield
    if app.state.inflight:
        await asyncio.gather(*tuple(app.state.inflight.values()), return_exceptions=True)


app = FastAPI(title="ProofGuard", lifespan=lifespan)


def _deno_ready() -> bool:
    executable = shutil.which("deno")
    if executable is None:
        return False
    try:
        result = subprocess.run([executable, "--version"], capture_output=True, text=True,
                                encoding="utf-8", timeout=2.5, check=False,
                                env={**os.environ, "PYTHONUTF8": "1"})
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {"status": "ok", "domains": ["finance", "subscription", "order_state"],
            "deno_ready": await asyncio.to_thread(_deno_ready)}


@app.get("/api/presets")
async def presets(request: Request) -> list[dict[str, str]]:
    return [preset.public() for preset in request.app.state.presets]


def _prepare(payload: VerifyRequest, request: Request) -> Preset | VerificationReport:
    if len(payload.code.encode("utf-8")) > MAX_CODE_BYTES:
        raise HTTPException(status_code=413, detail="Code exceeds 15 KiB")
    if payload.include_fuzzer or payload.include_edge_checks:
        raise HTTPException(status_code=501, detail="Boundary checks are not available")
    preset = request.app.state.variants.get(_example_shape(payload.code))
    if preset is None:
        return VerificationReport(
            verdict=Verdict.UNSUPPORTED_CONSTRUCT,
            reason="This snippet is outside the supported example variants.",
        )
    if payload.domain not in ("auto", preset.domain):
        raise HTTPException(status_code=422, detail="Domain does not match the example")
    # Parse the trusted example variant before starting the verification task.
    {"finance": parse_finance, "subscription": parse_quota, "order_state": parse_order}[preset.domain](preset.code)
    return preset


def _run(preset: Preset, progress: Callable[[str], None] | None) -> VerificationReport:
    verifier = {"finance": verify_finance, "subscription": verify_quota, "order_state": verify_order}[preset.domain]
    return verifier(preset.code, preset.filename, progress=progress)


def _key(payload: VerifyRequest) -> tuple[str, str, bool]:
    digest = hashlib.sha256(payload.code.encode("utf-8")).hexdigest()
    return digest, payload.domain, payload.include_fuzzer


async def _compute(request: Request, key: tuple[str, str, bool], preset: Preset,
                   progress: Callable[[str], None] | None) -> VerificationReport:
    state = request.app.state
    try:
        async with state.slots:
            result = await asyncio.to_thread(_run, preset, progress)
        if result.verdict in {Verdict.COUNTEREXAMPLE_PROVEN, Verdict.VERIFIED_BOUNDED}:
            state.cache[key] = result
            state.cache.move_to_end(key)
            if len(state.cache) > CACHE_SIZE:
                state.cache.popitem(last=False)
        return result
    finally:
        state.inflight.pop(key, None)


async def _get_report(request: Request, payload: VerifyRequest, preset: Preset,
                      progress: Callable[[str], None] | None = None) -> tuple[VerificationReport, str]:
    state = request.app.state
    key = _key(payload)
    if key in state.cache:
        state.cache.move_to_end(key)
        if progress:
            progress("cache_hit")
        return state.cache[key], "HIT"
    if key in state.inflight:
        task, cache_status = state.inflight[key], "COALESCED"
        if progress:
            progress("waiting")
    else:
        task = asyncio.create_task(_compute(request, key, preset, progress))
        state.inflight[key] = task
        cache_status = "MISS"
    return await asyncio.shield(task), cache_status


@app.post("/api/verify", response_model=VerificationReport)
async def verify(payload: VerifyRequest, request: Request, response: Response) -> VerificationReport:
    preset = _prepare(payload, request)
    if isinstance(preset, VerificationReport):
        response.headers["X-Cache"] = "BYPASS"
        return preset
    result, cache_status = await _get_report(request, payload, preset)
    response.headers["X-Cache"] = cache_status
    return result


def _event(name: str, data: Any) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False, separators=(',', ':'))}\n\n"


@app.post("/api/verify/stream")
async def verify_stream(payload: VerifyRequest, request: Request) -> StreamingResponse:
    preset = _prepare(payload, request)

    async def events() -> AsyncIterator[str]:
        if isinstance(preset, VerificationReport):
            yield _event("complete", {"cache": "BYPASS", "report": preset.model_dump(mode="json")})
            return
        yield _event("ast_parse", {"domain": preset.domain})
        queue: asyncio.Queue[str] = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def progress(stage: str) -> None:
            loop.call_soon_threadsafe(queue.put_nowait, stage)

        task = asyncio.create_task(_get_report(request, payload, preset, progress))
        next_stage: asyncio.Task[str] | None = None
        try:
            while True:
                while not queue.empty():
                    yield _event(queue.get_nowait(), {"status": "started"})
                if task.done():
                    break
                next_stage = asyncio.create_task(queue.get())
                done, _ = await asyncio.wait(
                    {task, next_stage}, timeout=HEARTBEAT_SECONDS,
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if next_stage in done:
                    yield _event(next_stage.result(), {"status": "started"})
                else:
                    next_stage.cancel()
                    await asyncio.gather(next_stage, return_exceptions=True)
                    if not done:
                        yield ": ping\n\n"
            result, cache_status = await task
            yield _event("complete", {"cache": cache_status, "report": result.model_dump(mode="json")})
        finally:
            if next_stage is not None and not next_stage.done():
                next_stage.cancel()
                await asyncio.gather(next_stage, return_exceptions=True)
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"})


# Serve the built demo from the API origin when a frontend build is available.
web_dist = ROOT / "apps" / "web" / "dist"
if web_dist.is_dir():
    app.mount("/", StaticFiles(directory=web_dist, html=True), name="web")
