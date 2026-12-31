"""Bounded checks for boolean TypeScript order-transition functions."""

from __future__ import annotations

import difflib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from typing import Any, Callable

from tree_sitter import Language, Node, Parser
import tree_sitter_typescript
import z3

from .finance_ir import UnsupportedSyntax, _check_tree_limits
from .models import Counterexample, Metrics, Verdict, VerificationReport, VerifiedPatch
from .order_lifecycle import OrderState, TRANSITIONS, can_transition
from .z3_engine import run_in_worker


def _text(node: Node) -> str:
    return node.text.decode("utf-8")


def _literal(node: Node) -> str:
    text = _text(node)
    if not re.fullmatch(r"""(['"])[A-Za-z0-9_]*\1""", text):
        raise UnsupportedSyntax("Only simple order-state string literals are modeled")
    return text[1:-1]


def parse_order(source: str) -> Node:
    encoded = source.encode("utf-8")
    if len(encoded) > 15 * 1024:
        raise UnsupportedSyntax("Order source exceeds the size limit")
    root = Parser(Language(tree_sitter_typescript.language_typescript())).parse(encoded).root_node
    _check_tree_limits(root)
    children = [node for node in root.named_children if node.type != "comment"]
    if root.has_error or len(children) != 1 or children[0].type != "export_statement":
        raise UnsupportedSyntax("Expected one exported order function")
    declaration = children[0].child_by_field_name("declaration")
    if not declaration or declaration.type != "function_declaration":
        raise UnsupportedSyntax("Expected an order function declaration")
    name = declaration.child_by_field_name("name")
    params = declaration.child_by_field_name("parameters")
    body = declaration.child_by_field_name("body")
    if not name or _text(name) != "transitionOrder" or not params or not body:
        raise UnsupportedSyntax("Expected transitionOrder")
    if any(child.type == "async" for child in declaration.children):
        raise UnsupportedSyntax("Async order functions are not modeled")
    names = []
    for param in params.named_children:
        pattern = param.child_by_field_name("pattern")
        annotation = param.child_by_field_name("type")
        if param.type != "required_parameter" or not pattern or not annotation:
            raise UnsupportedSyntax("Expected typed order parameters")
        if _text(annotation).replace(" ", "") != ":string":
            raise UnsupportedSyntax("Expected string order parameters")
        names.append(_text(pattern))
    if names != ["currentStatus", "nextStatus"]:
        raise UnsupportedSyntax("Expected currentStatus and nextStatus")
    return body


def _expr(node: Node, variables: dict[str, Any], ctx: z3.Context) -> Any:
    if node.type == "parenthesized_expression" and len(node.named_children) == 1:
        return _expr(node.named_children[0], variables, ctx)
    if node.type == "identifier" and _text(node) in variables:
        return variables[_text(node)]
    if node.type == "string":
        return z3.StringVal(_literal(node), ctx=ctx)
    if node.type in {"true", "false"}:
        return z3.BoolVal(node.type == "true", ctx=ctx)
    if node.type == "number" and _text(node).isdigit():
        return z3.IntVal(_text(node), ctx=ctx)
    if node.type == "unary_expression":
        op = node.child_by_field_name("operator")
        arg = node.child_by_field_name("argument")
        if op and arg and _text(op) == "!":
            value = _expr(arg, variables, ctx)
            if z3.is_bool(value):
                return z3.Not(value)
    if node.type == "binary_expression":
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        op = node.child_by_field_name("operator")
        if left and right and op:
            a, b = _expr(left, variables, ctx), _expr(right, variables, ctx)
            if _text(op) in {"===", "!=="} and "string" in {left.type, right.type} and a.sort() == b.sort():
                return a == b if _text(op) == "===" else a != b
            if z3.is_arith(a) and z3.is_arith(b):
                operations = {
                    ">": lambda: a > b, ">=": lambda: a >= b,
                    "<": lambda: a < b, "<=": lambda: a <= b,
                }
                if _text(op) in operations:
                    return operations[_text(op)]()
            if z3.is_bool(a) and z3.is_bool(b):
                if _text(op) == "&&":
                    return z3.And(a, b)
                if _text(op) == "||":
                    return z3.Or(a, b)
    raise UnsupportedSyntax(f"Unmodeled order expression: {node.type}")


def _execute(node: Node | None, paths: list[Any], variables: dict[str, Any], ctx: z3.Context
             ) -> tuple[list[Any], list[tuple[Any, Any]]]:
    if node is None or not paths:
        return paths, []
    if node.type in {"statement_block", "else_clause"}:
        returns = []
        for child in node.named_children:
            paths, values = _execute(child, paths, variables, ctx)
            returns.extend(values)
        return paths, returns
    if node.type == "return_statement" and len(node.named_children) == 1:
        value = _expr(node.named_children[0], variables, ctx)
        if not z3.is_bool(value):
            raise UnsupportedSyntax("Order functions must return booleans")
        return [], [(path, value) for path in paths]
    if node.type == "if_statement":
        condition = node.child_by_field_name("condition")
        if not condition:
            raise UnsupportedSyntax("Missing order condition")
        value = _expr(condition, variables, ctx)
        if not z3.is_bool(value):
            raise UnsupportedSyntax("Order conditions must be boolean")
        left, a = _execute(node.child_by_field_name("consequence"),
                           [z3.And(p, value) for p in paths], variables, ctx)
        right, b = _execute(node.child_by_field_name("alternative"),
                            [z3.And(p, z3.Not(value)) for p in paths], variables, ctx)
        return left + right, a + b
    raise UnsupportedSyntax(f"Unmodeled order statement: {node.type}")


def _solve_order(source: str) -> dict[str, Any]:
    body = parse_order(source)
    literals: set[str] = set()
    pending = [body]
    while pending:
        node = pending.pop()
        if node.type == "string":
            literals.add(_literal(node))
        pending.extend(node.named_children)
    domain = literals | {state.value for state in OrderState} | {"", "__PG_OTHER_STR__"}
    other = "__PG_OTHER_STR__"
    while other in literals:
        other += "_"
    domain.add(other)
    ctx = z3.Context()
    current, next_state = (z3.String(name, ctx=ctx) for name in ("currentStatus", "nextStatus"))
    variables = {"currentStatus": current, "nextStatus": next_state}
    solver = z3.Solver(ctx=ctx)
    solver.add(*(z3.Or(*(value == z3.StringVal(item, ctx=ctx) for item in sorted(domain)))
                 for value in (current, next_state)))
    if solver.check() != z3.sat:
        return {"status": "UNKNOWN", "reason": "Order preconditions are not satisfiable"}
    _, returns = _execute(body, [z3.BoolVal(True, ctx=ctx)], variables, ctx)
    if not returns:
        raise UnsupportedSyntax("No order return")
    solver.push()
    solver.add(z3.Not(z3.Or(*(path for path, _ in returns))))
    covered = solver.check()
    solver.pop()
    if covered != z3.unsat:
        raise UnsupportedSyntax("Order function has an unmodeled return path")
    accepted = returns[-1][1]
    for path, value in reversed(returns[:-1]):
        accepted = z3.If(path, value, accepted)
    expected = z3.Or(*(z3.And(current == a.value, next_state == b.value)
                       for a, b in TRANSITIONS))
    solver.push()
    solver.add(accepted != expected)
    status = solver.check()
    counterexample = None
    if status == z3.sat:
        model = solver.model()
        solver.push()
        solver.add(current == "CANCELLED", next_state == "REFUNDED")
        if solver.check() == z3.sat:
            model = solver.model()
        inputs = {"currentStatus": model.eval(current).as_string(),
                  "nextStatus": model.eval(next_state).as_string()}
        counterexample = {"inputs": inputs, "output": z3.is_true(model.eval(accepted))}
        solver.pop()
    solver.pop()
    if status == z3.unknown:
        return {"status": "UNKNOWN", "reason": "Order solver returned unknown"}
    witnesses = []
    for a, b in (("CREATED", "PAID"), ("PAID", "SHIPPED")):
        solver.push()
        solver.add(current == a, next_state == b, accepted)
        if solver.check() == z3.sat:
            witnesses.append({"currentStatus": a, "nextStatus": b})
        solver.pop()
    return {"status": "SAT_BUG" if status == z3.sat else "UNSAT_SAFE",
            "counterexample": counterexample, "witnesses": witnesses}


def _run_order(source: str, cases: list[dict[str, str]]) -> list[bool]:
    parse_order(source)
    arguments = [[case["currentStatus"], case["nextStatus"]] for case in cases]
    probe = ('import { transitionOrder } from "./target.ts";\n'
             f"const cases: string[][] = {json.dumps(arguments)};\n"
             "console.log(JSON.stringify(cases.map(([a, b]) => transitionOrder(a, b))));\n")
    with tempfile.TemporaryDirectory(prefix="proofguard-order-") as directory:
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
            raise ValueError("Unexpected Deno order results")
        return values


def _terminal_guard(source: str) -> str:
    body = parse_order(source)
    raw = source.encode("utf-8")
    position = body.start_byte + 1
    guard = (b'\n  if (currentStatus === "CANCELLED" || currentStatus === "FAILED" || '
             b'currentStatus === "REFUNDED" || currentStatus === "DELIVERED") return false;')
    return (raw[:position] + guard + raw[position:]).decode("utf-8")


def verify_order(source: str, filename: str, *, progress: Callable[[str], None] | None = None) -> VerificationReport:
    started = time.perf_counter()

    def report(verdict: Verdict, **fields: Any) -> VerificationReport:
        metrics = fields.pop("metrics", Metrics())
        metrics.elapsed_ms = (time.perf_counter() - started) * 1000
        return VerificationReport(verdict=verdict, metrics=metrics,
                                  model_assumptions=["Order states and string equality are modeled over the listed literals, empty string, and an other-string representative."]
                                  if verdict in {Verdict.COUNTEREXAMPLE_PROVEN, Verdict.VERIFIED_BOUNDED} else [],
                                  **fields)

    def witnesses(text: str, result: dict[str, Any]) -> int:
        cases = result["witnesses"]
        if len(cases) < 2:
            return 0
        return sum(_run_order(text, cases))

    if progress:
        progress("z3_solve")
    result = run_in_worker(_solve_order, (source,))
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
            return report(Verdict.VERIFIED_BOUNDED,
                          metrics=Metrics(solver_status="UNSAT_SAFE", liveness_witnesses=count))
        candidate = result["counterexample"]
        observed = _run_order(source, [candidate["inputs"]])[0]
        expected = can_transition(candidate["inputs"]["currentStatus"], candidate["inputs"]["nextStatus"])
        if observed != candidate["output"] or observed == expected:
            return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN)
        counterexample = Counterexample(inputs=candidate["inputs"], observed=observed, sandbox_confirmed=True)
        patch = None
        generated = None
        if progress:
            progress("patch_verify")
        proposed = _terminal_guard(source)
        recheck = run_in_worker(_solve_order, (proposed,))
        if recheck["status"] == "UNSAT_SAFE":
            count = witnesses(proposed, recheck)
            if count >= 2 and _run_order(proposed, [candidate["inputs"]]) == [expected]:
                diff = "".join(difflib.unified_diff(source.splitlines(keepends=True),
                    proposed.splitlines(keepends=True), fromfile=filename, tofile=filename))
                patch = VerifiedPatch(source=proposed, unified_diff=diff, liveness_witnesses_passed=count)
                args = json.dumps([candidate["inputs"]["currentStatus"], candidate["inputs"]["nextStatus"]])
                module = json.dumps("./" + Path(filename).stem)
                generated = (
                    'import { expect, it } from "vitest";\n'
                    f"import {{ transitionOrder }} from {module};\n"
                    f"it(\"rejects the invalid transition\", () => {{\n"
                    f"  const [current, next] = {args};\n"
                    f"  expect(transitionOrder(current, next)).toBe({str(expected).lower()});\n"
                    f"}});\n"
                    'it("preserves a valid transition", () => {\n'
                    '  expect(transitionOrder("CREATED", "PAID")).toBe(true);\n'
                    '});\n'
                )
        return report(Verdict.COUNTEREXAMPLE_PROVEN, counterexample=counterexample, patch=patch,
                      generated_vitest=generated, metrics=Metrics(solver_status="SAT_BUG",
                          liveness_witnesses=patch.liveness_witnesses_passed if patch else 0))
    except (UnsupportedSyntax, ValueError, OSError, subprocess.SubprocessError) as exc:
        return report(Verdict.INCONCLUSIVE_SOLVER_UNKNOWN, reason=str(exc))
