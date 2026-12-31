"""Custom business-rule API and verification tests."""

import json
from pathlib import Path
import shutil

import pytest
from fastapi.testclient import TestClient

from services.verifier_api.app.main import app
from services.verifier_api.app.models import Verdict
from upload_fixtures import write_upload_fixtures

SAFE = """
export function total(price: number, count: number) {
  if (price < 0 || count <= 0) return null;
  return price * count;
}
"""
BUGGY = SAFE.replace("price < 0 || ", "")
RULE = "result >= 0"


@pytest.fixture
def client():
    with TestClient(app) as instance:
        yield instance


def test_custom_verified_and_confirmed_fix(client):
    response = client.post("/api/verify/custom", json={"code": SAFE, "invariant": RULE, "language": "typescript"})
    assert response.status_code == 200
    assert response.json()["verdict"] == "VERIFIED_BOUNDED", response.text
    response = client.post("/api/verify/custom", json={"code": BUGGY, "invariant": RULE, "language": "ts"})
    report = response.json()
    assert report["verdict"] == "COUNTEREXAMPLE_PROVEN", report
    assert report["counterexample"]["sandbox_confirmed"]
    assert report["patch"] and report["patch"]["liveness_witnesses_passed"] == 2, report
    fixed = client.post("/api/verify/custom", json={"code": report["patch"]["source"], "invariant": RULE})
    assert fixed.json()["verdict"] == "VERIFIED_BOUNDED", fixed.text


def test_multipart_and_stream(client):
    response = client.post("/api/verify/custom", files={"file": ("total.ts", SAFE.encode(), "text/plain")},
                           data={"invariant": RULE, "language": "typescript"},
                           headers={"Accept": "text/event-stream"})
    assert response.status_code == 200
    assert response.headers["x-accel-buffering"] == "no"
    events = [frame.splitlines() for frame in response.text.strip().split("\n\n")]
    assert events[0][0] == "event: ast_parse"
    assert events[-1][0] == "event: complete"
    report = json.loads(events[-1][1].removeprefix("data: "))["report"]
    assert report["verdict"] == "VERIFIED_BOUNDED"


def test_custom_file_size_and_extension(client):
    response = client.post("/api/verify/custom", files={"file": ("large.ts", b"x" * 51201)},
                           data={"invariant": RULE})
    assert response.status_code == 413
    response = client.post("/api/verify/custom", files={"file": ("example.py", b"print(1)")},
                           data={"invariant": RULE})
    assert response.status_code == 400
    response = client.post("/api/verify/custom", json={"code": "é" * 25601, "invariant": RULE})
    assert response.status_code == 413


def test_custom_object_rule(client):
    source = """
export function adjust(input: { balance: number; delta: number }) {
  if (input.delta < 0) return null;
  return { balance: input.balance + input.delta };
}
"""
    response = client.post("/api/verify/custom", json={
        "code": source, "invariant": "result.balance >= input.balance",
    })
    assert response.json()["verdict"] == "VERIFIED_BOUNDED", response.text


def test_invalid_rule_is_reported(client):
    response = client.post("/api/verify/custom", json={"code": SAFE, "invariant": "result +"})
    assert response.json()["verdict"] == "UNSUPPORTED_CONSTRUCT"

def test_custom_object_fix_is_reverified(client):
    source = """
export function increment(balance: number, delta: number) {
  if (delta === 0) return null;
  return { ok: true, balance: balance + delta };
}
"""
    response = client.post("/api/verify/custom", json={
        "code": source, "invariant": "result.balance >= input.balance",
    })
    report = response.json()
    assert report["verdict"] == "COUNTEREXAMPLE_PROVEN", report
    assert report["patch"], report
    fixed = client.post("/api/verify/custom", json={
        "code": report["patch"]["source"], "invariant": "result.balance >= input.balance",
    })
    assert fixed.json()["verdict"] == "VERIFIED_BOUNDED"


def test_execution_failure_returns_inconclusive(client, monkeypatch):
    from services.verifier_api.app import custom_rules
    from services.verifier_api.app.finance_probe import ConcreteExecutionError

    def unavailable(*args, **kwargs):
        raise ConcreteExecutionError("Execution timed out")

    monkeypatch.setattr(custom_rules, "run_program_cases", unavailable)
    response = client.post("/api/verify/custom", json={"code": SAFE, "invariant": RULE})
    assert response.status_code == 200
    assert response.json()["verdict"] == "INCONCLUSIVE_SOLVER_UNKNOWN"
    assert "timed out" in response.json()["reason"]


def test_language_and_rule_are_explicit(client):
    response = client.post("/api/verify/custom", json={"code": SAFE, "invariant": RULE, "language": "python"})
    assert response.status_code == 400
    response = client.post("/api/verify/custom", json={"code": SAFE, "invariant": "result.unknown > 0"})
    assert response.json()["verdict"] == "UNSUPPORTED_CONSTRUCT"

WALLET = """
/**
 * @ensures result >= 0
 * @ensures result <= balance
 */
export function processWalletWithdrawal(
  balance: number, amount: number, dailyUsed: number, dailyLimit: number, tier: number
) {
  if (amount <= 0 || dailyUsed + amount > dailyLimit) return balance;
  const fee = tier === 1 ? 5 : tier === 2 ? 0 : 15;
  const totalDebit = amount + fee;
  const newBalance = balance - totalDebit;
  return newBalance;
}
"""


def test_wallet_withdrawal_annotations_and_verified_fix(client):
    from services.verifier_api.app.mini_ssa import parse_program
    from services.verifier_api.app.typescript_probe import run_program_cases

    response = client.post("/api/verify/custom", json={"code": WALLET})
    report = response.json()
    assert report["verdict"] == "COUNTEREXAMPLE_PROVEN", report
    assert report["counterexample"]["sandbox_confirmed"]
    assert report["fix_available"] is True and report["fix_unavailable_reason"] is None
    fix = report["suggested_fix"]
    assert fix == report["patch"] and fix["unified_diff"]
    assert "newBalance" in fix["source"] and "if (" in fix["source"]
    inputs = {"balance": 500, "amount": 100, "dailyUsed": 0, "dailyLimit": 1000, "tier": 2}
    source = fix["source"]
    result = run_program_cases(source, parse_program(source, "custom"), [inputs])[0]
    assert result == {"outcome": "ACCEPTED", "value": 400}
    verified = client.post("/api/verify/custom", json={"code": source}).json()
    assert verified["verdict"] == "VERIFIED_BOUNDED", verified
    assert verified["fix_available"] is False


def test_custom_fix_status_in_stream_and_unavailable_reason(client):
    source = "export function f(x: number) { return x === 0 ? null : x; }"
    response = client.post("/api/verify/custom", json={"code": source, "invariant": "result >= 0"},
                           headers={"Accept": "text/event-stream"})
    frames = [frame.splitlines() for frame in response.text.strip().split("\n\n")]
    report = json.loads(frames[-1][1].removeprefix("data: "))["report"]
    assert report["verdict"] == "COUNTEREXAMPLE_PROVEN", report
    assert report["fix_available"] is False
    assert report["suggested_fix"] is None and report["fix_unavailable_reason"]


def custom_stream(client, code, invariant=""):
    response = client.post("/api/verify/custom", json={"code": code, "invariant": invariant},
                           headers={"Accept": "text/event-stream"})
    assert response.status_code == 200, response.text
    assert response.headers["x-accel-buffering"] == "no"
    events = []
    for frame in response.text.strip().split("\n\n"):
        lines = frame.splitlines()
        if lines[0].startswith("event: "):
            events.append((lines[0][7:], json.loads(lines[1][6:])))
    assert events[-1][0] == "complete"
    report = events[-1][1]["report"]
    statuses = [data for event, data in events if event == "stage_status"]
    assert [item["stage"] for item in statuses] == [
        "ast_parse", "z3_solve", "deno_confirm", "patch_verify", "complete"]
    assert {item["stage"]: item["status"] for item in statuses} == report["pipeline"]
    return report


def test_wallet_stream_fix_and_reverification_status(client):
    report = custom_stream(client, WALLET)
    assert report["verdict"] == "COUNTEREXAMPLE_PROVEN", report
    assert report["pipeline"] == {"ast_parse": "passed", "z3_solve": "counterexample",
                                  "deno_confirm": "passed", "patch_verify": "passed", "complete": "skipped"}
    assert report["fix_available"] is True
    assert report["suggested_fix"] == report["patch"]
    assert report["suggested_fix"]["source"] and report["suggested_fix"]["unified_diff"]
    source = report["suggested_fix"]["source"]
    from services.verifier_api.app.mini_ssa import parse_program
    from services.verifier_api.app.typescript_probe import run_program_cases
    result = run_program_cases(source, parse_program(source, "custom"), [
        {"balance": 500, "amount": 100, "dailyUsed": 0, "dailyLimit": 1000, "tier": 2}])[0]
    assert result == {"outcome": "ACCEPTED", "value": 400}
    fixed = custom_stream(client, source)
    assert fixed["verdict"] == "VERIFIED_BOUNDED", fixed
    assert set(fixed["pipeline"].values()) == {"passed"}


@pytest.mark.parametrize("source", [
    "export function f(x: number) { for (let i = 0; i < x; i++) {} return x; }",
    "export function f(x: number) { return (x; }",
])
def test_custom_stream_error_stops_pipeline(client, source):
    report = custom_stream(client, source, RULE)
    assert report["verdict"] == "UNSUPPORTED_CONSTRUCT", report
    assert report["pipeline"] == {"ast_parse": "error", "z3_solve": "skipped", "deno_confirm": "skipped",
                                  "patch_verify": "skipped", "complete": "skipped"}
    assert report["fix_available"] is False
    assert report["suggested_fix"] is None and report["fix_unavailable_reason"]


@pytest.fixture
def upload_files(tmp_path: Path):
    directory = tmp_path / "uploads"
    try:
        yield write_upload_fixtures(directory)
    finally:
        if directory.exists():
            shutil.rmtree(directory)


def post_upload(client, path, *, stream=True, invariant=""):
    with path.open("rb") as file:
        return client.post("/api/verify/custom", files={"file": (path.name, file, "text/plain")},
                           data={"invariant": invariant, "language": "typescript"},
                           headers={"Accept": "text/event-stream" if stream else "application/json"})


def upload_report(response):
    assert response.status_code == 200, response.text
    if response.headers["content-type"].startswith("text/event-stream"):
        frames = [frame.splitlines() for frame in response.text.strip().split("\n\n")]
        assert frames[-1][0] == "event: complete"
        return json.loads(frames[-1][1][6:])["report"]
    return response.json()


class TestMultipartUploads:
    def test_buggy_wallet_fix_round_trip(self, client, upload_files):
        report = upload_report(post_upload(client, upload_files["buggy_wallet.ts"]))
        assert report["verdict"] == "COUNTEREXAMPLE_PROVEN", report
        assert report["counterexample"]["sandbox_confirmed"]
        assert report["pipeline"]["z3_solve"] == "counterexample"
        assert report["pipeline"]["complete"] != "passed"
        assert report["fix_available"] and report["suggested_fix"]["source"]
        fixed_path = upload_files["buggy_wallet.ts"].parent / "fixed_wallet.ts"
        fixed_path.write_bytes(report["suggested_fix"]["source"].encode("utf-8"))
        fixed = upload_report(post_upload(client, fixed_path))
        assert fixed["verdict"] == "VERIFIED_BOUNDED", fixed
        assert set(fixed["pipeline"].values()) == {"passed"}

    @pytest.mark.parametrize("stream", [True, False])
    def test_safe_wallet_bom_and_crlf(self, client, upload_files, stream):
        for name in ("safe_wallet.ts", "bom_crlf.ts"):
            report = upload_report(post_upload(client, upload_files[name], stream=stream,
                                               invariant="result >= 0"))
            assert report["verdict"] == "VERIFIED_BOUNDED", report
            assert set(report["pipeline"].values()) == {"passed"}

    def test_unsupported_loop(self, client, upload_files):
        report = upload_report(post_upload(client, upload_files["unsupported_loop.ts"]))
        assert report["verdict"] == "UNSUPPORTED_CONSTRUCT"
        assert report["pipeline"]["ast_parse"] == "error"
        assert report["pipeline"]["complete"] == "skipped"
        assert not report["fix_available"] and "for" in report["fix_unavailable_reason"]

    @pytest.mark.parametrize(("name", "status", "message"), [
        ("oversized.ts", 413, "50 KiB"), ("invalid_ext.txt", 400, ".ts"),
        ("empty.ts", 422, "Code is required"), ("invalid_utf8.ts", 400, "UTF-8"),
    ])
    def test_invalid_files(self, client, upload_files, name, status, message):
        response = post_upload(client, upload_files[name])
        assert response.status_code == status
        assert message in response.json()["detail"]

    def test_requires_is_enforced_and_must_be_satisfiable(self, client, upload_files):
        path = upload_files["safe_wallet.ts"].parent / "precondition.ts"
        path.write_text("/** @requires balance >= 0 */\n/** @ensures result >= 0 */\n"
                        "export function identity(balance: number) { return balance; }", encoding="utf-8")
        assert upload_report(post_upload(client, path))["verdict"] == "VERIFIED_BOUNDED"
        path.write_text("/** @requires balance > 0 */\n/** @requires balance < 0 */\n"
                        "/** @ensures result >= 0 */\n"
                        "export function identity(balance: number) { return balance; }", encoding="utf-8")
        report = upload_report(post_upload(client, path))
        assert report["verdict"] == "INCONCLUSIVE_SOLVER_UNKNOWN"
        assert "Preconditions" in report["reason"]
