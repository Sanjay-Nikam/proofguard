"""Run ordinary Deno examples for the modeled finance arithmetic subset.

This is a local example runner, not a hardened sandbox for arbitrary code.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
from typing import Any

from .finance_ir import parse_finance


class ConcreteExecutionError(RuntimeError):
    """A local TypeScript example could not be evaluated."""


def run_finance_cases(source: str, cases: list[dict[str, Any]]) -> list[Any]:
    function = parse_finance(source)
    arguments = [[case[name] for name in function.parameters] for case in cases]
    payload = json.dumps(arguments, allow_nan=False)
    probe = (
        'import { transferFunds } from "./target.ts";\n'
        f"const cases: number[][] = {payload};\n"
        "const results = cases.map((args) => {\n"
        "  try { return { result: transferFunds(args[0], args[1], args[2]) }; }\n"
        "  catch (error) { return { error: String(error) }; }\n"
        "});\n"
        "console.log(JSON.stringify(results));\n"
    )
    # The function's parameter order is reflected in the supplied argument arrays.
    with tempfile.TemporaryDirectory(prefix="proofguard-finance-") as directory:
        root = Path(directory)
        (root / "target.ts").write_text(source, encoding="utf-8")
        (root / "probe.ts").write_text(probe, encoding="utf-8")
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        try:
            result = subprocess.run(
                ["deno", "run", (root / "probe.ts").resolve().as_posix()],
                cwd=root, env=env, capture_output=True, text=True,
                encoding="utf-8", timeout=2.5, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ConcreteExecutionError(str(exc)) from exc
        if result.returncode:
            raise ConcreteExecutionError(result.stderr.strip() or "Deno failed")
        try:
            records = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise ConcreteExecutionError("Deno did not return valid JSON") from exc
        if not isinstance(records, list) or len(records) != len(cases):
            raise ConcreteExecutionError("Deno returned an unexpected number of results")
        if any(not isinstance(record, dict) or "result" not in record for record in records):
            raise ConcreteExecutionError(f"TypeScript example failed: {records!r}")
        return [record["result"] for record in records]
