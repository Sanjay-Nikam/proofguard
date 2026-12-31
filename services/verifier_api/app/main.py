"""HTTP API for the bundled ProofGuard business examples."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from contextlib import asynccontextmanager
import hashlib
import json
import math
import os
from typing import Any, AsyncIterator, Awaitable, Callable

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import UploadFile
from pathlib import Path
from pydantic import BaseModel

from .models import Verdict, VerificationReport
from .custom_rules import CustomVerificationReport, pipeline_status, verify_custom
from .github_loader import fetch_github_file
from .verification_service import (
    ROOT, CodeTooLarge, DomainMismatch, Preset, RequestedDomain, _load_presets,
    _load_variants, deno_ready, prepare_verification, run_verification,
)

CACHE_SIZE = 128
HEARTBEAT_SECONDS = 10.0


class VerifyRequest(BaseModel):
    code: str
    domain: RequestedDomain = "auto"
    include_fuzzer: bool = False
    include_edge_checks: bool = False


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.presets = _load_presets()
    app.state.variants = _load_variants(app.state.presets)
    app.state.slots = asyncio.Semaphore(2)
    app.state.cache = OrderedDict()
    app.state.inflight = {}
    app.state.custom_tasks = set()
    yield
    if app.state.inflight:
        await asyncio.gather(*tuple(app.state.inflight.values()), return_exceptions=True)
    if app.state.custom_tasks:
        await asyncio.gather(*tuple(app.state.custom_tasks), return_exceptions=True)


app = FastAPI(title="ProofGuard", lifespan=lifespan)


class GitHubFetchRequest(BaseModel):
    url: str


@app.post("/api/github/fetch")
async def github_fetch(payload: GitHubFetchRequest) -> dict[str, str | int]:
    return await fetch_github_file(payload.url)


class VerificationDeadlineExceeded(TimeoutError):
    pass


def verifier_timeout_seconds() -> float:
    try:
        value = float(os.environ.get("VERIFIER_TIMEOUT_SECONDS", "10"))
        return value if math.isfinite(value) and value > 0 else 10.0
    except ValueError:
        return 10.0


async def run_custom_with_deadline(request: Request, code: str, invariant: str,
                                   progress: Callable[[str], None] | None) -> VerificationReport:
    state = request.app.state
    started = False

    async def compute() -> VerificationReport:
        nonlocal started
        async with state.slots:
            started = True
            return await asyncio.to_thread(verify_custom, code, invariant, progress=progress)

    # A timed-out request must not release its slot while the worker is still running.
    task = asyncio.create_task(compute())
    state.custom_tasks.add(task)

    def finished(done: asyncio.Task) -> None:
        state.custom_tasks.discard(done)
        if not done.cancelled():
            done.exception()

    task.add_done_callback(finished)
    try:
        return await asyncio.wait_for(asyncio.shield(task), timeout=verifier_timeout_seconds())
    except TimeoutError as exc:
        if not started:
            task.cancel()
        raise VerificationDeadlineExceeded("Custom verification timed out. Try a simpler function or increase VERIFIER_TIMEOUT_SECONDS.") from exc
    except asyncio.CancelledError:
        if not started:
            task.cancel()
        raise


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {"status": "ok", "domains": ["finance", "subscription", "order_state"],
            "deno_ready": await asyncio.to_thread(deno_ready)}


@app.get("/api/presets")
async def presets(request: Request) -> list[dict[str, str]]:
    return [preset.public() for preset in request.app.state.presets]


def _prepare(payload: VerifyRequest, request: Request) -> Preset | VerificationReport:
    if payload.include_fuzzer or payload.include_edge_checks:
        raise HTTPException(status_code=501, detail="Boundary checks are not available")
    try:
        return prepare_verification(payload.code, payload.domain, request.app.state.variants)
    except CodeTooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except DomainMismatch as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _key(payload: VerifyRequest) -> tuple[str, str, bool]:
    digest = hashlib.sha256(payload.code.encode("utf-8")).hexdigest()
    return digest, payload.domain, payload.include_fuzzer


async def _compute(request: Request, key: tuple[str, str, bool], preset: Preset,
                   progress: Callable[[str], None] | None) -> VerificationReport:
    state = request.app.state
    try:
        async with state.slots:
            result = await asyncio.to_thread(run_verification, preset, progress)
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


def stream_response(domain: str, operation: Callable[[Callable[[str], None]], Awaitable[tuple[VerificationReport, str]]],
                    *, detailed: bool = False) -> StreamingResponse:
    async def events() -> AsyncIterator[str]:
        yield _event("ast_parse", {"domain": domain, "status": "running"} if detailed else {"domain": domain})
        last_stage = "ast_parse"
        queue: asyncio.Queue[str] = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def progress(stage: str) -> None:
            loop.call_soon_threadsafe(queue.put_nowait, stage)

        task = asyncio.create_task(operation(progress))
        next_stage: asyncio.Task[str] | None = None
        try:
            while True:
                while not queue.empty():
                    last_stage = queue.get_nowait()
                    yield _event(last_stage, {"status": "running" if detailed else "started"})
                if task.done():
                    break
                next_stage = asyncio.create_task(queue.get())
                done, _ = await asyncio.wait(
                    {task, next_stage}, timeout=HEARTBEAT_SECONDS,
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if next_stage in done:
                    last_stage = next_stage.result()
                    yield _event(last_stage, {"status": "running" if detailed else "started"})
                else:
                    next_stage.cancel()
                    await asyncio.gather(next_stage, return_exceptions=True)
                    if not done:
                        yield ": ping\n\n"
            try:
                result, cache_status = await task
            except Exception as exc:
                if not detailed:
                    raise
                reason = (str(exc) if isinstance(exc, VerificationDeadlineExceeded)
                          else "Verification could not complete. Please try again.")
                result = CustomVerificationReport(
                    verdict=Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason=reason,
                    fix_unavailable_reason=reason,
                    pipeline=pipeline_status(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, last_stage),
                )
                cache_status = "BYPASS"
            if detailed and isinstance(result, CustomVerificationReport):
                for stage, status in result.pipeline.items():
                    yield _event("stage_status", {"stage": stage, "status": status})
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



@app.post("/api/verify/stream")
async def verify_stream(payload: VerifyRequest, request: Request) -> StreamingResponse:
    preset = _prepare(payload, request)
    if isinstance(preset, VerificationReport):
        async def bypass() -> AsyncIterator[str]:
            yield _event("complete", {"cache": "BYPASS", "report": preset.model_dump(mode="json")})
        return StreamingResponse(bypass(), media_type="text/event-stream",
                                 headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"})
    async def operation(progress: Callable[[str], None]) -> tuple[VerificationReport, str]:
        return await _get_report(request, payload, preset, progress)
    return stream_response(preset.domain, operation)


CUSTOM_MAX_BYTES = 50 * 1024


class CustomRequest(BaseModel):
    code: str
    invariant: str = ""
    language: str = "typescript"


@app.post("/api/verify/custom")
async def verify_custom_endpoint(request: Request) -> Response:
    content_type = request.headers.get("content-type", "").lower()
    if content_type.startswith("multipart/form-data"):
        async with request.form() as form:
            upload = form.get("file")
            if not isinstance(upload, UploadFile):
                raise HTTPException(400, "Select a TypeScript file.")
            if not upload.filename or Path(upload.filename).suffix.lower() != ".ts":
                raise HTTPException(400, "Only .ts files are supported.")
            data = await upload.read(CUSTOM_MAX_BYTES + 1)
            if len(data) > CUSTOM_MAX_BYTES:
                raise HTTPException(413, "File exceeds 50 KiB.")
            try:
                code = data.decode("utf-8-sig")
            except UnicodeDecodeError as exc:
                raise HTTPException(400, "File must be UTF-8 text.") from exc
            invariant = form.get("invariant", "")
            language = form.get("language", "typescript")
            if not isinstance(invariant, str) or not isinstance(language, str):
                raise HTTPException(422, "Invariant and language must be text.")
            payload = CustomRequest(code=code, invariant=invariant, language=language)
    else:
        try:
            payload = CustomRequest.model_validate(await request.json())
        except (ValueError, TypeError) as exc:
            raise HTTPException(422, "Expected code, invariant and language.") from exc
    if payload.language.lower() not in {"typescript", "ts"}:
        raise HTTPException(400, "Only TypeScript is supported.")
    if len(payload.code.encode("utf-8")) > CUSTOM_MAX_BYTES:
        raise HTTPException(413, "Code exceeds 50 KiB.")
    if not payload.code.strip():
        raise HTTPException(422, "Code is required.")

    async def operation(progress: Callable[[str], None] | None) -> tuple[VerificationReport, str]:
        report = await run_custom_with_deadline(request, payload.code, payload.invariant, progress)
        return report, "MISS"

    if "text/event-stream" in request.headers.get("accept", ""):
        return stream_response("custom", operation, detailed=True)
    try:
        report, _ = await operation(None)
    except VerificationDeadlineExceeded as exc:
        raise HTTPException(504, str(exc)) from exc
    from fastapi.responses import JSONResponse
    return JSONResponse(report.model_dump(mode="json"))


# Serve the built demo from the API origin when a frontend build is available.
web_dist = ROOT / "apps" / "web" / "dist"
if web_dist.is_dir():
    app.mount("/", StaticFiles(directory=web_dist, html=True), name="web")
