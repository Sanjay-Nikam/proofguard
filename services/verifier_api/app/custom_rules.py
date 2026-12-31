"""User-defined bounded business invariants for pure TypeScript functions."""

from __future__ import annotations

import ast
import difflib
import json
import re
import time
from typing import Any, Callable

import z3
from tree_sitter import Language, Parser
import tree_sitter_typescript

from .finance_ir import UnsupportedSyntax
from .finance_probe import ConcreteExecutionError
from .general_verifier import alternatives, decode, outcome, _same
from .mini_ssa import Program, UNDEFINED, execute, field, parse_program, text
from .models import Counterexample, Metrics, Verdict, VerificationReport, VerifiedPatch
from .typescript_probe import run_program_cases
from .z3_engine import LIMIT, run_in_worker

MAX_RULE_LENGTH = 1000


class CustomVerificationReport(VerificationReport):
    fix_available: bool = False
    suggested_fix: VerifiedPatch | None = None
    fix_unavailable_reason: str | None = None
    pipeline: dict[str, str]


PIPELINE_STAGES = ("ast_parse", "z3_solve", "deno_confirm", "patch_verify", "complete")


def pipeline_status(verdict: Verdict, stage: str, has_fix: bool = False) -> dict[str, str]:
    """Report verification outcomes separately from stage execution notifications."""
    if verdict == Verdict.VERIFIED_BOUNDED:
        return dict.fromkeys(PIPELINE_STAGES, "passed")
    if verdict == Verdict.COUNTEREXAMPLE_PROVEN:
        return {"ast_parse": "passed", "z3_solve": "counterexample", "deno_confirm": "passed",
                "patch_verify": "passed" if has_fix else "skipped", "complete": "skipped"}
    index = PIPELINE_STAGES.index(stage) if stage in PIPELINE_STAGES else 0
    return {name: "passed" if i < index else "error" if i == index else "skipped"
            for i, name in enumerate(PIPELINE_STAGES)}


def annotations(source: str, tag: str) -> list[str]:
    """Read one expression per JSDoc tag, in source order."""
    root = Parser(Language(tree_sitter_typescript.language_typescript())).parse(source.encode("utf-8")).root_node
    rules = []
    pending = [root]
    while pending:
        node = pending.pop()
        if node.type == "comment":
            comment = text(node).replace("\r\n", "\n").replace("\r", "\n")
            for match in re.finditer(r"@" + tag + r"[ \t]+([^\n]*?)(?=\s*\*/|\s+@\w+|$)", comment, re.MULTILINE):
                rule = match.group(1).strip()
                if rule and rule not in rules:
                    rules.append(rule)
        else:
            pending.extend(reversed(node.named_children))
    return rules


def combined_rule(source: str, supplied: str) -> str:
    """Read postconditions from TypeScript comments and the workspace rule."""
    rules = [supplied.strip()] if supplied.strip() else []
    rules.extend(rule for rule in annotations(source, "ensures") if rule not in rules)
    if not rules:
        raise UnsupportedSyntax("Enter an invariant or add @ensures comments")
    return " and ".join("(" + rule + ")" for rule in rules)


def precondition_rule(source: str, inputs: set[str]) -> ast.expr | None:
    rules = annotations(source, "requires")
    if not rules:
        return None
    rule = parse_rule(" and ".join("(" + item + ")" for item in rules), inputs)
    if any(isinstance(node, ast.Name) and node.id in {"result", "accepted"} for node in ast.walk(rule)):
        raise UnsupportedSyntax("@requires may only refer to inputs")
    return rule


def return_kind(value: Any) -> str:
    if value is None or value is UNDEFINED:
        return "rejected"
    if isinstance(value, dict):
        flags = [key for key in ("ok", "allowed", "valid") if key in value]
        return "object:" + ",".join(flags)
    if z3.is_bool(value): return "boolean"
    if z3.is_arith(value): return "number"
    if z3.is_string(value): return "string"
    return "unmodeled"


def parse_rule(rule: str, input_names: set[str] | None = None) -> ast.expr:
    if not rule.strip() or len(rule) > MAX_RULE_LENGTH:
        raise UnsupportedSyntax("Enter an invariant expression of up to 1000 characters")
    try:
        tree = ast.parse(rule, mode="eval")
    except SyntaxError as exc:
        raise UnsupportedSyntax("Invalid invariant expression") from exc
    if sum(1 for _ in ast.walk(tree)) > 150:
        raise UnsupportedSyntax("Invariant expression is too complex")
    class InputNames(ast.NodeTransformer):
        def visit_Name(self, node):
            if input_names and node.id in input_names and node.id not in {"input", "result", "accepted"}:
                return ast.copy_location(ast.Attribute(value=ast.Name(id="input", ctx=ast.Load()),
                                                       attr=node.id, ctx=ast.Load()), node)
            return node
    return InputNames().visit(tree.body)


def rule_value(node: ast.expr, inputs: dict[str, Any], result: Any, accepted: Any, ctx: z3.Context) -> Any:
    def visit(part):
        if isinstance(part, ast.Name):
            if part.id == "input": return inputs
            if part.id == "result": return result
            if part.id == "accepted": return accepted
            raise UnsupportedSyntax(f"Unknown invariant name: {part.id}")
        if isinstance(part, ast.Constant):
            value = part.value
            if type(value) is bool: return z3.BoolVal(value, ctx)
            if type(value) in (int, float): return z3.RealVal(str(value), ctx)
            if isinstance(value, str): return z3.StringVal(value, ctx)
            raise UnsupportedSyntax("Unsupported invariant literal")
        if isinstance(part, ast.Attribute):
            obj = visit(part.value)
            if not isinstance(obj, dict) or part.attr not in obj:
                raise UnsupportedSyntax(f"Unknown invariant property: {part.attr}")
            return obj[part.attr]
        if isinstance(part, ast.UnaryOp):
            value = visit(part.operand)
            if isinstance(part.op, ast.Not) and z3.is_bool(value): return z3.Not(value)
            if isinstance(part.op, ast.USub) and z3.is_arith(value): return -value
        if isinstance(part, ast.BoolOp):
            values = [visit(item) for item in part.values]
            if not all(z3.is_bool(item) for item in values):
                raise UnsupportedSyntax("Boolean operators require boolean expressions")
            if isinstance(part.op, ast.And): return z3.And(*values)
            if isinstance(part.op, ast.Or): return z3.Or(*values)
        if isinstance(part, ast.BinOp):
            a, b = visit(part.left), visit(part.right)
            if not z3.is_arith(a) or not z3.is_arith(b):
                raise UnsupportedSyntax("Arithmetic requires numeric values")
            if isinstance(part.op, ast.Add): return a + b
            if isinstance(part.op, ast.Sub): return a - b
            if isinstance(part.op, ast.Mult): return a * b
            if isinstance(part.op, ast.Div) and z3.is_rational_value(b) and b.as_fraction() != 0: return a / b
        if isinstance(part, ast.Compare):
            values = [visit(part.left), *(visit(item) for item in part.comparators)]
            checks = []
            for op, a, b in zip(part.ops, values, values[1:]):
                if not isinstance(a, z3.ExprRef) or not isinstance(b, z3.ExprRef):
                    raise UnsupportedSyntax("Compare primitive invariant values")
                if a.sort() != b.sort() and not (z3.is_arith(a) and z3.is_arith(b)):
                    raise UnsupportedSyntax("Invariant comparison types differ")
                if isinstance(op, ast.Eq): checks.append(a == b)
                elif isinstance(op, ast.NotEq): checks.append(a != b)
                elif z3.is_arith(a) and z3.is_arith(b):
                    if isinstance(op, ast.Lt): checks.append(a < b)
                    elif isinstance(op, ast.LtE): checks.append(a <= b)
                    elif isinstance(op, ast.Gt): checks.append(a > b)
                    elif isinstance(op, ast.GtE): checks.append(a >= b)
                    else: raise UnsupportedSyntax("Unsupported invariant comparison")
                else: raise UnsupportedSyntax("Ordering requires numeric values")
            return z3.And(*checks)
        raise UnsupportedSyntax(f"Unsupported invariant expression: {type(part).__name__}")
    return visit(node)


def _rule_bool(rule: ast.expr, inputs: dict[str, Any], value: Any, ctx: z3.Context) -> Any:
    accepted = outcome(value, ctx)
    if z3.is_false(z3.simplify(accepted)):
        return z3.BoolVal(True, ctx)
    condition = rule_value(rule, inputs, value, accepted, ctx)
    if not z3.is_bool(condition):
        raise UnsupportedSyntax("Invariant must evaluate to a boolean")
    return z3.Implies(accepted, condition)


def _solve_custom(source: str, rule_text: str) -> dict[str, Any]:
    program = parse_program(source, "custom")
    rule = parse_rule(rule_text, set(program.inputs))
    precondition = precondition_rule(source, set(program.inputs))
    ctx = z3.Context()
    inputs = {}
    for name, typ in program.inputs.items():
        inputs[name] = (z3.String(name, ctx) if typ == "string" else z3.Bool(name, ctx)
                        if typ == "boolean" else z3.Real(name, ctx))
    solver = z3.Solver(ctx=ctx)
    solver.set(timeout=3500)
    for value in inputs.values():
        if z3.is_arith(value):
            solver.add(value >= -LIMIT, value <= LIMIT)
    if precondition is not None:
        condition = rule_value(precondition, inputs, None, z3.BoolVal(True, ctx), ctx)
        if not z3.is_bool(condition):
            raise UnsupportedSyntax("@requires must evaluate to a boolean")
        solver.add(condition)
    initial = solver.check()
    if initial != z3.sat:
        return {"status": "UNKNOWN", "reason": "Preconditions are unsatisfiable within the input bounds"
                if initial == z3.unsat else "Could not establish precondition satisfiability"}
    paths, bad, good = [], [], []
    return_types: dict[str, set[str]] = {}
    for state in execute(program, inputs, ctx):
        if state.return_start is not None:
            kinds = return_types.setdefault(str(state.return_start), set())
            for _, item in alternatives(state.value, state.path):
                kinds.add(return_kind(item))
        for path, value in alternatives(state.value, state.path):
            value = None if state.threw else value
            valid = _rule_bool(rule, inputs, value, ctx)
            paths.append((path, value))
            bad.append(z3.And(path, z3.Not(valid)))
            good.append(z3.And(path, outcome(value, ctx), valid))
    if not paths:
        raise UnsupportedSyntax("No modeled return paths")
    solver.push()
    solver.add(z3.Not(z3.Or(*(path for path, _ in paths))))
    covered = solver.check()
    solver.pop()
    if covered != z3.unsat:
        return {"status": "UNKNOWN", "reason": "Could not establish return-path coverage"}
    solver.push()
    solver.add(z3.Or(*bad))
    status = solver.check()
    if status == z3.unknown:
        return {"status": "UNKNOWN", "reason": solver.reason_unknown()}
    if status == z3.sat:
        model = solver.model()
        for (path, value), violation in zip(paths, bad):
            if z3.is_true(model.eval(violation, model_completion=True)):
                return {"status": "SAT_BUG", "return_types": {k: sorted(v) for k, v in return_types.items()}, "case": {
                    "inputs": {k: decode(model, v) for k, v in inputs.items()},
                    "output": decode(model, value)}}
        return {"status": "UNKNOWN", "reason": "Could not extract a concrete example"}
    solver.pop()
    solver.add(z3.Or(*good))
    witnesses = []
    for _ in range(2):
        solver.push()
        for value in inputs.values():
            if z3.is_arith(value):
                solver.add(value >= 1, value <= 100, z3.IsInt(value))
        status = solver.check()
        model = solver.model() if status == z3.sat else None
        solver.pop()
        if model is None: break
        for path, value in paths:
            if z3.is_true(model.eval(z3.And(path, outcome(value, ctx)), model_completion=True)):
                witnesses.append({"inputs": {k: decode(model, v) for k, v in inputs.items()},
                                  "output": decode(model, value)})
                solver.add(z3.Or(*(v != model.eval(v, model_completion=True) for v in inputs.values())))
                break
    return {"status": "UNSAT_SAFE", "witnesses": witnesses}


def _constant(value: Any, ctx: z3.Context) -> Any:
    if value is None: return None
    if type(value) is bool: return z3.BoolVal(value, ctx)
    if isinstance(value, str): return z3.StringVal(value, ctx)
    if isinstance(value, (int, float)): return z3.RealVal(str(value), ctx)
    if isinstance(value, dict): return {k: _constant(v, ctx) for k, v in value.items()}
    raise UnsupportedSyntax("Unexpected concrete value")


def _concrete_valid(rule: ast.expr, inputs: dict[str, Any], record: dict[str, Any]) -> bool:
    ctx = z3.Context()
    return z3.is_true(z3.simplify(_rule_bool(rule, _constant(inputs, ctx), _constant(record["value"], ctx), ctx)))


def _precondition_holds(rule: ast.expr | None, inputs: dict[str, Any]) -> bool:
    if rule is None:
        return True
    ctx = z3.Context()
    value = rule_value(rule, _constant(inputs, ctx), None, z3.BoolVal(True, ctx), ctx)
    return z3.is_bool(value) and z3.is_true(z3.simplify(value))


def verify_custom(source: str, rule_text: str, *, progress: Callable[[str], None] | None = None,
                  generate_patch: bool = True) -> VerificationReport:
    started = time.perf_counter()
    stage = "ast_parse"

    def advance(next_stage: str) -> None:
        nonlocal stage
        stage = next_stage
        if progress:
            progress(next_stage)

    assumptions = [
        "The invariant is a Python-style boolean expression over input, result and accepted.",
        "@requires expressions restrict the input domain; @ensures expressions apply to accepted results.",
        "The invariant applies to accepted results. False, null, undefined, thrown errors and false outcome flags mean rejected.",
        "Numeric inputs are bounded to [-1e9, 1e9] using exact real arithmetic. JavaScript rounding is not modeled.",
        "Only pure TypeScript in the supported expression subset is modeled.",
    ]
    def report(verdict: Verdict, **fields: Any) -> CustomVerificationReport:
        metrics = fields.pop("metrics", Metrics())
        metrics.elapsed_ms = (time.perf_counter() - started) * 1000
        patch = fields.get("patch")
        fields.setdefault("fix_unavailable_reason", None if patch else
                          fields.get("reason") or "No counterexample to fix.")
        return CustomVerificationReport(verdict=verdict, metrics=metrics, model_assumptions=assumptions,
                                        fix_available=patch is not None, suggested_fix=patch,
                                        pipeline=pipeline_status(verdict, stage, patch is not None), **fields)
    try:
        program = parse_program(source, "custom")
        effective_rule = combined_rule(source, rule_text)
        rule = parse_rule(effective_rule, set(program.inputs))
        precondition = precondition_rule(source, set(program.inputs))
    except UnsupportedSyntax as exc:
        return report(Verdict.UNSUPPORTED_CONSTRUCT, reason=str(exc))
    advance("z3_solve")
    result = run_in_worker(_solve_custom, (source, effective_rule))
    status = result.get("status")
    if status == "UNSUPPORTED":
        return report(Verdict.UNSUPPORTED_CONSTRUCT, reason=result.get("reason"))
    if status not in {"SAT_BUG", "UNSAT_SAFE"}:
        return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason=result.get("reason") or "Solver returned unknown")
    try:
        advance("deno_confirm")
        if status == "SAT_BUG":
            case = result["case"]
            observed = run_program_cases(source, program, [case["inputs"]])[0]
            if (not _precondition_holds(precondition, case["inputs"])
                    or observed["outcome"] != "ACCEPTED" or not _same(observed["value"], case["output"])
                    or _concrete_valid(rule, case["inputs"], observed)):
                return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason="Deno did not confirm the violation")
            patch = None
            unavailable = "Automatic fix generation was disabled."
            if generate_patch:
                advance("patch_verify")
                patched, unavailable = propose_guard(source, program, rule, result.get("return_types", {}))
                if patched and patched != source:
                    check = verify_custom(patched, rule_text, generate_patch=False)
                    if check.verdict == Verdict.VERIFIED_BOUNDED:
                        diff = "".join(difflib.unified_diff(source.splitlines(keepends=True),
                            patched.splitlines(keepends=True), fromfile="custom.ts", tofile="custom.ts"))
                        patch = VerifiedPatch(source=patched, unified_diff=diff,
                                              liveness_witnesses_passed=check.metrics.liveness_witnesses)
                    else:
                        unavailable = "The proposed guard did not pass re-verification: " + check.verdict.value
            return report(Verdict.COUNTEREXAMPLE_PROVEN, reason="Custom invariant violated",
                          counterexample=Counterexample(inputs=case["inputs"], observed=observed, sandbox_confirmed=True),
                          patch=patch, fix_unavailable_reason=None if patch else unavailable,
                          metrics=Metrics(solver_status="SAT_BUG",
                              liveness_witnesses=patch.liveness_witnesses_passed if patch else 0))
        witnesses = result.get("witnesses", [])
        if len(witnesses) < 2:
            return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason="Two accepted reference cases were not found")
        observed = run_program_cases(source, program, [item["inputs"] for item in witnesses])
        count = sum(_precondition_holds(precondition, witness["inputs"])
                    and record["outcome"] == "ACCEPTED" and _same(record["value"], witness["output"])
                    and _concrete_valid(rule, witness["inputs"], record)
                    for record, witness in zip(observed, witnesses))
        if count != len(witnesses):
            return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason="Deno did not confirm reference cases")
        return report(Verdict.VERIFIED_BOUNDED,
                      metrics=Metrics(solver_status="UNSAT_SAFE", liveness_witnesses=count))
    except (ConcreteExecutionError, UnsupportedSyntax, ValueError, z3.Z3Exception) as exc:
        return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason=str(exc))


def render_rule(node: ast.expr, result_ref: str) -> str:
    if isinstance(node, ast.Name):
        names = {"result": result_ref, "accepted": "true", "input": "__pgInput"}
        if node.id in names:
            return names[node.id]
    if isinstance(node, ast.Attribute):
        return "(" + render_rule(node.value, result_ref) + ")." + node.attr
    if isinstance(node, ast.Constant):
        return json.dumps(node.value, ensure_ascii=True)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.Not, ast.USub)):
        return "(" + ("!" if isinstance(node.op, ast.Not) else "-") + render_rule(node.operand, result_ref) + ")"
    if isinstance(node, ast.BoolOp):
        op = " && " if isinstance(node.op, ast.And) else " || "
        return "(" + op.join(render_rule(item, result_ref) for item in node.values) + ")"
    if isinstance(node, ast.BinOp):
        op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}.get(type(node.op))
        if op:
            return "(" + render_rule(node.left, result_ref) + " " + op + " " + render_rule(node.right, result_ref) + ")"
    if isinstance(node, ast.Compare):
        values = [node.left, *node.comparators]
        checks = []
        for left, op, right in zip(values, node.ops, values[1:]):
            symbol = {ast.Eq: "===", ast.NotEq: "!==", ast.Lt: "<", ast.LtE: "<=",
                      ast.Gt: ">", ast.GtE: ">="}.get(type(op))
            if not symbol:
                break
            checks.append("(" + render_rule(left, result_ref) + " " + symbol + " " + render_rule(right, result_ref) + ")")
        else:
            return "(" + " && ".join(checks) + ")"
    raise ValueError("The invariant cannot be rendered as a TypeScript guard")


def propose_guard(source: str, program: Program, rule: ast.expr,
                  return_types: dict[str, list[str]]) -> tuple[str | None, str]:
    """Guard only violating results, then choose a valid fallback or reject."""
    if "__pg" in source:
        return None, "Generated variable names already occur in the source."
    refs = {}
    for local, binding in program.bindings.items():
        if isinstance(binding, dict):
            for key, name in binding.items():
                refs[name] = local + "." + key
        else:
            refs[binding] = local
    if set(refs) != set(program.inputs):
        return None, "The input bindings could not be captured."

    # Prefer bounds explicitly referenced by the invariant over unrelated inputs.
    referenced = []
    for node in ast.walk(rule):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "input":
            if node.attr not in referenced:
                referenced.append(node.attr)
    candidates = [name for name in referenced if program.inputs.get(name) == "number"]
    result_has_properties = any(isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                                and node.value.id == "result" for node in ast.walk(rule))
    if result_has_properties:
        candidates = []
    try:
        condition = render_rule(rule, "__pgResult")
        numeric_fallbacks = [("__pgInput." + name, render_rule(rule, "__pgInput." + name)) for name in candidates]
        if not result_has_properties:
            numeric_fallbacks.append(("0", render_rule(rule, "0")))
    except ValueError as exc:
        return None, str(exc)

    returns = []
    pending = [program.body]
    while pending:
        node = pending.pop()
        if node.type == "return_statement":
            returns.append(node)
        else:
            pending.extend(node.named_children)
    raw = source.encode("utf-8")
    edits = []
    for node in returns:
        kinds = return_types.get(str(node.start_byte), [])
        if not kinds or kinds == ["rejected"]:
            continue
        if len(kinds) != 1 or kinds[0] == "unmodeled":
            return None, "A return expression has mixed or unmodeled result types."
        kind = kinds[0]
        if len(node.named_children) != 1:
            continue
        expr = text(node.named_children[0])
        if kind == "boolean":
            accepted = "__pgResult"
        elif kind.startswith("object:"):
            flags = [flag for flag in kind.removeprefix("object:").split(",") if flag]
            accepted = " && ".join("__pgResult." + flag for flag in flags) or "true"
        else:
            accepted = "true"
        fallback = []
        if kind == "number":
            for value, check in numeric_fallbacks:
                fallback.append("if (" + check + ") return " + value + ";")
        # Throwing preserves the function's return type when no candidate meets
        # the postcondition. The original result is retained on every valid path.
        fallback.append('throw new Error("Business invariant violated");')
        replacement = ("{ const __pgResult = (" + expr + "); "
                       "if ((" + accepted + ") && !(" + condition + ")) { "
                       + " ".join(fallback) + " } return __pgResult; }")
        edits.append((node.start_byte, node.end_byte, replacement.encode("utf-8")))
    if not edits:
        return None, "No supported return expression could be guarded."
    input_object = "{ " + ", ".join(json.dumps(name) + ": " + ref for name, ref in refs.items()) + " }"
    edits.append((program.body.start_byte + 1, program.body.start_byte + 1,
                  ("\n  const __pgInput = " + input_object + ";\n").encode("utf-8")))
    for start, end, replacement in sorted(edits, reverse=True):
        raw = raw[:start] + replacement + raw[end:]
    return raw.decode("utf-8"), "No candidate guard passed re-verification."
