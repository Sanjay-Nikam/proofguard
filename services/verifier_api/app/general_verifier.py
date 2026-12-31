"""Bounded business contracts over the general pure-TypeScript interpreter."""

from __future__ import annotations

import math
import time
from typing import Any, Callable

import z3

from .finance_ir import UnsupportedSyntax
from .finance_probe import ConcreteExecutionError
from .mini_ssa import Choice, Program, UNDEFINED, execute, parse_program, role_for
from .models import Counterexample, Metrics, Verdict, VerificationReport
from .order_lifecycle import OrderState, TRANSITIONS
from .subscription_quota import PlanTier
from .typescript_probe import run_program_cases
from .z3_engine import LIMIT, run_in_worker

ASSUMPTIONS = [
    "Contracts are inferred from recognized semantic parameter names and primitive types.",
    "Finance uses exact real arithmetic in [-1e9, 1e9], with nonzero transfer amounts of magnitude at least 1e-6.",
    "Quota numeric inputs are integers in [-1e9, 1e9]. Strings use equality classes and an additional representative.",
    "JavaScript floating-point rounding and non-finite values are outside the symbolic model.",
    "False, null, undefined, thrown errors, and objects with a false outcome flag are rejections; other results are accepted.",
    "Only the modeled pure TypeScript subset is covered. Concrete examples are checked in Deno.",
]


def outcome(value: Any, ctx: z3.Context) -> Any:
    if value is None or value is UNDEFINED:
        return z3.BoolVal(False, ctx)
    if isinstance(value, dict):
        flags = [value[key] for key in ("ok", "allowed", "valid") if key in value]
        if any(not z3.is_bool(flag) for flag in flags):
            raise UnsupportedSyntax("Outcome flags must be boolean")
        return z3.And(*flags) if flags else z3.BoolVal(True, ctx)
    if z3.is_bool(value):
        return value
    if isinstance(value, z3.ExprRef):
        return z3.BoolVal(True, ctx)
    raise UnsupportedSyntax("Unmodeled return outcome")


def alternatives(value: Any, path: Any):
    if isinstance(value, Choice):
        yield from alternatives(value.yes, z3.And(path, value.condition))
        yield from alternatives(value.no, z3.And(path, z3.Not(value.condition)))
    else:
        yield path, value


def _number(value: Any) -> Any:
    if not z3.is_arith(value):
        raise UnsupportedSyntax("Expected numeric result")
    return value


def violations(program: Program, variables: dict[str, Any], value: Any, ctx: z3.Context) -> dict[str, Any]:
    role = {key: variables[name] for key, name in program.roles.items()}
    accepted = outcome(value, ctx)
    if program.contract == "transfer":
        sender, receiver, amount = (role[key] for key in ("sender", "receiver", "amount"))
        fields = {}
        if isinstance(value, dict):
            for key, item in value.items():
                which = role_for(key, "finance")
                if which in {"sender", "receiver"}:
                    if which in fields:
                        raise UnsupportedSyntax("Ambiguous balance result fields")
                    fields[which] = _number(item)
        if fields and set(fields) != {"sender", "receiver"}:
            raise UnsupportedSyntax("Both balance result fields are required")
        if not fields and not (value is None or value is UNDEFINED or z3.is_bool(value)
                               or isinstance(value, dict)):
            raise UnsupportedSyntax("Transfer result must expose balances or an outcome")
        checks = {
            "NO_NEGATIVE_TRANSFER": z3.And(accepted, amount <= 0),
            "NO_OVERDRAFT": z3.And(accepted, amount > sender),
        }
        if fields:
            a, b = fields["sender"], fields["receiver"]
            checks["CONSERVATION_OF_FUNDS"] = z3.Or(
                z3.And(accepted, z3.Or(a + b != sender + receiver, a != sender - amount,
                                       b != receiver + amount, a < 0, b < 0)),
                z3.And(z3.Not(accepted), z3.Or(a != sender, b != receiver)),
            )
        elif not z3.is_false(z3.simplify(accepted)):
            raise UnsupportedSyntax("Accepted transfers must expose both balances")
        return checks
    if program.contract in {"discount", "invoice"}:
        if program.contract == "discount":
            price, percent = role["price"], role["percent"]
            valid = z3.And(price >= 0, percent >= 0, percent <= 100)
            expected = price * (1 - percent / z3.RealVal(100, ctx))
            label = "DISCOUNT_BOUNDS"
        else:
            total, fee = role["total"], role["fee"]
            valid = z3.And(total >= 0, fee >= 0, fee <= total)
            expected = total - fee
            label = "INVOICE_BOUNDS"
        result = value
        if isinstance(value, dict):
            names = {"discountedprice", "finalprice", "price", "total", "net", "nettotal", "result", "amount"}
            found = [item for key, item in value.items() if key.replace("_", "").lower() in names]
            if len(found) > 1:
                raise UnsupportedSyntax("Ambiguous pricing result")
            result = found[0] if found else None
        if (result is None or result is UNDEFINED or z3.is_bool(result)) and not z3.is_false(z3.simplify(accepted)):
            raise UnsupportedSyntax("Accepted pricing results must expose a numeric amount")
        wrong = z3.Xor(accepted, valid)
        if result is not None and result is not UNDEFINED and not z3.is_bool(result):
            wrong = z3.Or(wrong, z3.And(accepted, _number(result) != expected))
        return {label: wrong}
    if program.contract == "tier_eligibility":
        return {"TIER_ELIGIBILITY": z3.Xor(accepted, z3.Or(
            *(role["tier"] == z3.StringVal(t.value, ctx) for t in PlanTier)))}
    if program.contract == "quota":
        valid = [role["requested"] > 0, role["requested"] <= role["limit"]]
        if "used" in role:
            valid.extend([role["used"] >= 0, role["used"] <= role["limit"],
                          role["requested"] <= role["limit"] - role["used"]])
        if "tier" in role:
            valid.append(z3.Or(*(role["tier"] == z3.StringVal(t.value, ctx) for t in PlanTier)))
        if "day" in role:
            valid.append(role["day"] <= role["expiry"])
        return {"QUOTA_ELIGIBILITY": z3.Xor(accepted, z3.And(*valid))}
    if program.contract == "transition":
        current, target = role["current"], role["next"]
        allowed = z3.Or(*(z3.And(current == z3.StringVal(a.value, ctx),
                                target == z3.StringVal(b.value, ctx)) for a, b in TRANSITIONS))
        return {"ORDER_TRANSITION": z3.Xor(accepted, allowed)}
    raise UnsupportedSyntax("Unrecognized business contract")


def decode(model: z3.ModelRef, value: Any) -> Any:
    if value is None or value is UNDEFINED:
        return None
    if isinstance(value, Choice):
        return decode(model, value.yes if z3.is_true(model.eval(value.condition, model_completion=True)) else value.no)
    if isinstance(value, dict):
        return {key: decode(model, item) for key, item in value.items()}
    if not isinstance(value, z3.ExprRef):
        raise UnsupportedSyntax("Unmodeled result value")
    result = model.eval(value, model_completion=True)
    if z3.is_true(result): return True
    if z3.is_false(result): return False
    if z3.is_string_value(result): return result.as_string()
    if z3.is_int_value(result): return result.as_long()
    if z3.is_rational_value(result):
        a, b = result.numerator_as_long(), result.denominator_as_long()
        return a if b == 1 else a / b
    raise UnsupportedSyntax("Non-rational solver value")


def _solve_general(source: str, domain: str) -> dict[str, Any]:
    program = parse_program(source, domain)
    ctx = z3.Context()
    variables = {}
    for name, typ in program.inputs.items():
        variables[name] = (z3.String(name, ctx) if typ == "string" else
                           z3.Int(name, ctx) if program.domain == "subscription" else z3.Real(name, ctx))
    solver = z3.Solver(ctx=ctx)
    solver.set(timeout=3500)
    literals = program.strings | {s.value for s in OrderState} | {s.value for s in PlanTier} | {""}
    others = set()
    for name, value in variables.items():
        if z3.is_string(value):
            other = "__PG_OTHER_STR__" + name
            while other in literals or other in others:
                other += "_"
            others.add(other)
    for name, value in variables.items():
        if z3.is_string(value):
            solver.add(z3.Or(*(value == z3.StringVal(s, ctx) for s in sorted(literals | others))))
        else:
            solver.add(value >= -LIMIT, value <= LIMIT)
    for role in ("sender", "receiver"):
        if role in program.roles:
            solver.add(variables[program.roles[role]] >= 0)
    if "amount" in program.roles:
        amount = variables[program.roles["amount"]]
        epsilon = z3.RealVal("0.000001", ctx)
        solver.add(z3.Or(amount == 0, amount >= epsilon, amount <= -epsilon))
    pre = solver.check()
    if pre != z3.sat:
        return {"status": "UNKNOWN", "reason": "Preconditions are not satisfiable or solver returned unknown"}
    states = execute(program, variables, ctx)
    paths = []
    bad = []
    good = []
    for state in states:
        for path, value in alternatives(state.value, state.path):
            if state.threw:
                value = None
            checks = violations(program, variables, value, ctx)
            violation = z3.Or(*checks.values())
            paths.append((path, value, checks))
            bad.append(z3.And(path, violation))
            good.append(z3.And(path, outcome(value, ctx), z3.Not(violation)))
    if not paths:
        raise UnsupportedSyntax("No modeled execution paths")
    solver.push()
    solver.add(z3.Not(z3.Or(*(path for path, _, _ in paths))))
    coverage = solver.check()
    solver.pop()
    if coverage != z3.unsat:
        return {"status": "UNKNOWN", "reason": "Could not establish complete path coverage"}
    solver.push()
    solver.add(z3.Or(*bad))
    status = solver.check()
    if status == z3.unknown:
        return {"status": "UNKNOWN", "reason": solver.reason_unknown()}
    if status == z3.sat:
        model = solver.model()
        solver.push()
        small = [z3.And(v >= -100, v <= 100, z3.IsInt(v) if z3.is_real(v) else z3.BoolVal(True, ctx))
                 for v in variables.values() if z3.is_arith(v)]
        solver.add(*small)
        if solver.check() == z3.sat:
            model = solver.model()
        solver.pop()
        for path, value, checks in paths:
            if z3.is_true(model.eval(z3.And(path, z3.Or(*checks.values())), model_completion=True)):
                labels = [key for key, check in checks.items() if z3.is_true(model.eval(check, model_completion=True))]
                return {"status": "SAT_BUG", "counterexample": {
                    "inputs": {key: decode(model, var) for key, var in variables.items()},
                    "output": decode(model, value), "outcome": decode(model, outcome(value, ctx)),
                    "properties": labels}}
        return {"status": "UNKNOWN", "reason": "Unable to extract a violation"}
    solver.pop()
    solver.add(z3.Or(*good))
    witnesses = []
    for _ in range(2):
        solver.push()
        small = [z3.And(v >= 1, v <= 100, z3.IsInt(v) if z3.is_real(v) else z3.BoolVal(True, ctx))
                 for v in variables.values() if z3.is_arith(v)]
        solver.add(*small)
        result = solver.check()
        model = solver.model() if result == z3.sat else None
        solver.pop()
        if model is None:
            break
        for path, value, _ in paths:
            if z3.is_true(model.eval(z3.And(path, outcome(value, ctx)), model_completion=True)):
                inputs = {key: decode(model, var) for key, var in variables.items()}
                witnesses.append({"inputs": inputs, "output": decode(model, value)})
                solver.add(z3.Or(*(var != model.eval(var, model_completion=True) for var in variables.values())))
                break
    return {"status": "UNSAT_SAFE", "witnesses": witnesses}


def _concrete_violation(program: Program, inputs: dict[str, Any], record: dict[str, Any]) -> bool:
    ctx = z3.Context()
    def constant(value):
        if value is None: return None
        if type(value) is bool: return z3.BoolVal(value, ctx)
        if isinstance(value, str): return z3.StringVal(value, ctx)
        if isinstance(value, (float, int)): return z3.RealVal(str(value), ctx)
        if isinstance(value, dict): return {key: constant(item) for key, item in value.items()}
        raise UnsupportedSyntax("Unexpected concrete value")
    checks = violations(program, {key: constant(value) for key, value in inputs.items()}, constant(record["value"]), ctx)
    return any(z3.is_true(z3.simplify(check)) for check in checks.values())


def _same(a: Any, b: Any) -> bool:
    if type(a) in (int, float) and type(b) in (int, float):
        return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-9)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[key], b[key]) for key in a)
    return type(a) is type(b) and a == b


def verify_typescript(source: str, domain: str = "auto", *,
                      progress: Callable[[str], None] | None = None) -> VerificationReport:
    started = time.perf_counter()
    def report(verdict: Verdict, **fields: Any) -> VerificationReport:
        metrics = fields.pop("metrics", Metrics())
        metrics.elapsed_ms = (time.perf_counter() - started) * 1000
        return VerificationReport(verdict=verdict, metrics=metrics,
                                  model_assumptions=ASSUMPTIONS.copy(), **fields)
    try:
        program = parse_program(source, domain)
    except UnsupportedSyntax as exc:
        return report(Verdict.UNSUPPORTED_CONSTRUCT, reason=str(exc))
    if progress: progress("z3_solve")
    result = run_in_worker(_solve_general, (source, program.domain))
    status = result.get("status")
    if status == "UNSUPPORTED":
        return report(Verdict.UNSUPPORTED_CONSTRUCT, reason=result.get("reason"))
    if status not in {"SAT_BUG", "UNSAT_SAFE"}:
        return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason=result.get("reason") or "Solver returned unknown")
    try:
        if progress: progress("deno_confirm")
        if status == "SAT_BUG":
            candidate = result["counterexample"]
            observed = run_program_cases(source, program, [candidate["inputs"]])[0]
            expected_outcome = "ACCEPTED" if candidate["outcome"] else "REJECTED"
            if (observed["outcome"] != expected_outcome or not _same(observed["value"], candidate["output"])
                    or not _concrete_violation(program, candidate["inputs"], observed)):
                return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason="Deno did not confirm the symbolic violation")
            return report(Verdict.COUNTEREXAMPLE_PROVEN,
                          reason=", ".join(candidate["properties"]),
                          counterexample=Counterexample(inputs=candidate["inputs"], observed=observed,
                                                        sandbox_confirmed=True),
                          metrics=Metrics(solver_status="SAT_BUG"))
        witnesses = result.get("witnesses", [])
        if len(witnesses) < 2:
            return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason="Two valid reference cases were not found")
        observed = run_program_cases(source, program, [item["inputs"] for item in witnesses])
        count = sum(record["outcome"] == "ACCEPTED" and _same(record["value"], witness["output"])
                    and not _concrete_violation(program, witness["inputs"], record)
                    for record, witness in zip(observed, witnesses))
        if count != len(witnesses):
            return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason="Deno did not confirm the reference cases")
        return report(Verdict.VERIFIED_BOUNDED,
                      metrics=Metrics(solver_status="UNSAT_SAFE", liveness_witnesses=count))
    except (ConcreteExecutionError, UnsupportedSyntax, ValueError, z3.Z3Exception) as exc:
        return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason=str(exc))


