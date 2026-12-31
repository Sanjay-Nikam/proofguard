"""HTTP API for the bundled ProofGuard business examples."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from contextlib import asynccontextmanager
import hashlib
import json
from typing import Any, AsyncIterator, Callable

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .models import Verdict, VerificationReport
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
    yield
    if app.state.inflight:
        await asyncio.gather(*tuple(app.state.inflight.values()), return_exceptions=True)


app = FastAPI(title="ProofGuard", lifespan=lifespan)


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
