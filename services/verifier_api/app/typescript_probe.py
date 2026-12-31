"""Batched concrete execution for modeled pure TypeScript functions."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
from typing import Any

from .finance_probe import ConcreteExecutionError
from .mini_ssa import Program


def run_program_cases(source: str, program: Program, cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    arguments = [
        [{key: case[name] for key, name in arg.items()} if isinstance(arg, dict) else case[arg]
         for arg in program.arguments]
        for case in cases
    ]
    payload = json.dumps(arguments, allow_nan=False, ensure_ascii=True)
    name = json.dumps(program.name)
    probe = f"""
import * as target from "./target.ts";
const fn = (target as unknown as Record<string, (...args: unknown[]) => unknown>)[{name}];
const cases: unknown[][] = {payload};
const results = cases.map((args) => {{
  try {{
    const value = fn(...args);
    const rejected = value === null || value === undefined || value === false ||
      (typeof value === "object" && value !== null &&
       ["ok", "allowed", "valid"].some((key) =>
         key in value && (value as Record<string, unknown>)[key] === false));
    return {{ outcome: rejected ? "REJECTED" : "ACCEPTED", value: value ?? null }};
  }} catch (_) {{
    return {{ outcome: "REJECTED", value: null }};
  }}
}});
console.log(JSON.stringify(results));
"""
    with tempfile.TemporaryDirectory(prefix="proofguard-cases-") as directory:
        root = Path(directory)
        (root / "target.ts").write_text(source, encoding="utf-8")
        (root / "probe.ts").write_text(probe, encoding="utf-8")
        try:
            result = subprocess.run(
                ["deno", "run", "--no-check", "--no-config", "--no-prompt", str(root / "probe.ts")],
                cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=2.5, check=False,
                env={**os.environ, "PYTHONUTF8": "1"},
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ConcreteExecutionError(str(exc)) from exc
        if result.returncode:
            raise ConcreteExecutionError(result.stderr.strip() or "Deno failed")
        try:
            records = json.loads(result.stdout)
        except (ValueError, TypeError) as exc:
            raise ConcreteExecutionError("Deno did not return JSON") from exc
        if not isinstance(records, list) or len(records) != len(cases) or any(
            not isinstance(record, dict) or record.get("outcome") not in {"ACCEPTED", "REJECTED"}
            or "value" not in record for record in records
        ):
            raise ConcreteExecutionError("Deno returned an invalid result")
        return records
