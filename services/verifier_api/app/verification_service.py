"""Shared preparation and execution for the supported business examples."""

from __future__ import annotations

from dataclasses import dataclass, replace
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, Literal

from tree_sitter import Language, Node, Parser
import tree_sitter_typescript

from .finance_ir import UnsupportedSyntax, _check_tree_limits, insert_positive_amount_guard, parse_finance
from .models import Verdict, VerificationReport
from .mini_ssa import parse_program
from .general_verifier import verify_typescript
from .order_verifier import _terminal_guard, parse_order, verify_order
from .quota_verifier import _expiry_guard, parse_quota, verify_quota
from .spike_cli import verify_finance

Domain = Literal["finance", "subscription", "order_state"]
RequestedDomain = Literal["auto", "finance", "subscription", "order_state"]
ROOT = Path(__file__).resolve().parents[3]
MAX_CODE_BYTES = 15 * 1024

PRESET_METADATA: tuple[tuple[str, str, Domain, str, str], ...] = (
    ("finance-01", "Negative transfer", "finance",
     "A transfer accepts a nonpositive amount.", "finance_01_negative_transfer.ts"),
    ("subscription-01", "Expired plan", "subscription",
     "A quota request ignores the plan expiration day.", "subscription_01_expired_plan.ts"),
    ("order-01", "Cancelled to refunded", "order_state",
     "An order permits a transition from a terminal state.", "order_01_cancelled_to_refunded.ts"),
)


@dataclass(frozen=True)
class Preset:
    id: str
    title: str
    domain: Domain
    description: str
    filename: str
    code: str

    def public(self) -> dict[str, str]:
        return {"id": self.id, "title": self.title, "domain": self.domain,
                "description": self.description, "code": self.code}


def _load_presets() -> tuple[Preset, ...]:
    return tuple(Preset(identifier, title, domain, description, filename,
                        (ROOT / "benchmarks" / "dev" / filename).read_text(encoding="utf-8"))
                 for identifier, title, domain, description, filename in PRESET_METADATA)


def _example_shape(code: str) -> tuple | None:
    """Compare known example syntax independently of formatting and comments."""
    root = Parser(Language(tree_sitter_typescript.language_typescript())).parse(code.encode("utf-8")).root_node
    if root.has_error:
        return None
    try:
        _check_tree_limits(root)
    except UnsupportedSyntax:
        return None

    def shape(node: Node) -> tuple | None:
        if node.type in {"comment", ";"}:
            return None
        if not node.children:
            return node.type, node.text
        children = tuple(value for child in node.children if (value := shape(child)) is not None)
        return node.type, children

    return shape(root)


def _replace_example(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError("Bundled example changed; update its documented variants")
    return source.replace(old, new, 1)


def _load_variants(presets: tuple[Preset, ...]) -> dict[tuple, Preset]:
    finance, quota, order = presets
    finance_fixed = insert_positive_amount_guard(finance.code)
    quota_fixed = _expiry_guard(quota.code)
    order_fixed = _terminal_guard(order.code)
    # Every executable variant is derived from a bundled local example.
    variants = [
        finance, replace(finance, code=finance_fixed),
        replace(finance, code=_replace_example(
            finance.code, "  if (amount > senderBalance) {",
            "  if (amount < 0) return { ok: false, senderBalance, receiverBalance };\n  if (amount > senderBalance) {")),
        quota, replace(quota, code=quota_fixed),
        replace(quota, code=_replace_example(quota_fixed, "currentDay > planExpiresDay", "currentDay >= planExpiresDay")),
        order, replace(order, code=order_fixed),
        replace(order, code=_replace_example(order.code,
            'nextStatus === "REFUNDED") return true;', 'nextStatus === "PAID") return true;')),
    ]
    result = {_example_shape(item.code): item for item in variants}
    if None in result or len(result) != len(variants):
        raise ValueError("Example variants must have distinct valid syntax")
    return result


@dataclass(frozen=True)
class GeneralRequest:
    code: str
    domain: Domain


def run_verification(preset: Preset | GeneralRequest, progress: Callable[[str], None] | None = None) -> VerificationReport:
    if isinstance(preset, GeneralRequest):
        return verify_typescript(preset.code, preset.domain, progress=progress)
    verifier = {"finance": verify_finance, "subscription": verify_quota, "order_state": verify_order}[preset.domain]
    return verifier(preset.code, preset.filename, progress=progress)


class CodeTooLarge(ValueError):
    pass


class DomainMismatch(ValueError):
    pass


def prepare_verification(
    code: str, domain: RequestedDomain, variants: dict[tuple, Preset],
) -> Preset | GeneralRequest | VerificationReport:
    if len(code.encode("utf-8")) > MAX_CODE_BYTES:
        raise CodeTooLarge("Code exceeds 15 KiB")
    preset = variants.get(_example_shape(code))
    if preset is None:
        try:
            program = parse_program(code, domain)
        except UnsupportedSyntax as exc:
            return VerificationReport(verdict=Verdict.UNSUPPORTED_CONSTRUCT, reason=str(exc))
        return GeneralRequest(code, program.domain)
    if domain not in ("auto", preset.domain):
        raise DomainMismatch("Domain does not match the example")
    {"finance": parse_finance, "subscription": parse_quota, "order_state": parse_order}[preset.domain](preset.code)
    return preset


def deno_ready() -> bool:
    executable = shutil.which("deno")
    if executable is None:
        return False
    try:
        result = subprocess.run([executable, "--version"], capture_output=True, text=True,
                                encoding="utf-8", timeout=2.5, check=False,
                                env={**os.environ, "PYTHONUTF8": "1"})
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False
