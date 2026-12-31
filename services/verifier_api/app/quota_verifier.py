"""Bounded checks for integer subscription quota and expiration examples."""

from __future__ import annotations

import difflib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from typing import Any, Callable

from tree_sitter import Language, Node, Parser
import tree_sitter_typescript
import z3

from .finance_ir import UnsupportedSyntax, _check_tree_limits
from .models import Counterexample, Metrics, Verdict, VerificationReport, VerifiedPatch
from .order_verifier import _execute, _literal, _text
from .subscription_quota import PlanTier, QuotaRequest, is_quota_eligible
from .z3_engine import run_in_worker

PARAMETERS = ("tier", "requestedSeats", "maxSeats", "currentDay", "planExpiresDay")


def parse_quota(source: str) -> Node:
    encoded = source.encode("utf-8")
    if len(encoded) > 15 * 1024:
        raise UnsupportedSyntax("Quota source exceeds the size limit")
    root = Parser(Language(tree_sitter_typescript.language_typescript())).parse(encoded).root_node
    _check_tree_limits(root)
    children = [child for child in root.named_children if child.type != "comment"]
    if root.has_error or len(children) != 1 or children[0].type != "export_statement":
        raise UnsupportedSyntax("Expected one exported quota function")
    declaration = children[0].child_by_field_name("declaration")
    if not declaration or declaration.type != "function_declaration":
        raise UnsupportedSyntax("Expected a quota function declaration")
    name = declaration.child_by_field_name("name")
    params = declaration.child_by_field_name("parameters")
    body = declaration.child_by_field_name("body")
    if not name or _text(name) != "canProvisionSeats" or not params or not body:
        raise UnsupportedSyntax("Expected canProvisionSeats")
    if any(child.type == "async" for child in declaration.children):
        raise UnsupportedSyntax("Async quota functions are not modeled")
    found = []
    for param in params.named_children:
        pattern, annotation = param.child_by_field_name("pattern"), param.child_by_field_name("type")
        if param.type != "required_parameter" or not pattern or not annotation:
            raise UnsupportedSyntax("Expected typed quota parameters")
        found.append((_text(pattern), _text(annotation).replace(" ", "")))
    expected = [(name, ":string" if name == "tier" else ":number") for name in PARAMETERS]
    if found != expected:
        raise UnsupportedSyntax("Unexpected quota parameters")
    return body


def _solve_quota(source: str) -> dict[str, Any]:
    body = parse_quota(source)
    literals = {tier.value for tier in PlanTier} | {"", "__PG_OTHER_STR__"}
    pending = [body]
    while pending:
        node = pending.pop()
        if node.type == "string":
            literals.add(_literal(node))
        pending.extend(node.named_children)
    other = "__PG_OTHER_STR__"
    while other in literals:
        other += "_"
    literals.add(other)
    ctx = z3.Context()
    tier = z3.String("tier", ctx=ctx)
    numbers = {name: z3.Int(name, ctx=ctx) for name in PARAMETERS[1:]}
    variables = {"tier": tier, **numbers}
    solver = z3.Solver(ctx=ctx)
    solver.add(z3.Or(*(tier == z3.StringVal(value, ctx=ctx) for value in sorted(literals))))
    solver.add(*(z3.And(value >= -1_000_000_000, value <= 1_000_000_000) for value in numbers.values()))
    if solver.check() != z3.sat:
        return {"status": "UNKNOWN", "reason": "Quota preconditions are not satisfiable"}
    _, returns = _execute(body, [z3.BoolVal(True, ctx=ctx)], variables, ctx)
    if not returns:
        raise UnsupportedSyntax("No quota return")
    solver.push()
    solver.add(z3.Not(z3.Or(*(path for path, _ in returns))))
    covered = solver.check()
    solver.pop()
    if covered != z3.unsat:
        raise UnsupportedSyntax("Quota function has an unmodeled return path")
    accepted = returns[-1][1]
    for path, value in reversed(returns[:-1]):
        accepted = z3.If(path, value, accepted)
    expected = z3.And(
        z3.Or(*(tier == item.value for item in PlanTier)),
        numbers["requestedSeats"] > 0,
        numbers["requestedSeats"] <= numbers["maxSeats"],
        numbers["currentDay"] <= numbers["planExpiresDay"],
    )
    solver.push()
    solver.add(accepted != expected)
    status = solver.check()
    counterexample = None
    if status == z3.sat:
        model = solver.model()
        solver.push()
        preferred = {"requestedSeats": 1, "maxSeats": 5, "currentDay": 21, "planExpiresDay": 20}
        solver.add(tier == "team", *(numbers[name] == value for name, value in preferred.items()))
        if solver.check() == z3.sat:
            model = solver.model()
        inputs = {"tier": model.eval(tier).as_string(),
                  **{name: model.eval(value).as_long() for name, value in numbers.items()}}
        counterexample = {"inputs": inputs, "output": z3.is_true(model.eval(accepted))}
        solver.pop()
    solver.pop()
    if status == z3.unknown:
        return {"status": "UNKNOWN", "reason": "Quota solver returned unknown"}
    witnesses = []
    for plan, seats in (("starter", 1), ("team", 2)):
        solver.push()
        solver.add(tier == plan, numbers["requestedSeats"] == seats, numbers["maxSeats"] == 5,
                   numbers["currentDay"] == 10, numbers["planExpiresDay"] == 20, accepted)
        if solver.check() == z3.sat:
            witnesses.append({"tier": plan, "requestedSeats": seats, "maxSeats": 5,
                              "currentDay": 10, "planExpiresDay": 20})
        solver.pop()
    return {"status": "SAT_BUG" if status == z3.sat else "UNSAT_SAFE",
            "counterexample": counterexample, "witnesses": witnesses}


def _run_quota(source: str, cases: list[dict[str, Any]]) -> list[bool]:
    parse_quota(source)
    args = [[case[name] for name in PARAMETERS] for case in cases]
    probe = ('import { canProvisionSeats } from "./target.ts";\n'
             f"const cases = {json.dumps(args)};\n"
             "console.log(JSON.stringify(cases.map((a) => canProvisionSeats(a[0], a[1], a[2], a[3], a[4]))));\n")
    with tempfile.TemporaryDirectory(prefix="proofguard-quota-") as directory:
        root = Path(directory)
        (root / "target.ts").write_text(source, encoding="utf-8")
        (root / "probe.ts").write_text(probe, encoding="utf-8")
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        result = subprocess.run(["deno", "run", (root / "probe.ts").resolve().as_posix()],
                                cwd=root, env=env, capture_output=True, text=True,
                                encoding="utf-8", timeout=2.5, check=True)
        values = json.loads(result.stdout)
        if not isinstance(values, list) or len(values) != len(cases) or any(type(v) is not bool for v in values):
            raise ValueError("Unexpected Deno quota results")
        return values


def _expiry_guard(source: str) -> str:
    body = parse_quota(source)
    raw = source.encode("utf-8")
    position = body.start_byte + 1
    return (raw[:position] + b"\n  if (currentDay > planExpiresDay) return false;" + raw[position:]).decode("utf-8")


def _expected(inputs: dict[str, Any]) -> bool:
    return is_quota_eligible(QuotaRequest(inputs["tier"], inputs["requestedSeats"], inputs["maxSeats"],
                                          inputs["currentDay"], inputs["planExpiresDay"]))


def verify_quota(source: str, filename: str, *, progress: Callable[[str], None] | None = None) -> VerificationReport:
    started = time.perf_counter()

    def report(verdict: Verdict, **fields: Any) -> VerificationReport:
        metrics = fields.pop("metrics", Metrics())
        metrics.elapsed_ms = (time.perf_counter() - started) * 1000
        return VerificationReport(verdict=verdict, metrics=metrics,
            model_assumptions=["Quota and day values are integers in [-1e9, 1e9].",
                               "Workspace matching is not modeled."] if verdict in {
                                   Verdict.COUNTEREXAMPLE_PROVEN, Verdict.VERIFIED_BOUNDED} else [],
            **fields)

    def witnesses(text: str, result: dict[str, Any]) -> int:
        cases = result["witnesses"]
        if len(cases) < 2:
            return 0
        return sum(value and _expected(case) for value, case in zip(_run_quota(text, cases), cases))

    if progress:
        progress("z3_solve")
    result = run_in_worker(_solve_quota, (source,))
    status = result["status"]
    if status == "UNSUPPORTED":
        return report(Verdict.UNSUPPORTED_CONSTRUCT, reason=result.get("reason"))
    if status not in {"SAT_BUG", "UNSAT_SAFE"}:
        return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason=result.get("reason"))
    try:
        if progress:
            progress("deno_confirm")
        if status == "UNSAT_SAFE":
            count = witnesses(source, result)
            if count < 2:
                return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN)
            return report(Verdict.VERIFIED_BOUNDED, metrics=Metrics(solver_status="UNSAT_SAFE", liveness_witnesses=count))
        candidate = result["counterexample"]
        observed = _run_quota(source, [candidate["inputs"]])[0]
        if observed != candidate["output"] or observed == _expected(candidate["inputs"]):
            return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN)
        counterexample = Counterexample(inputs=candidate["inputs"], observed=observed, sandbox_confirmed=True)
        patch = None
        generated = None
        if progress:
            progress("patch_verify")
        proposed = _expiry_guard(source)
        recheck = run_in_worker(_solve_quota, (proposed,))
        if recheck["status"] == "UNSAT_SAFE":
            count = witnesses(proposed, recheck)
            if count >= 2 and _run_quota(proposed, [candidate["inputs"]]) == [_expected(candidate["inputs"])]:
                diff = "".join(difflib.unified_diff(source.splitlines(keepends=True),
                    proposed.splitlines(keepends=True), fromfile=filename, tofile=filename))
                patch = VerifiedPatch(source=proposed, unified_diff=diff, liveness_witnesses_passed=count)
                module = json.dumps("./" + Path(filename).stem)
                args = json.dumps([candidate["inputs"][key] for key in PARAMETERS])
                generated = (f'import {{ expect, it }} from "vitest";\n'
                             f"import {{ canProvisionSeats }} from {module};\n"
                             'it("rejects the previously failing request", () => {\n'
                             f"  const [tier, seats, max, day, expiry] = {args};\n"
                             f"  expect(canProvisionSeats(tier, seats, max, day, expiry)).toBe({_expected(candidate['inputs']).__str__().lower()});\n"
                             "});\n")
        return report(Verdict.COUNTEREXAMPLE_PROVEN, counterexample=counterexample, patch=patch,
                      generated_vitest=generated, metrics=Metrics(solver_status="SAT_BUG",
                          liveness_witnesses=patch.liveness_witnesses_passed if patch else 0))
    except (UnsupportedSyntax, ValueError, OSError, subprocess.SubprocessError) as exc:
        return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason=str(exc))
