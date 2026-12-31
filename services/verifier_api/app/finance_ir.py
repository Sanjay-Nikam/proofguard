"""Translate a small arithmetic subset of TypeScript into a finance IR."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import re

from tree_sitter import Language, Node, Parser
import tree_sitter_typescript


class UnsupportedSyntax(ValueError):
    """The source falls outside the arithmetic subset modeled here."""


@dataclass(frozen=True)
class Expression:
    op: str
    args: tuple[Expression, ...] = ()
    value: str | None = None


@dataclass(frozen=True)
class Return:
    values: dict[str, Expression]


@dataclass(frozen=True)
class Branch:
    condition: Expression
    then_body: tuple[Statement, ...]
    else_body: tuple[Statement, ...]


Statement = Return | Branch


@dataclass(frozen=True)
class FinanceFunction:
    name: str
    parameters: tuple[str, ...]
    body: tuple[Statement, ...]


def _text(node: Node) -> str:
    return node.text.decode("utf-8")


def _expression(node: Node) -> Expression:
    if node.type == "parenthesized_expression" and len(node.named_children) == 1:
        return _expression(node.named_children[0])
    if node.type in {"identifier", "shorthand_property_identifier"}:
        return Expression("name", value=_text(node))
    if node.type in {"true", "false"}:
        return Expression("boolean", value=node.type)
    if node.type == "number":
        value = _text(node)
        if not re.fullmatch(r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", value):
            raise UnsupportedSyntax("Only decimal numeric literals are modeled")
        if len(value) > 64 or ("e" in value.lower() and abs(int(value.lower().split("e")[1])) > 12):
            raise UnsupportedSyntax("Numeric literal exceeds the modeled range")
        return Expression("number", value=format(Decimal(value), "f"))
    if node.type == "binary_expression":
        left = node.child_by_field_name("left")
        right = node.child_by_field_name("right")
        operator = node.child_by_field_name("operator")
        if left and right and operator and _text(operator) in {
            "+", "-", "*", ">", ">=", "<", "<=", "===", "!==",
        }:
            return Expression(_text(operator), (_expression(left), _expression(right)))
    if node.type == "unary_expression":
        operator = node.child_by_field_name("operator")
        argument = node.child_by_field_name("argument")
        if operator and argument and _text(operator) in {"-", "!"}:
            return Expression("unary" + _text(operator), (_expression(argument),))
    raise UnsupportedSyntax(f"Unmodeled expression: {node.type}")


def _statements(node: Node | None) -> tuple[Statement, ...]:
    if node is None:
        return ()
    if node.type in {"statement_block", "else_clause"}:
        return tuple(statement for child in node.named_children for statement in _statements(child))
    if node.type == "return_statement":
        children = node.named_children
        if len(children) != 1 or children[0].type != "object":
            raise UnsupportedSyntax("Expected an object return")
        values: dict[str, Expression] = {}
        for child in children[0].named_children:
            if child.type == "shorthand_property_identifier":
                key = _text(child)
                value = _expression(child)
            elif child.type == "pair":
                key_node = child.child_by_field_name("key")
                value_node = child.child_by_field_name("value")
                if not key_node or key_node.type != "property_identifier" or not value_node:
                    raise UnsupportedSyntax("Expected a named return property")
                key, value = _text(key_node), _expression(value_node)
            else:
                raise UnsupportedSyntax("Unmodeled return property")
            if key in values:
                raise UnsupportedSyntax("Duplicate return property")
            values[key] = value
        if set(values) != {"ok", "senderBalance", "receiverBalance"}:
            raise UnsupportedSyntax("Unexpected finance return fields")
        return (Return(values),)
    if node.type == "if_statement":
        condition = node.child_by_field_name("condition")
        consequence = node.child_by_field_name("consequence")
        alternative = node.child_by_field_name("alternative")
        if not condition or not consequence:
            raise UnsupportedSyntax("Incomplete if statement")
        return (Branch(_expression(condition), _statements(consequence), _statements(alternative)),)
    raise UnsupportedSyntax(f"Unmodeled statement: {node.type}")


def _check_tree_limits(root: Node) -> None:
    pending = [(root, 1)]
    count = 0
    while pending:
        node, depth = pending.pop()
        count += 1
        if depth > 25 or count > 1500:
            raise UnsupportedSyntax("Arithmetic syntax tree exceeds the depth or node limit")
        pending.extend((child, depth + 1) for child in node.children)


def parse_finance(source: str) -> FinanceFunction:
    encoded = source.encode("utf-8")
    if len(encoded) > 15 * 1024:
        raise UnsupportedSyntax("Arithmetic source exceeds the 15 KiB limit")
    parser = Parser(Language(tree_sitter_typescript.language_typescript()))
    root = parser.parse(encoded).root_node
    _check_tree_limits(root)
    if root.has_error or len(root.named_children) != 1:
        raise UnsupportedSyntax("Expected one valid exported function")
    export = root.named_children[0]
    declaration = export.child_by_field_name("declaration")
    if export.type != "export_statement" or not declaration or declaration.type != "function_declaration":
        raise UnsupportedSyntax("Expected an exported function declaration")
    if any(child.type == "async" for child in declaration.children):
        raise UnsupportedSyntax("Async functions are not modeled")
    name = declaration.child_by_field_name("name")
    parameters = declaration.child_by_field_name("parameters")
    body = declaration.child_by_field_name("body")
    if not name or _text(name) != "transferFunds" or not parameters or not body:
        raise UnsupportedSyntax("Expected transferFunds")
    names: list[str] = []
    for parameter in parameters.named_children:
        pattern = parameter.child_by_field_name("pattern")
        annotation = parameter.child_by_field_name("type")
        if parameter.type != "required_parameter" or not pattern or pattern.type != "identifier":
            raise UnsupportedSyntax("Expected positional parameters")
        if not annotation or _text(annotation).replace(" ", "") != ":number":
            raise UnsupportedSyntax("Expected number parameters")
        names.append(_text(pattern))
    if len(names) != 3 or set(names) != {"senderBalance", "receiverBalance", "amount"}:
        raise UnsupportedSyntax("Expected the three finance parameters")
    return FinanceFunction(_text(name), tuple(names), _statements(body))


def insert_positive_amount_guard(source: str) -> str:
    """Insert the finance guard at the beginning of the parsed function body."""
    parse_finance(source)
    encoded = source.encode("utf-8")
    parser = Parser(Language(tree_sitter_typescript.language_typescript()))
    root = parser.parse(encoded).root_node
    declaration = root.named_children[0].child_by_field_name("declaration")
    if declaration is None:
        raise UnsupportedSyntax("Missing function declaration")
    body = declaration.child_by_field_name("body")
    if body is None:
        raise UnsupportedSyntax("Missing function body")
    position = body.start_byte + 1
    guard = b"\n  if (amount <= 0) return { ok: false, senderBalance, receiverBalance };"
    return (encoded[:position] + guard + encoded[position:]).decode("utf-8")
