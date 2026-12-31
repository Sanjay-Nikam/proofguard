"""End-to-end checks for language-level business-contract modeling."""

import pytest
from fastapi.testclient import TestClient

from services.verifier_api.app.general_verifier import verify_typescript
from services.verifier_api.app.main import app
from services.verifier_api.app.models import Verdict


MOVE = """
type TransferInput = { fromBalance: number; toBalance: number; amount: number };
export function moveMoney({ fromBalance, toBalance, amount }: TransferInput) {
  if (amount > fromBalance) return { ok: false, fromBalance, toBalance };
  return { ok: true, fromBalance: fromBalance - amount, toBalance: toBalance + amount };
}
"""
SWITCH = """
export function canAdvance(from: string, to: string): boolean {
  switch (from) {
    case "CREATED": return ["PAID", "CANCELLED"].includes(to);
    case "PAID": return ["SHIPPED", "CANCELLED", "REFUNDED"].includes(to);
    case "SHIPPED": return to === "DELIVERED";
    case "CANCELLED": return to === "REFUNDED";
    default: return false;
  }
}
"""
TRANSFER_BODY = """
  if (amount <= 0 || amount > available) throw new Error("Invalid transfer");
  return { ok: true, senderBalance: available - amount, receiverBalance: toBalance + amount };
"""
THROW = """
export function move(available: number, toBalance: number, amount: number) {
%s
}
""" % TRANSFER_BODY


def test_destructured_transfer_finds_confirmed_defect():
    report = verify_typescript(MOVE)
    assert report.verdict == Verdict.COUNTEREXAMPLE_PROVEN, report
    assert report.counterexample.sandbox_confirmed
    assert report.counterexample.inputs["amount"] <= 0


def test_switch_missing_terminal_guard():
    report = verify_typescript(SWITCH, "order_state")
    assert report.verdict == Verdict.COUNTEREXAMPLE_PROVEN, report
    assert report.counterexample.sandbox_confirmed
    fixed = SWITCH.replace('case "CANCELLED": return to === "REFUNDED";', 'case "CANCELLED": return false;')
    assert verify_typescript(fixed).verdict == Verdict.VERIFIED_BOUNDED


def test_throw_is_a_rejection():
    safe = verify_typescript(THROW, "finance")
    assert safe.verdict == Verdict.VERIFIED_BOUNDED, safe
    assert safe.metrics.liveness_witnesses == 2
    buggy = THROW.replace("amount <= 0 || ", "")
    report = verify_typescript(buggy, "finance")
    assert report.verdict == Verdict.COUNTEREXAMPLE_PROVEN, report
    assert report.counterexample.sandbox_confirmed


def test_null_rejection_and_single_object_parameter():
    source = """
interface Request { fromBalance: number; toBalance: number; amount: number }
export function transfer(req: Request) {
  if (req.amount <= 0 || req.amount > req.fromBalance) return null;
  return { ok: true, fromBalance: req.fromBalance - req.amount, toBalance: req.toBalance + req.amount };
}
"""
    report = verify_typescript(source)
    assert report.verdict == Verdict.VERIFIED_BOUNDED, report
    buggy = source.replace("req.amount <= 0 || ", "")
    report = verify_typescript(buggy)
    assert report.verdict == Verdict.COUNTEREXAMPLE_PROVEN, report
    assert report.counterexample.sandbox_confirmed


def test_local_bindings_and_membership():
    source = """
export function eligible(tier: string, seats: number, limit: number, day: number, expiry: number) {
  const plans = ["starter", "team", "enterprise_global"];
  let allowed = plans.includes(tier);
  allowed = allowed && seats > 0;
  return allowed && seats <= limit && day <= expiry;
}
"""
    report = verify_typescript(source)
    assert report.verdict == Verdict.VERIFIED_BOUNDED, report


def test_set_membership_and_ternary():
    source = """
export function permitted(current: string, next: string) {
  const paidSteps = new Set(["SHIPPED", "CANCELLED", "REFUNDED"]);
  if (current === "CREATED") return ["PAID", "CANCELLED"].includes(next);
  if (current === "PAID") return paidSteps.has(next);
  return current === "SHIPPED" ? next === "DELIVERED" : false;
}
"""
    report = verify_typescript(source)
    assert report.verdict == Verdict.VERIFIED_BOUNDED, report


def test_switch_fallthrough_and_assignment():
    source = """
export function permitted(current: string, next: string) {
  let allowed = false;
  switch (current) {
    case "CREATED":
      allowed = next === "PAID" || next === "CANCELLED"; break;
    case "PAID":
      allowed = ["SHIPPED", "CANCELLED", "REFUNDED"].includes(next); break;
    case "SHIPPED":
      allowed = next === "DELIVERED";
    default:
      break;
  }
  return allowed;
}
"""
    report = verify_typescript(source)
    assert report.verdict == Verdict.VERIFIED_BOUNDED, report


@pytest.mark.parametrize(("expression", "reason"), [("fetch('x')", "fetch"), ("Date.now()", "Date.now")])
def test_impure_construct_is_named(expression, reason):
    source = f"export function f(amount: number) {{ return {expression}; }}"
    report = verify_typescript(source)
    assert report.verdict == Verdict.UNSUPPORTED_CONSTRUCT
    assert reason in report.reason


def test_custom_api_and_stream_use_general_verifier():
    with TestClient(app) as client:
        response = client.post("/api/verify", json={"code": MOVE, "domain": "finance"})
        assert response.status_code == 200
        assert response.json()["verdict"] == "COUNTEREXAMPLE_PROVEN", response.text
        streamed = client.post("/api/verify/stream", json={"code": MOVE, "domain": "finance"})
        assert streamed.status_code == 200
        assert "event: complete" in streamed.text
        assert '"COUNTEREXAMPLE_PROVEN"' in streamed.text

def test_local_object_destructuring_with_aliases():
    source = """
export function settle(input: { available: number; recipient: number; amount: number }) {
  const { available: balance, recipient, amount } = input;
  if (amount <= 0 || amount > balance) return undefined;
  return { ok: true, senderBalance: balance - amount, receiverBalance: recipient + amount };
}
"""
    report = verify_typescript(source)
    assert report.verdict == Verdict.VERIFIED_BOUNDED, report
    buggy = verify_typescript(source.replace("amount <= 0 || ", ""))
    assert buggy.verdict == Verdict.COUNTEREXAMPLE_PROVEN, buggy
    assert buggy.counterexample.sandbox_confirmed


def test_usage_and_quota_bounds():
    source = """
export function fits(input: { used: number; limit: number; requested: number; day: number; expiry: number }) {
  const { used, limit, requested, day, expiry } = input;
  return used >= 0 && requested > 0 && requested <= limit - used && day <= expiry;
}
"""
    report = verify_typescript(source, "subscription")
    assert report.verdict == Verdict.VERIFIED_BOUNDED, report
    buggy = verify_typescript(source.replace("limit - used", "limit"), "subscription")
    assert buggy.verdict == Verdict.COUNTEREXAMPLE_PROVEN, buggy


def test_plan_eligibility_as_quota_rule():
    source = """
export function eligible(tier: string) {
  return ["starter", "team", "enterprise_global"].includes(tier);
}
"""
    report = verify_typescript(source, "subscription")
    assert report.verdict == Verdict.VERIFIED_BOUNDED, report


def test_discount_bounds_and_calculation():
    source = """
export function discounted(price: number, percent: number) {
  if (price < 0 || percent < 0 || percent > 100) return null;
  return price * (1 - percent / 100);
}
"""
    report = verify_typescript(source, "finance")
    assert report.verdict == Verdict.VERIFIED_BOUNDED, report
    buggy = verify_typescript(source.replace("percent > 100", "percent > 101"), "finance")
    assert buggy.verdict == Verdict.COUNTEREXAMPLE_PROVEN, buggy

@pytest.mark.parametrize(("source", "reason"), [
    ("export function f() { return new Date(); }", "new Date"),
    ("export function f() { return Math.random(); }", "Math.random"),
    ("export function f() { return process.env; }", "process.env"),
    ("export function f() { return fs.readFile('x'); }", "fs"),
    ("import { x } from './x.ts'; export function f() { return x; }", "import"),
    ("export async function f() { return true; }", "async"),
    ("export function f() { while (true) { break; } return false; }", "while"),
    ("let state = 1; export function f() { return state; }", "let"),
])
def test_rejected_language_constructs_are_named(source, reason):
    report = verify_typescript(source)
    assert report.verdict == Verdict.UNSUPPORTED_CONSTRUCT
    assert reason in report.reason


def test_uninitialized_local_reassignment():
    source = """
export function eligible(seats: number, limit: number) {
  let result;
  if (seats > 0 && seats <= limit) result = true;
  else result = false;
  return result;
}
"""
    report = verify_typescript(source, "subscription")
    assert report.verdict == Verdict.VERIFIED_BOUNDED, report

def test_scalar_success_and_null_rejection():
    order = """
export function advance(current: string, next: string) {
  if (current === "CREATED" && ["PAID", "CANCELLED"].includes(next)) return next;
  if (current === "PAID" && ["SHIPPED", "CANCELLED", "REFUNDED"].includes(next)) return next;
  if (current === "SHIPPED" && next === "DELIVERED") return next;
  return null;
}
"""
    report = verify_typescript(order, "order_state")
    assert report.verdict == Verdict.VERIFIED_BOUNDED, report
    quota = """
export function reserve(seats: number, limit: number) {
  return seats > 0 && seats <= limit ? seats : null;
}
"""
    report = verify_typescript(quota, "subscription")
    assert report.verdict == Verdict.VERIFIED_BOUNDED, report
