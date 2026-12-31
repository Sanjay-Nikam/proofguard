"""Business-rule checks for the standalone order and quota models."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from services.verifier_api.app.models import Verdict
from services.verifier_api.app.order_verifier import _solve_order, verify_order
from services.verifier_api.app.quota_verifier import _solve_quota, verify_quota
from services.verifier_api.app.subscription_quota import QuotaRequest, is_quota_eligible
from services.verifier_api.app.z3_engine import run_in_worker

ROOT = Path(__file__).resolve().parents[1]
ORDER = ROOT / "benchmarks" / "dev" / "order_01_cancelled_to_refunded.ts"
FINANCE = ROOT / "benchmarks" / "dev" / "finance_01_negative_transfer.ts"
QUOTA = ROOT / "benchmarks" / "dev" / "subscription_01_expired_plan.ts"
BAD_LINE = '  if (currentStatus === "CANCELLED" && nextStatus === "REFUNDED") return true;\n'


@pytest.fixture
def order_source() -> str:
    return ORDER.read_text(encoding="utf-8")


def test_order_counterexample_and_patch(order_source: str) -> None:
    report = verify_order(order_source, ORDER.name)
    assert report.verdict == Verdict.COUNTEREXAMPLE_PROVEN
    assert report.counterexample is not None
    assert report.counterexample.sandbox_confirmed
    assert report.counterexample.inputs == {"currentStatus": "CANCELLED", "nextStatus": "REFUNDED"}
    assert report.patch is not None
    assert report.patch.liveness_witnesses_passed == 2
    assert run_in_worker(_solve_order, (report.patch.source,))["status"] == "UNSAT_SAFE"


def test_safe_order_is_bounded_verified(order_source: str) -> None:
    report = verify_order(order_source.replace(BAD_LINE, ""), ORDER.name)
    assert report.verdict == Verdict.VERIFIED_BOUNDED
    assert report.metrics.liveness_witnesses == 2


def test_early_return_overrides_later_branch(order_source: str) -> None:
    source = order_source.replace(BAD_LINE, '  if (currentStatus === "CANCELLED") return false;\n' + BAD_LINE)
    assert verify_order(source, ORDER.name).verdict == Verdict.VERIFIED_BOUNDED


@pytest.mark.parametrize("literal", ["", "UNLISTED", "__PG_OTHER_STR__"])
def test_unlisted_state_is_not_ignored(order_source: str, literal: str) -> None:
    line = f"  if (currentStatus === {json.dumps(literal)}) return true;\n"
    source = order_source.replace(BAD_LINE, "").replace("boolean {\n", "boolean {\n" + line, 1)
    report = verify_order(source, ORDER.name)
    assert report.verdict == Verdict.COUNTEREXAMPLE_PROVEN
    assert report.counterexample is not None
    assert report.counterexample.inputs["currentStatus"] == literal
    assert report.patch is None


def test_order_loop_is_unmodeled(order_source: str) -> None:
    source = order_source.replace('if (currentStatus === "CREATED")', 'while (currentStatus === "CREATED")')
    assert verify_order(source, ORDER.name).verdict == Verdict.UNSUPPORTED_CONSTRUCT


@pytest.mark.parametrize("path", [FINANCE, ORDER, QUOTA], ids=["finance", "order", "quota"])
def test_cli_on_development_examples(path: Path) -> None:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    result = subprocess.run([sys.executable, "-m", "services.verifier_api.app.spike_cli", str(path)],
                            cwd=ROOT, env=env, capture_output=True, text=True,
                            encoding="utf-8", timeout=20, check=True)
    report = json.loads(result.stdout)
    assert report["verdict"] == "COUNTEREXAMPLE_PROVEN"
    assert report["counterexample"]["sandbox_confirmed"] is True
    assert report["patch"]["liveness_witnesses_passed"] == 2


@pytest.mark.parametrize(("requested", "maximum", "day", "expiry", "expected"), [
    (1, 1, 10, 10, True), (0, 5, 10, 10, False), (6, 5, 10, 10, False),
    (1, 5, 11, 10, False),
])
def test_subscription_quota_boundaries(requested: int, maximum: int, day: int,
                                      expiry: int, expected: bool) -> None:
    request = QuotaRequest("team", requested, maximum, day, expiry)
    assert is_quota_eligible(request) is expected

@pytest.fixture
def quota_source() -> str:
    return QUOTA.read_text(encoding="utf-8")


def test_quota_counterexample_and_patch(quota_source: str) -> None:
    report = verify_quota(quota_source, QUOTA.name)
    assert report.verdict == Verdict.COUNTEREXAMPLE_PROVEN
    assert report.counterexample is not None
    assert report.counterexample.sandbox_confirmed
    assert report.counterexample.inputs["currentDay"] > report.counterexample.inputs["planExpiresDay"]
    assert report.patch is not None
    assert report.patch.liveness_witnesses_passed == 2
    assert run_in_worker(_solve_quota, (report.patch.source,))["status"] == "UNSAT_SAFE"


def test_safe_quota_is_bounded_verified(quota_source: str) -> None:
    source = quota_source.replace("boolean {\n", "boolean {\n  if (currentDay > planExpiresDay) return false;\n", 1)
    report = verify_quota(source, QUOTA.name)
    assert report.verdict == Verdict.VERIFIED_BOUNDED
    assert report.metrics.liveness_witnesses == 2


def test_quota_other_string_is_distinct_from_literal(quota_source: str) -> None:
    source = quota_source.replace(
        'if (tier !== "starter" && tier !== "team" && tier !== "enterprise_global") return false;',
        'if (tier === "__PG_OTHER_STR__") return false;',
    ).replace("boolean {\n", "boolean {\n  if (currentDay > planExpiresDay) return false;\n", 1)
    report = verify_quota(source, QUOTA.name)
    assert report.verdict == Verdict.COUNTEREXAMPLE_PROVEN
    assert report.counterexample is not None
    assert report.counterexample.inputs["tier"] not in {"starter", "team", "enterprise_global", "__PG_OTHER_STR__"}
    assert report.patch is None
