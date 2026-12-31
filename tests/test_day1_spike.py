"""Real Z3 and Deno checks for the bounded finance example."""

import math
import os
from pathlib import Path
import subprocess
import time

import pytest

from services.sandbox_runner import tagged_json
from services.verifier_api.app.finance_ir import insert_positive_amount_guard
from services.verifier_api.app.finance_probe import run_finance_cases
from services.verifier_api.app.models import Verdict
from services.verifier_api.app.spike_cli import verify_finance
from services.verifier_api.app.z3_engine import run_in_worker, solve_finance

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "benchmarks" / "dev" / "finance_01_negative_transfer.ts"


@pytest.fixture
def source() -> str:
    return BENCHMARK.read_text(encoding="utf-8")


def test_buggy_example_is_confirmed_and_patch_reverified(source: str) -> None:
    report = verify_finance(source)
    assert report.verdict == Verdict.COUNTEREXAMPLE_PROVEN
    assert report.counterexample is not None
    assert report.counterexample.sandbox_confirmed is True
    assert report.counterexample.inputs["amount"] <= 0
    assert report.counterexample.observed["ok"] is True
    assert report.patch is not None
    assert report.patch.liveness_witnesses_passed >= 2
    assert report.generated_vitest
    patched = solve_finance(report.patch.source)
    assert patched["status"] == "UNSAT_SAFE"
    assert len(patched["witnesses"]) >= 2
    inputs = report.counterexample.inputs
    assert run_finance_cases(report.patch.source, [inputs])[0] == {
        "ok": False, "senderBalance": inputs["senderBalance"],
        "receiverBalance": inputs["receiverBalance"],
    }


def test_safe_example_is_bounded_verified(source: str) -> None:
    report = verify_finance(insert_positive_amount_guard(source))
    assert report.verdict == Verdict.VERIFIED_BOUNDED
    assert report.metrics.solver_status == "UNSAT_SAFE"
    assert report.metrics.liveness_witnesses >= 2
    assert report.counterexample is None


def test_unmodeled_loop_is_reported(source: str) -> None:
    loop = source.replace("if (amount > senderBalance)", "while (amount > senderBalance)")
    assert verify_finance(loop).verdict == Verdict.UNSUPPORTED_CONSTRUCT


def test_tagged_json_round_trips_in_deno() -> None:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    result = subprocess.run(
        ["deno", "run", (ROOT / "tests" / "fixtures" / "tagged_roundtrip.ts").as_posix()],
        capture_output=True, text=True, encoding="utf-8", timeout=2.5, env=env, check=True,
    )
    lines = result.stdout.splitlines()
    assert lines[0] == "noise"
    values = tagged_json.loads(lines[-1])
    numbers = values["values"]
    assert math.isnan(numbers[0])
    assert numbers[1:3] == [float("inf"), float("-inf")]
    assert math.copysign(1, numbers[3]) == -1
    assert numbers[4] is tagged_json.UNDEFINED
    again = tagged_json.loads(tagged_json.dumps(values))
    assert math.isnan(again["values"][0])
    assert again["values"][4] is tagged_json.UNDEFINED


def test_stalled_worker_is_terminated() -> None:
    started = time.monotonic()
    result = run_in_worker(time.sleep, (10,), timeout=0.2)
    assert result["status"] == "UNKNOWN"
    assert "timed out" in result["reason"]
    assert time.monotonic() - started < 5
