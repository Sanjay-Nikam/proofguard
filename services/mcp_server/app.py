"""ProofGuard's stdio MCP entrypoint."""

from __future__ import annotations

import asyncio
from functools import lru_cache
import logging
import multiprocessing
import os
from pathlib import Path
import sys
from typing import Any
import warnings

# Keep diagnostics off the JSON-RPC stream, including third-party warnings.
logging.basicConfig(stream=sys.stderr, level=logging.WARNING, force=True)
logging.captureWarnings(True)
warnings.simplefilter("default")
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")

# A project-local Deno can live alongside the selected Python interpreter.
python_bin = Path(sys.executable).resolve().parent
if (python_bin / ("deno.exe" if os.name == "nt" else "deno")).is_file():
    os.environ["PATH"] = str(python_bin) + os.pathsep + os.environ.get("PATH", "")

from mcp.server.fastmcp import FastMCP

from services.verifier_api.app.models import Verdict, VerificationReport
from services.verifier_api.app.verification_service import (
    CodeTooLarge,
    DomainMismatch,
    RequestedDomain,
    _load_presets,
    _load_variants,
    deno_ready,
    prepare_verification,
    run_verification,
)

mcp = FastMCP("proofguard-mcp")
slots = asyncio.Semaphore(2)


@lru_cache(maxsize=1)
def _examples():
    presets = _load_presets()
    return presets, _load_variants(presets)


@mcp.tool()
async def verify_typescript_business_logic(code: str, domain: RequestedDomain = "auto") -> dict[str, Any]:
    """Verify a supported TypeScript business-logic example with Z3 and Deno."""
    try:
        _, variants = _examples()
        prepared = prepare_verification(code, domain, variants)
    except (CodeTooLarge, DomainMismatch) as exc:
        prepared = VerificationReport(verdict=Verdict.UNSUPPORTED_CONSTRUCT, reason=str(exc))
    if isinstance(prepared, VerificationReport):
        return prepared.model_dump(mode="json")
    async with slots:
        report = await asyncio.to_thread(run_verification, prepared, None)
    return report.model_dump(mode="json")


@mcp.tool()
def list_proofguard_presets() -> list[dict[str, str]]:
    """List the three bundled development examples and their TypeScript source."""
    presets, _ = _examples()
    return [preset.public() for preset in presets]


@mcp.tool()
async def check_proofguard_health() -> dict[str, Any]:
    """Report available business domains and whether Deno is ready."""
    return {
        "status": "ok",
        "domains": ["finance", "subscription", "order_state"],
        "deno_ready": await asyncio.to_thread(deno_ready),
    }


def main() -> None:
    # Windows GUI Python avoids allocating a console for spawned solver workers
    # when the MCP host itself runs without a console.
    if os.name == "nt":
        worker_python = Path(sys.executable).with_name("pythonw.exe")
        if worker_python.is_file():
            multiprocessing.set_executable(str(worker_python))
    mcp.run(transport="stdio")


