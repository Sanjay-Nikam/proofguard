"""Run a bounded business-logic example and report concrete evidence."""

from __future__ import annotations

import argparse
import difflib
import json
from pathlib import Path
import time
from typing import Any, Callable

from .finance_ir import UnsupportedSyntax, insert_positive_amount_guard
from .finance_probe import ConcreteExecutionError, run_finance_cases
from .models import Counterexample, Metrics, Verdict, VerificationReport, VerifiedPatch
from .z3_engine import solve_finance


def _violation(inputs: dict[str, Any], output: Any) -> bool:
    if not isinstance(output, dict) or not isinstance(output.get("ok"), bool):
        return False
    sender, receiver, amount = (inputs[key] for key in ("senderBalance", "receiverBalance", "amount"))
    out_sender, out_receiver = output.get("senderBalance"), output.get("receiverBalance")
    if not all(isinstance(value, (int, float)) and not isinstance(value, bool)
               for value in (out_sender, out_receiver)):
        return False
    if not output["ok"]:
        return out_sender != sender or out_receiver != receiver
    return (amount <= 0 or amount > sender or out_sender < 0 or out_receiver < 0
            or out_sender + out_receiver != sender + receiver
            or out_sender != sender - amount or out_receiver != receiver + amount)


def _confirmed_witnesses(source: str, witnesses: list[dict[str, Any]]) -> int:
    if len(witnesses) < 2:
        return 0
    results = run_finance_cases(source, [item["inputs"] for item in witnesses])
    return sum(
        result == item["output"] and result.get("ok") is True and not _violation(item["inputs"], result)
        for item, result in zip(witnesses, results)
    )


def _vitest(inputs: dict[str, Any], filename: str) -> str:
    arguments = json.dumps([inputs[key] for key in ("senderBalance", "receiverBalance", "amount")])
    module = json.dumps("./" + Path(filename).stem)
    return (
        'import { describe, expect, it } from "vitest";\n'
        f"import {{ transferFunds }} from {module};\n\n"
        'describe("transferFunds", () => {\n'
        '  it("rejects the previously failing input", () => {\n'
        f"    const [sender, receiver, amount] = {arguments};\n"
        "    expect(transferFunds(sender, receiver, amount)).toEqual({\n"
        "      ok: false, senderBalance: sender, receiverBalance: receiver,\n"
        "    });\n"
        "  });\n"
        '  it("preserves a valid transfer", () => {\n'
        "    expect(transferFunds(100, 20, 10)).toEqual({\n"
        "      ok: true, senderBalance: 90, receiverBalance: 30,\n"
        "    });\n"
        "  });\n"
        "});\n"
    )


def verify_finance(source: str, filename: str = "finance_01_negative_transfer.ts", *,
                   progress: Callable[[str], None] | None = None) -> VerificationReport:
    start = time.perf_counter()

    def report(verdict: Verdict, **fields: Any) -> VerificationReport:
        metrics = fields.pop("metrics", Metrics())
        metrics.elapsed_ms = (time.perf_counter() - start) * 1000
        return VerificationReport(
            verdict=verdict, metrics=metrics,
            model_assumptions=[
                "Balances are in [0, 1e9]; amount is in [-1e9, 1e9].",
                "Nonzero amounts have magnitude at least 1e-6.",
                "Z3 models exact real arithmetic, not JavaScript IEEE-754 rounding.",
                "Concrete checks use Deno on the counterexample and two positive examples.",
            ] if verdict in {Verdict.COUNTEREXAMPLE_PROVEN, Verdict.VERIFIED_BOUNDED} else [],
            **fields,
        )

    if progress:
        progress("z3_solve")
    result = solve_finance(source)
    status = result["status"]
    if status == "UNSUPPORTED":
        return report(Verdict.UNSUPPORTED_CONSTRUCT, reason=result.get("reason"))
    if status not in {"SAT_BUG", "UNSAT_SAFE"}:
        return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason=result.get("reason"))

    try:
        if progress:
            progress("deno_confirm")
        if status == "UNSAT_SAFE":
            count = _confirmed_witnesses(source, result["witnesses"])
            if count < 2:
                return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN)
            return report(Verdict.VERIFIED_BOUNDED, metrics=Metrics(solver_status="UNSAT_SAFE", liveness_witnesses=count))

        candidate = result["counterexample"]
        observed = run_finance_cases(source, [candidate["inputs"]])[0]
        if observed != candidate["output"] or not _violation(candidate["inputs"], observed):
            return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN)
        counterexample = Counterexample(
            inputs=candidate["inputs"], observed=observed, sandbox_confirmed=True,
        )
        patch = None
        generated_test = None
        if progress:
            progress("patch_verify")
        patched_source = insert_positive_amount_guard(source)
        recheck = solve_finance(patched_source)
        if recheck["status"] == "UNSAT_SAFE":
            count = _confirmed_witnesses(patched_source, recheck["witnesses"])
            fixed = run_finance_cases(patched_source, [candidate["inputs"]])[0]
            if count >= 2 and fixed == {
                "ok": False,
                "senderBalance": candidate["inputs"]["senderBalance"],
                "receiverBalance": candidate["inputs"]["receiverBalance"],
            }:
                diff = "".join(difflib.unified_diff(
                    source.splitlines(keepends=True), patched_source.splitlines(keepends=True),
                    fromfile=filename, tofile=filename,
                ))
                patch = VerifiedPatch(source=patched_source, unified_diff=diff,
                                      liveness_witnesses_passed=count)
                generated_test = _vitest(candidate["inputs"], filename)
        return report(Verdict.COUNTEREXAMPLE_PROVEN, counterexample=counterexample,
                      patch=patch, generated_vitest=generated_test,
                      metrics=Metrics(solver_status="SAT_BUG",
                                      liveness_witnesses=patch.liveness_witnesses_passed if patch else 0))
    except (ConcreteExecutionError, UnsupportedSyntax) as exc:
        return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason=str(exc))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--domain", choices=("finance", "subscription", "order_state"))
    args = parser.parse_args()
    try:
        source = args.source.read_text(encoding="utf-8")
    except OSError as exc:
        parser.error(str(exc))
    from .order_verifier import parse_order, verify_order
    from .quota_verifier import parse_quota, verify_quota

    domain = args.domain
    if domain is None:
        for candidate, parse in (("subscription", parse_quota), ("order_state", parse_order)):
            try:
                parse(source)
            except UnsupportedSyntax:
                continue
            domain = candidate
            break
        else:
            domain = "finance"
    if domain == "subscription":
        result = verify_quota(source, args.source.name)
    elif domain == "order_state":
        result = verify_order(source, args.source.name)
    else:
        result = verify_finance(source, args.source.name)
    print(result.model_dump_json(indent=2))
    return 0 if result.verdict in {Verdict.COUNTEREXAMPLE_PROVEN, Verdict.VERIFIED_BOUNDED} else 2


if __name__ == "__main__":
    raise SystemExit(main())
