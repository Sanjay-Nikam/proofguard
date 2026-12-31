"""End-to-end checks of the real ProofGuard MCP stdio server."""

import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "services" / "mcp_server" / "server.py"
FINANCE = ROOT / "benchmarks" / "dev" / "finance_01_negative_transfer.ts"
TOOLS = {
    "verify_typescript_business_logic",
    "list_proofguard_presets",
    "check_proofguard_health",
}


@asynccontextmanager
async def session_from_other_directory(tmp_path):
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER)],
        cwd=str(tmp_path),
        encoding="utf-8",
    )
    with (tmp_path / "mcp-stderr.txt").open("w", encoding="utf-8") as stderr:
        async with stdio_client(params, errlog=stderr) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session


async def call_json(session, name, arguments=None):
    result = await session.call_tool(name, arguments or {})
    assert not result.isError, result.content
    assert result.structuredContent is not None, result.content
    return result.structuredContent


def test_mcp_initializes_and_lists_tools(tmp_path):
    async def check():
        async with session_from_other_directory(tmp_path) as session:
            result = await session.list_tools()
            assert {tool.name for tool in result.tools} == TOOLS

    asyncio.run(check())


def test_mcp_health_and_presets(tmp_path):
    async def check():
        async with session_from_other_directory(tmp_path) as session:
            health = await call_json(session, "check_proofguard_health")
            assert health == {
                "status": "ok",
                "domains": ["finance", "subscription", "order_state"],
                "deno_ready": True,
            }
            presets = await call_json(session, "list_proofguard_presets")
            examples = presets["result"]
            assert len(examples) == 3
            assert {item["domain"] for item in examples} == set(health["domains"])
            assert all(item["title"] and item["code"] for item in examples)

    asyncio.run(check())


def test_mcp_confirms_finance_and_returns_verified_patch(tmp_path):
    async def check():
        async with session_from_other_directory(tmp_path) as session:
            report = await call_json(session, "verify_typescript_business_logic", {
                "code": FINANCE.read_text(encoding="utf-8"), "domain": "finance",
            })
            assert report["verdict"] == "COUNTEREXAMPLE_PROVEN", report
            assert report["counterexample"]["sandbox_confirmed"] is True
            assert report["counterexample"]["inputs"]["amount"] <= 0
            assert report["patch"]["liveness_witnesses_passed"] >= 2
            assert report["generated_vitest"]
            assert report["metrics"]["solver_status"] == "SAT_BUG"
            assert report["model_assumptions"]

    asyncio.run(check())


def test_mcp_verifies_fixed_and_rejects_unsupported(tmp_path):
    source = FINANCE.read_text(encoding="utf-8")
    fixed = source.replace(
        "  if (amount > senderBalance) {",
        "  if (amount <= 0) return { ok: false, senderBalance, receiverBalance };\n"
        "  if (amount > senderBalance) {",
        1,
    )

    async def check():
        async with session_from_other_directory(tmp_path) as session:
            safe = await call_json(session, "verify_typescript_business_logic", {"code": fixed})
            assert safe["verdict"] == "VERIFIED_BOUNDED"
            assert safe["metrics"]["solver_status"] == "UNSAT_SAFE"
            unsupported = await call_json(session, "verify_typescript_business_logic", {
                "code": "export async function example() { return fetch('example'); }",
            })
            assert unsupported["verdict"] == "UNSUPPORTED_CONSTRUCT"
            assert unsupported["reason"]

    asyncio.run(check())


def test_mcp_enforces_utf8_payload_limit(tmp_path):
    async def check():
        async with session_from_other_directory(tmp_path) as session:
            report = await call_json(session, "verify_typescript_business_logic", {"code": "é" * 8000})
            assert report["verdict"] == "UNSUPPORTED_CONSTRUCT"
            assert "15 KiB" in report["reason"]

    asyncio.run(check())


def test_mcp_stdout_contains_only_json_rpc(tmp_path):
    async def check():
        with (tmp_path / "raw-stderr.txt").open("wb") as stderr:
            process = await asyncio.create_subprocess_exec(
                sys.executable, str(SERVER), cwd=tmp_path,
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=stderr,
            )

            async def send(message):
                process.stdin.write((json.dumps(message) + "\n").encode("utf-8"))
                await process.stdin.drain()

            async def response(identifier):
                while True:
                    line = await asyncio.wait_for(process.stdout.readline(), timeout=20)
                    assert line, "Server closed stdout before responding"
                    frame = json.loads(line.decode("utf-8"))
                    assert frame["jsonrpc"] == "2.0"
                    if frame.get("id") == identifier:
                        assert "error" not in frame, frame
                        return frame

            try:
                await send({
                    "jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05", "capabilities": {},
                        "clientInfo": {"name": "stdio-test", "version": "1"},
                    },
                })
                await response(1)
                await send({"jsonrpc": "2.0", "method": "notifications/initialized"})
                await send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
                result = await response(2)
                assert {tool["name"] for tool in result["result"]["tools"]} == TOOLS
                process.stdin.close()
                rest = await asyncio.wait_for(process.stdout.read(), timeout=10)
                for line in rest.splitlines():
                    assert json.loads(line.decode("utf-8"))["jsonrpc"] == "2.0"
                await asyncio.wait_for(process.wait(), timeout=10)
            finally:
                if process.returncode is None:
                    process.kill()
                    await process.wait()

    asyncio.run(check())

