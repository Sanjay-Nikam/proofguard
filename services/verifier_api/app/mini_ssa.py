"""A bounded symbolic interpreter for a pure subset of TypeScript.

Values are Z3 expressions or immutable Python containers of symbolic values.
Each branch carries its own environment, so assignments create new SSA values.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
import re
from typing import Any, Callable

from tree_sitter import Language, Node, Parser
import tree_sitter_typescript
import z3

from .finance_ir import UnsupportedSyntax, _check_tree_limits

UNDEFINED = object()
MAX_PATHS = 128


def text(node: Node) -> str:
    return node.text.decode("utf-8")


def field(node: Node, name: str) -> Node:
    child = node.child_by_field_name(name)
    if child is None:
        raise UnsupportedSyntax(f"Missing {name} in {node.type}")
    return child


def literal_string(node: Node) -> str:
    raw = text(node)
    try:
        value = ast.literal_eval(raw)
    except (SyntaxError, ValueError) as exc:
        raise UnsupportedSyntax("Unsupported string literal") from exc
    if not isinstance(value, str):
        raise UnsupportedSyntax("Expected a string literal")
    return value


def normalized(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


# These are semantic input names, independent of function names and file paths.
ALIASES = {
    "finance": {
        "sender": ("senderBalance", "fromBalance", "balance", "available", "sender", "from", "sourceBalance"),
        "receiver": ("receiverBalance", "toBalance", "receiver", "to", "recipient", "destinationBalance"),
        "amount": ("amount", "transferAmount", "value"),
        "price": ("price", "basePrice", "originalPrice"),
        "percent": ("percent", "percentage", "discountPercent", "discountPercentage"),
        "total": ("total", "invoiceTotal", "subtotal"),
        "fee": ("fee", "fees", "invoiceFee"),
    },
    "subscription": {
        "tier": ("tier", "planTier", "plan"),
        "requested": ("requestedSeats", "seats", "requested", "count", "add"),
        "limit": ("maxSeats", "limit", "remaining", "capacity", "max"),
        "used": ("used", "usedSeats", "consumed", "currentUsage"),
        "day": ("currentDay", "day", "today"),
        "expiry": ("planExpiresDay", "expires", "expiresDay", "endDay", "expiry"),
    },
    "order_state": {
        "current": ("currentStatus", "currentState", "current", "from", "state"),
        "next": ("nextStatus", "nextState", "next", "to", "target", "requested"),
    },
}
ROLE_TYPES = {
    "finance": {"sender": "number", "receiver": "number", "amount": "number", "price": "number",
                "percent": "number", "total": "number", "fee": "number"},
    "subscription": {"tier": "string", "requested": "number", "limit": "number",
                     "day": "number", "expiry": "number", "used": "number"},
    "order_state": {"current": "string", "next": "string"},
}


def role_for(name: str, domain: str) -> str | None:
    key = normalized(name)
    for role, aliases in ALIASES[domain].items():
        if any(key == normalized(alias) for alias in aliases):
            return role
    return None


def contract(domain: str, roles: set[str]) -> str | None:
    if domain == "finance":
        if {"sender", "receiver", "amount"} <= roles and len(roles) == 3:
            return "transfer"
        if roles == {"price", "percent"}:
            return "discount"
        if roles == {"total", "fee"}:
            return "invoice"
    elif domain == "subscription":
        if roles == {"tier"}:
            return "tier_eligibility"
        if {"requested", "limit"} <= roles and (("day" in roles) == ("expiry" in roles)):
            return "quota"
    elif domain == "order_state" and roles == {"current", "next"}:
        return "transition"
    return None


def check_pure(root: Node) -> None:
    """Reject constructs outside the deterministic expression subset."""
    pending = [root]
    while pending:
        node = pending.pop()
        kind = node.type
        if kind in {"import_statement", "import", "await_expression", "for_statement", "for_in_statement",
                    "while_statement", "do_statement", "yield_expression"}:
            label = {"import_statement": "import", "import": "import", "await_expression": "await",
                     "for_statement": "for", "for_in_statement": "for", "while_statement": "while",
                     "do_statement": "do", "yield_expression": "yield"}[kind]
            raise UnsupportedSyntax(f"Unsupported construct: {label}")
        if kind == "async":
            raise UnsupportedSyntax("Unsupported construct: async")
        if kind == "call_expression":
            fn = field(node, "function")
            name = text(fn)
            if name in {"fetch", "Date.now", "Math.random"}:
                raise UnsupportedSyntax(f"Unsupported construct: {name}")
        if kind == "member_expression":
            name = text(node)
            if name == "process.env" or name == "fs" or name.startswith("fs."):
                raise UnsupportedSyntax(f"Unsupported construct: {name}")
        if kind == "identifier" and text(node) in {"fetch", "fs"}:
            raise UnsupportedSyntax(f"Unsupported construct: {text(node)}")
        if kind == "new_expression":
            constructor = text(field(node, "constructor"))
            if constructor not in {"Error", "Set"}:
                raise UnsupportedSyntax(f"Unsupported construct: new {constructor}")
        pending.extend(node.children)


@dataclass
class Program:
    name: str
    domain: str
    contract: str
    arguments: list[Any]  # input name, or an object mapping property names to input names
    inputs: dict[str, str]
    roles: dict[str, str]  # semantic role -> input name
    bindings: dict[str, str | dict[str, str]]
    body: Node
    strings: set[str]


def parse_program(source: str, domain: str = "auto") -> Program:
    raw = source.encode("utf-8")
    limit = 50 * 1024 if domain == "custom" else 15 * 1024
    if len(raw) > limit:
        raise UnsupportedSyntax(f"Source exceeds {limit // 1024} KiB")
    root = Parser(Language(tree_sitter_typescript.language_typescript())).parse(raw).root_node
    _check_tree_limits(root)
    if root.has_error:
        raise UnsupportedSyntax("Invalid TypeScript syntax")
    check_pure(root)
    types: dict[str, Node] = {}
    functions = []
    for child in root.named_children:
        if child.type == "comment":
            continue
        if child.type in {"interface_declaration", "type_alias_declaration"}:
            types[text(field(child, "name"))] = field(child, "body" if child.type == "interface_declaration" else "value")
        elif child.type == "export_statement":
            decl = child.child_by_field_name("declaration")
            if decl and decl.type in {"interface_declaration", "type_alias_declaration"}:
                types[text(field(decl, "name"))] = field(decl, "body" if decl.type == "interface_declaration" else "value")
            elif decl and decl.type == "function_declaration":
                functions.append(decl)
            elif decl and decl.type in {"lexical_declaration", "variable_declaration"}:
                raise UnsupportedSyntax(f"Unsupported construct: module-level {text(decl).split()[0]}")
            else:
                raise UnsupportedSyntax("Expected an exported function declaration")
        elif child.type in {"lexical_declaration", "variable_declaration"}:
            raise UnsupportedSyntax(f"Unsupported construct: module-level {text(child).split()[0]}")
        else:
            raise UnsupportedSyntax(f"Unmodeled top-level construct: {child.type}")
    if len(functions) != 1:
        raise UnsupportedSyntax("Expected one exported function")
    fn = functions[0]
    name, params, body = (text(field(fn, "name")), field(fn, "parameters"), field(fn, "body"))
    descriptions = []
    for param in params.named_children:
        if param.type != "required_parameter":
            raise UnsupportedSyntax("Optional and rest parameters are not modeled")
        pattern = field(param, "pattern")
        annotation = param.child_by_field_name("type")
        if not annotation or len(annotation.named_children) != 1:
            raise UnsupportedSyntax("Parameters require type annotations")
        typ = annotation.named_children[0]
        if typ.type == "type_identifier":
            typ = types.get(text(typ), typ)
        if pattern.type == "identifier" and typ.type == "predefined_type":
            descriptions.append(("scalar", text(pattern), text(typ), None))
        elif pattern.type in {"identifier", "object_pattern"}:
            if typ.type not in {"object_type", "interface_body"}:
                raise UnsupportedSyntax("Object parameters require a declared object type")
            props = {}
            for prop in typ.named_children:
                if prop.type == "comment":
                    continue
                if prop.type != "property_signature" or any(c.type == "?" for c in prop.children):
                    raise UnsupportedSyntax("Only required object properties are modeled")
                annotation = field(prop, "type")
                if len(annotation.named_children) != 1:
                    raise UnsupportedSyntax("Expected a primitive property type")
                props[text(field(prop, "name"))] = text(annotation.named_children[0])
            if pattern.type == "identifier":
                bindings = {key: key for key in props}
                local = text(pattern)
            else:
                bindings = {}
                for item in pattern.named_children:
                    if item.type == "shorthand_property_identifier_pattern":
                        bindings[text(item)] = text(item)
                    elif item.type == "pair_pattern":
                        key, value = field(item, "key"), field(item, "value")
                        if key.type != "property_identifier" or value.type != "identifier":
                            raise UnsupportedSyntax("Only simple object destructuring is modeled")
                        bindings[text(key)] = text(value)
                    else:
                        raise UnsupportedSyntax(f"Unmodeled destructuring: {item.type}")
                local = None
            if not bindings or any(key not in props for key in bindings):
                raise UnsupportedSyntax("Missing object parameter property types")
            descriptions.append(("object", local, props, bindings))
        else:
            raise UnsupportedSyntax("Unsupported parameter shape")

    if domain == "custom":
        inputs, args, bindings = {}, [], {}
        for kind, local, typ, mapping in descriptions:
            fields = {local: typ} if kind == "scalar" else {key: typ[key] for key in mapping}
            for key, actual_type in fields.items():
                if actual_type not in {"number", "string", "boolean"} or key in inputs:
                    raise UnsupportedSyntax("Custom inputs require unique primitive names and types")
                inputs[key] = actual_type
            if kind == "scalar":
                args.append(local)
                bindings[local] = local
            else:
                arg = {key: key for key in fields}
                args.append(arg)
                if local is not None:
                    bindings[local] = arg
                else:
                    bindings.update({alias: key for key, alias in mapping.items()})
        if not inputs:
            raise UnsupportedSyntax("Custom functions require at least one typed input")
        strings = set()
        pending = [body]
        while pending:
            node = pending.pop()
            if node.type == "string":
                strings.add(literal_string(node))
            pending.extend(node.named_children)
        return Program(name, "custom", "custom", args, inputs, {}, bindings, body, strings)

    candidates = []
    domains = list(ALIASES) if domain == "auto" else [domain]
    for candidate in domains:
        if candidate not in ALIASES:
            continue
        roles, inputs = {}, {}
        args, bindings = [], {}
        valid = True
        for kind, local, typ, mapping in descriptions:
            fields = {local: typ} if kind == "scalar" else {key: typ[key] for key in mapping}
            arg = {}
            for key, actual_type in fields.items():
                role = role_for(key, candidate)
                if (role is None or ROLE_TYPES[candidate][role] != actual_type
                        or role in roles or key in inputs):
                    valid = False
                    break
                roles[role], inputs[key] = key, actual_type
                arg[key] = key
            if not valid:
                break
            if kind == "scalar":
                args.append(local)
                bindings[local] = local
            else:
                args.append(arg)
                if local is not None:
                    bindings[local] = arg
                else:
                    bindings.update({alias: key for key, alias in mapping.items()})
        shape = contract(candidate, set(roles)) if valid else None
        if shape:
            candidates.append((candidate, shape, args, inputs, roles, bindings))
    if len(candidates) != 1:
        raise UnsupportedSyntax("Cannot infer an unambiguous business contract from parameter names and types")
    domain, shape, args, inputs, roles, bindings = candidates[0]
    strings = set()
    pending = [body]
    while pending:
        node = pending.pop()
        if node.type == "string":
            strings.add(literal_string(node))
        pending.extend(node.named_children)
    return Program(name, domain, shape, args, inputs, roles, bindings, body, strings)


@dataclass(frozen=True)
class Collection:
    kind: str
    items: tuple[Any, ...]


@dataclass(frozen=True)
class Choice:
    condition: Any
    yes: Any
    no: Any


def lift(fn: Callable[..., Any], *values: Any) -> Any:
    for index, value in enumerate(values):
        if isinstance(value, Choice):
            before, after = values[:index], values[index + 1:]
            return Choice(value.condition, lift(fn, *before, value.yes, *after),
                          lift(fn, *before, value.no, *after))
    return fn(*values)


def truth(value: Any, ctx: z3.Context) -> Any:
    if isinstance(value, Choice):
        return z3.If(value.condition, truth(value.yes, ctx), truth(value.no, ctx))
    if value is None or value is UNDEFINED:
        return z3.BoolVal(False, ctx)
    if z3.is_bool(value):
        return value
    if z3.is_arith(value):
        return value != 0
    if z3.is_string(value):
        return value != z3.StringVal("", ctx)
    if isinstance(value, (dict, Collection)):
        return z3.BoolVal(True, ctx)
    raise UnsupportedSyntax("Unmodeled truth value")


def equal(a: Any, b: Any, ctx: z3.Context) -> Any:
    if a is None or a is UNDEFINED or b is None or b is UNDEFINED:
        return z3.BoolVal(a is b, ctx)
    if isinstance(a, (dict, Collection)) or isinstance(b, (dict, Collection)):
        raise UnsupportedSyntax("Object identity is not modeled")
    if not isinstance(a, z3.ExprRef) or not isinstance(b, z3.ExprRef):
        raise UnsupportedSyntax("Unmodeled equality")
    if a.sort() != b.sort() and not (z3.is_arith(a) and z3.is_arith(b)):
        return z3.BoolVal(False, ctx)
    return a == b


def expression(node: Node, env: dict[str, Any], ctx: z3.Context) -> Any:
    kind = node.type
    if kind == "parenthesized_expression" and len(node.named_children) == 1:
        return expression(node.named_children[0], env, ctx)
    if kind in {"identifier", "shorthand_property_identifier"}:
        name = text(node)
        if name in env:
            return env[name]
        if name == "undefined":
            return UNDEFINED
        raise UnsupportedSyntax(f"Unknown local value: {name}")
    if kind in {"true", "false"}:
        return z3.BoolVal(kind == "true", ctx)
    if kind == "null":
        return None
    if kind == "undefined":
        return UNDEFINED
    if kind == "string":
        return z3.StringVal(literal_string(node), ctx)
    if kind == "number":
        raw = text(node)
        if len(raw) > 64 or not re.fullmatch(r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", raw):
            raise UnsupportedSyntax("Only bounded decimal literals are modeled")
        try:
            number = Decimal(raw)
            if abs(number.adjusted()) > 12:
                raise UnsupportedSyntax("Numeric literal exceeds modeled range")
            return z3.RealVal(format(number, "f"), ctx)
        except InvalidOperation as exc:
            raise UnsupportedSyntax("Invalid numeric literal") from exc
    if kind == "object":
        result = {}
        for child in node.named_children:
            if child.type == "comment":
                continue
            if child.type == "shorthand_property_identifier":
                key, value = text(child), expression(child, env, ctx)
            elif child.type == "pair":
                key_node = field(child, "key")
                key = literal_string(key_node) if key_node.type == "string" else text(key_node)
                if key_node.type not in {"property_identifier", "string"}:
                    raise UnsupportedSyntax("Computed object keys are not modeled")
                value = expression(field(child, "value"), env, ctx)
            else:
                raise UnsupportedSyntax(f"Unmodeled object property: {child.type}")
            if key in result:
                raise UnsupportedSyntax("Duplicate object property")
            result[key] = value
        return result
    if kind == "member_expression":
        obj = expression(field(node, "object"), env, ctx)
        key = text(field(node, "property"))
        def get(value):
            if not isinstance(value, dict) or key not in value:
                raise UnsupportedSyntax(f"Unknown object property: {key}")
            return value[key]
        return lift(get, obj)
    if kind == "array":
        return Collection("array", tuple(expression(child, env, ctx) for child in node.named_children if child.type != "comment"))
    if kind == "new_expression" and text(field(node, "constructor")) == "Set":
        args = field(node, "arguments").named_children
        if len(args) != 1:
            raise UnsupportedSyntax("Set requires one array")
        value = expression(args[0], env, ctx)
        if not isinstance(value, Collection) or value.kind != "array":
            raise UnsupportedSyntax("Set requires an array")
        return Collection("set", value.items)
    if kind == "call_expression":
        fn = field(node, "function")
        if fn.type != "member_expression" or text(field(fn, "property")) not in {"includes", "has"}:
            raise UnsupportedSyntax(f"Unmodeled call: {text(fn)}")
        values = expression(field(fn, "object"), env, ctx)
        args = field(node, "arguments").named_children
        method = text(field(fn, "property"))
        if (not isinstance(values, Collection) or len(args) != 1
                or (values.kind, method) not in {("array", "includes"), ("set", "has")}):
            raise UnsupportedSyntax("Membership requires array.includes or set.has with one value")
        item = expression(args[0], env, ctx)
        return lift(lambda v: z3.Or(*(equal(v, x, ctx) for x in values.items))
                    if values.items else z3.BoolVal(False, ctx), item)
    if kind == "unary_expression":
        op = text(field(node, "operator"))
        value = expression(field(node, "argument"), env, ctx)
        if op == "!":
            return z3.Not(truth(value, ctx))
        if op == "-":
            def negate(v):
                if not z3.is_arith(v):
                    raise UnsupportedSyntax("Expected numeric operand")
                return -v
            return lift(negate, value)
        raise UnsupportedSyntax(f"Unmodeled unary operator: {op}")
    if kind == "ternary_expression":
        condition = truth(expression(field(node, "condition"), env, ctx), ctx)
        yes = expression(field(node, "consequence"), env, ctx)
        no = expression(field(node, "alternative"), env, ctx)
        if isinstance(yes, z3.ExprRef) and isinstance(no, z3.ExprRef) and yes.sort() == no.sort():
            return z3.If(condition, yes, no)
        return Choice(condition, yes, no)
    if kind == "binary_expression":
        op = text(field(node, "operator"))
        left = expression(field(node, "left"), env, ctx)
        right = expression(field(node, "right"), env, ctx)
        if op in {"&&", "||"}:
            condition = truth(left, ctx)
            if z3.is_bool(left) and z3.is_bool(right):
                return z3.And(left, right) if op == "&&" else z3.Or(left, right)
            return Choice(condition, right, left) if op == "&&" else Choice(condition, left, right)
        def binary(a, b):
            if op in {"===", "!=="}:
                eq = equal(a, b, ctx)
                return eq if op == "===" else z3.Not(eq)
            if not z3.is_arith(a) or not z3.is_arith(b):
                raise UnsupportedSyntax(f"Expected numeric operands for {op}")
            if op == "+": return a + b
            if op == "-": return a - b
            if op == "*": return a * b
            if op == "/":
                if not z3.is_rational_value(b) or b.as_fraction() == 0:
                    raise UnsupportedSyntax("Division requires a nonzero numeric constant")
                return a / b
            if op == ">": return a > b
            if op == ">=": return a >= b
            if op == "<": return a < b
            if op == "<=": return a <= b
            raise UnsupportedSyntax(f"Unmodeled binary operator: {op}")
        return lift(binary, left, right)
    if kind in {"as_expression", "satisfies_expression"}:
        return expression(node.named_children[0], env, ctx)
    raise UnsupportedSyntax(f"Unmodeled expression: {kind}")


@dataclass
class State:
    env: dict[str, Any]
    constants: set[str]
    path: Any
    returned: bool = False
    threw: bool = False
    broken: bool = False
    value: Any = None
    return_start: int | None = None

    def fork(self, condition: Any) -> State:
        return replace(self, env=self.env.copy(), constants=self.constants.copy(),
                       path=z3.simplify(z3.And(self.path, condition)))

    @property
    def stopped(self) -> bool:
        return self.returned or self.threw or self.broken


def _sequence(nodes: list[Node], states: list[State], ctx: z3.Context) -> list[State]:
    for node in nodes:
        if node.type == "comment":
            continue
        states = [out for state in states for out in
                  ([state] if state.stopped else statement(node, state, ctx))]
        states = [state for state in states if not z3.is_false(z3.simplify(state.path))]
        if len(states) > MAX_PATHS:
            raise UnsupportedSyntax("Symbolic path limit exceeded")
    return states


def binding_names(pattern: Node) -> set[str]:
    if pattern.type == "identifier":
        return {text(pattern)}
    if pattern.type == "object_pattern":
        names = set()
        for child in pattern.named_children:
            if child.type == "shorthand_property_identifier_pattern":
                names.add(text(child))
            elif child.type == "pair_pattern" and field(child, "value").type == "identifier":
                names.add(text(field(child, "value")))
            else:
                raise UnsupportedSyntax("Only simple object bindings are modeled")
        return names
    raise UnsupportedSyntax("Only simple local bindings are modeled")


def bind_local(pattern: Node, value: Any) -> dict[str, Any]:
    if pattern.type == "identifier":
        return {text(pattern): value}
    if pattern.type != "object_pattern" or not isinstance(value, dict):
        raise UnsupportedSyntax("Object bindings require a modeled object")
    result = {}
    for child in pattern.named_children:
        if child.type == "shorthand_property_identifier_pattern":
            key = local = text(child)
        elif child.type == "pair_pattern":
            key_node, local_node = field(child, "key"), field(child, "value")
            if key_node.type != "property_identifier" or local_node.type != "identifier":
                raise UnsupportedSyntax("Only simple object bindings are modeled")
            key, local = text(key_node), text(local_node)
        else:
            raise UnsupportedSyntax("Only simple object bindings are modeled")
        if key not in value:
            raise UnsupportedSyntax(f"Unknown object property: {key}")
        result[local] = value[key]
    return result


def statement(node: Node, state: State, ctx: z3.Context) -> list[State]:
    kind = node.type
    if kind == "statement_block":
        # Restore block-local declarations while retaining assignments to outer bindings.
        original = state.env.copy()
        constants = state.constants.copy()
        declared = {name for c in node.named_children if c.type == "lexical_declaration"
                    for d in c.named_children if d.type == "variable_declarator"
                    for name in binding_names(field(d, "name"))}
        results = _sequence(list(node.named_children), [state], ctx)
        for result in results:
            for name in declared:
                if name in original:
                    result.env[name] = original[name]
                else:
                    result.env.pop(name, None)
                if name not in constants:
                    result.constants.discard(name)
            result.constants.update(constants)
        return results
    if kind == "lexical_declaration":
        const = text(field(node, "kind")) == "const"
        for decl in node.named_children:
            if decl.type != "variable_declarator":
                continue
            name, value = field(decl, "name"), decl.child_by_field_name("value")
            if value is None:
                if const or name.type != "identifier":
                    raise UnsupportedSyntax("A constant or destructuring binding requires an initializer")
                values = {text(name): UNDEFINED}
            else:
                values = bind_local(name, expression(value, state.env, ctx))
            state.env.update(values)
            if const:
                state.constants.update(values)
        return [state]
    if kind == "expression_statement":
        expr = node.named_children[0]
        if expr.type not in {"assignment_expression", "augmented_assignment_expression"}:
            raise UnsupportedSyntax(f"Unmodeled expression statement: {expr.type}")
        left, right = field(expr, "left"), field(expr, "right")
        name = text(left)
        if left.type != "identifier" or name not in state.env or name in state.constants:
            raise UnsupportedSyntax("Assignment requires a mutable local binding")
        value = expression(right, state.env, ctx)
        if expr.type == "augmented_assignment_expression":
            op = text(field(expr, "operator"))
            if op not in {"+=", "-="} or not z3.is_arith(state.env[name]) or not z3.is_arith(value):
                raise UnsupportedSyntax("Only numeric += and -= are modeled")
            value = state.env[name] + value if op == "+=" else state.env[name] - value
        state.env[name] = value
        return [state]
    if kind == "if_statement":
        condition = truth(expression(field(node, "condition"), state.env, ctx), ctx)
        yes = state.fork(condition)
        no = state.fork(z3.Not(condition))
        consequence = field(node, "consequence")
        alternative = node.child_by_field_name("alternative")
        left = statement(consequence, yes, ctx)
        if alternative:
            if alternative.type == "else_clause":
                alternative = alternative.named_children[0]
            right = statement(alternative, no, ctx)
        else:
            right = [no]
        return left + right
    if kind == "return_statement":
        state.returned = True
        state.return_start = node.start_byte
        state.value = expression(node.named_children[0], state.env, ctx) if node.named_children else UNDEFINED
        return [state]
    if kind == "throw_statement":
        if len(node.named_children) != 1 or node.named_children[0].type != "new_expression":
            raise UnsupportedSyntax("Only throw new Error(...) is modeled")
        error = node.named_children[0]
        if text(field(error, "constructor")) != "Error":
            raise UnsupportedSyntax("Only throw new Error(...) is modeled")
        args = error.child_by_field_name("arguments")
        if args:
            for arg in args.named_children:
                expression(arg, state.env, ctx)
        state.threw = True
        return [state]
    if kind == "break_statement":
        if node.named_children:
            raise UnsupportedSyntax("Labeled break is not modeled")
        state.broken = True
        return [state]
    if kind == "switch_statement":
        value = expression(field(node, "value"), state.env, ctx)
        cases = list(field(node, "body").named_children)
        conditions = []
        default = None
        for i, case in enumerate(cases):
            if case.type == "switch_default":
                default = i
                conditions.append(None)
            elif case.type == "switch_case":
                conditions.append(equal(value, expression(field(case, "value"), state.env, ctx), ctx))
            else:
                raise UnsupportedSyntax(f"Unmodeled switch clause: {case.type}")
        matches = [condition for condition in conditions if condition is not None]
        none = z3.Not(z3.Or(*matches)) if matches else z3.BoolVal(True, ctx)
        previous = z3.BoolVal(False, ctx)
        results = []
        for i, condition in enumerate(conditions):
            if condition is None:
                start = none
            else:
                start = z3.And(z3.Not(previous), condition)
                previous = z3.Or(previous, condition)
            branch = state.fork(start)
            nodes = []
            for case in cases[i:]:
                value_node = case.child_by_field_name("value")
                nodes.extend(c for c in case.named_children if value_node is None or c.id != value_node.id)
            for out in _sequence(nodes, [branch], ctx):
                out.broken = False
                results.append(out)
        if default is None:
            results.append(state.fork(none))
        return results
    if kind in {"empty_statement", "comment"}:
        return [state]
    raise UnsupportedSyntax(f"Unmodeled statement: {kind}")


def execute(program: Program, symbols: dict[str, Any], ctx: z3.Context) -> list[State]:
    env = {local: ({key: symbols[name] for key, name in value.items()} if isinstance(value, dict)
                   else symbols[value]) for local, value in program.bindings.items()}
    initial = State(env, set(), z3.BoolVal(True, ctx))
    states = _sequence(list(program.body.named_children), [initial], ctx)
    for state in states:
        if state.broken:
            raise UnsupportedSyntax("Break outside a switch")
        if not state.returned and not state.threw:
            state.returned, state.value = True, UNDEFINED
    return states

