"""Bounded finance arithmetic checks in a Windows-spawn-safe worker."""

from __future__ import annotations

import multiprocessing as mp
from multiprocessing.connection import Connection
from typing import Any, Callable

import z3

from .finance_ir import Branch, Expression, Return, Statement, UnsupportedSyntax, parse_finance

LIMIT = 1_000_000_000
EPSILON = "0.000001"


def _expression(expr: Expression, variables: dict[str, Any], ctx: z3.Context) -> Any:
    if expr.op == "name":
        if expr.value not in variables:
            raise UnsupportedSyntax(f"Unknown arithmetic name: {expr.value}")
        return variables[expr.value]
    if expr.op == "number":
        return z3.RealVal(expr.value, ctx=ctx)
    if expr.op == "boolean":
        return z3.BoolVal(expr.value == "true", ctx=ctx)
    args = [_expression(arg, variables, ctx) for arg in expr.args]
    if expr.op == "unary-" and z3.is_arith(args[0]):
        return -args[0]
    if expr.op == "unary!" and z3.is_bool(args[0]):
        return z3.Not(args[0])
    if len(args) == 2:
        a, b = args
        if expr.op in {"===", "!=="} and a.sort() == b.sort():
            return a == b if expr.op == "===" else a != b
        if z3.is_arith(a) and z3.is_arith(b):
            operations = {
                "+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b,
                ">": lambda: a > b, ">=": lambda: a >= b,
                "<": lambda: a < b, "<=": lambda: a <= b,
            }
            if expr.op in operations:
                return operations[expr.op]()
    raise UnsupportedSyntax(f"Unmodeled operand types for {expr.op}")


def _execute(
    statements: tuple[Statement, ...],
    paths: list[Any],
    variables: dict[str, Any],
    ctx: z3.Context,
) -> tuple[list[Any], list[tuple[Any, dict[str, Any]]]]:
    returns: list[tuple[Any, dict[str, Any]]] = []
    for statement in statements:
        if not paths:
            break
        if isinstance(statement, Return):
            values = {key: _expression(value, variables, ctx) for key, value in statement.values.items()}
            if not z3.is_bool(values["ok"]) or not all(
                z3.is_arith(values[key]) for key in ("senderBalance", "receiverBalance")
            ):
                raise UnsupportedSyntax("Unexpected finance return types")
            returns.extend((path, values) for path in paths)
            paths = []
        elif isinstance(statement, Branch):
            condition = _expression(statement.condition, variables, ctx)
            if not z3.is_bool(condition):
                raise UnsupportedSyntax("Conditions must be boolean")
            then_paths = [z3.And(path, condition) for path in paths]
            else_paths = [z3.And(path, z3.Not(condition)) for path in paths]
            then_remaining, then_returns = _execute(statement.then_body, then_paths, variables, ctx)
            else_remaining, else_returns = _execute(statement.else_body, else_paths, variables, ctx)
            paths = then_remaining + else_remaining
            returns.extend(then_returns + else_returns)
    return paths, returns


def _number(model: z3.ModelRef, expr: Any) -> int | float | bool:
    value = model.eval(expr, model_completion=True)
    if z3.is_true(value):
        return True
    if z3.is_false(value):
        return False
    if z3.is_rational_value(value):
        numerator, denominator = value.numerator_as_long(), value.denominator_as_long()
        return numerator if denominator == 1 else numerator / denominator
    raise ValueError("The model contains a non-rational value")


def _solve_finance(source: str) -> dict[str, Any]:
    function = parse_finance(source)
    ctx = z3.Context()
    sender, receiver, amount = (z3.Real(name, ctx=ctx) for name in ("senderBalance", "receiverBalance", "amount"))
    variables = {"senderBalance": sender, "receiverBalance": receiver, "amount": amount}
    epsilon = z3.RealVal(EPSILON, ctx=ctx)
    preconditions = [
        sender >= 0, sender <= LIMIT, receiver >= 0, receiver <= LIMIT,
        amount >= -LIMIT, amount <= LIMIT,
        z3.Or(amount == 0, amount >= epsilon, amount <= -epsilon),
    ]
    solver = z3.Solver(ctx=ctx)
    solver.add(*preconditions)
    pre = solver.check()
    if pre != z3.sat:
        return {"status": "UNKNOWN", "reason": "Preconditions are not satisfiable"}
    _, returns = _execute(function.body, [z3.BoolVal(True, ctx=ctx)], variables, ctx)
    if not returns:
        raise UnsupportedSyntax("No modeled return")
    solver.push()
    solver.add(z3.Not(z3.Or(*(path for path, _ in returns))))
    coverage = solver.check()
    solver.pop()
    if coverage != z3.unsat:
        raise UnsupportedSyntax("The function does not return on every modeled path")

    # Each return path is disjoint. The final value is used only when its path holds.
    output: dict[str, Any] = {}
    for key in ("ok", "senderBalance", "receiverBalance"):
        value = returns[-1][1][key]
        for path, fields in reversed(returns[:-1]):
            value = z3.If(path, fields[key], value)
        output[key] = value
    ok, out_sender, out_receiver = (output[key] for key in ("ok", "senderBalance", "receiverBalance"))
    violations = z3.Or(
        z3.And(ok, amount <= 0),
        z3.And(ok, out_sender + out_receiver != sender + receiver),
        z3.And(ok, z3.Or(out_sender < 0, out_receiver < 0, amount > sender)),
        z3.And(ok, z3.Or(out_sender != sender - amount, out_receiver != receiver + amount)),
        z3.And(z3.Not(ok), z3.Or(out_sender != sender, out_receiver != receiver)),
    )

    def record(model: z3.ModelRef) -> dict[str, Any]:
        return {
            "inputs": {key: _number(model, value) for key, value in variables.items()},
            "output": {key: _number(model, value) for key, value in output.items()},
        }

    solver.push()
    solver.add(violations)
    result = solver.check()
    counterexample = None
    if result == z3.sat:
        model = solver.model()
        # Prefer simple integral examples when they also satisfy the violation.
        solver.push()
        solver.add(sender == 10, receiver == 5, amount == -1)
        if solver.check() == z3.sat:
            model = solver.model()
        solver.pop()
        counterexample = record(model)
    solver.pop()
    if result == z3.unknown:
        return {"status": "UNKNOWN", "reason": "Solver returned unknown"}

    witnesses = []
    for value in (10, 25):
        solver.push()
        solver.add(sender == 100, receiver == 20, amount == value, ok)
        solver.add(out_sender == sender - amount, out_receiver == receiver + amount)
        if solver.check() == z3.sat:
            witnesses.append(record(solver.model()))
        solver.pop()
    return {
        "status": "SAT_BUG" if result == z3.sat else "UNSAT_SAFE",
        "counterexample": counterexample,
        "witnesses": witnesses,
    }


def _worker_entry(connection: Connection, task: Callable[..., Any], args: tuple[Any, ...]) -> None:
    try:
        connection.send(task(*args))
    except UnsupportedSyntax as exc:
        connection.send({"status": "UNSUPPORTED", "reason": str(exc)})
    except Exception as exc:
        connection.send({"status": "UNKNOWN", "reason": f"{type(exc).__name__}: {exc}"})
    finally:
        connection.close()


def run_in_worker(task: Callable[..., Any], args: tuple[Any, ...], timeout: float = 5.0) -> Any:
    """Run a picklable task in a spawned process and kill it on timeout."""
    context = mp.get_context("spawn")
    parent, child = context.Pipe(duplex=False)
    process = context.Process(target=_worker_entry, args=(child, task, args))
    process.start()
    child.close()
    try:
        if not parent.poll(timeout):
            return {"status": "UNKNOWN", "reason": "Worker timed out"}
        try:
            return parent.recv()
        except EOFError:
            return {"status": "UNKNOWN", "reason": "Worker exited without a result"}
    finally:
        parent.close()
        process.join(timeout=0.1)
        if process.is_alive():
            process.kill()
            process.join()
        process.close()


def solve_finance(source: str) -> dict[str, Any]:
    return run_in_worker(_solve_finance, (source,))
