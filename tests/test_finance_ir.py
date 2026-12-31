from pathlib import Path

import pytest

from services.verifier_api.app.finance_ir import UnsupportedSyntax, parse_finance

SOURCE = (Path(__file__).resolve().parents[1] / "benchmarks" / "dev" /
          "finance_01_negative_transfer.ts").read_text(encoding="utf-8")


def test_source_size_limit() -> None:
    with pytest.raises(UnsupportedSyntax, match="source exceeds"):
        parse_finance(SOURCE + " " * (15 * 1024))


def test_tree_depth_limit() -> None:
    nested = "(" * 30 + "amount > senderBalance" + ")" * 30
    with pytest.raises(UnsupportedSyntax, match="depth or node"):
        parse_finance(SOURCE.replace("amount > senderBalance", nested))


def test_tree_node_limit() -> None:
    values = ",".join("0" for _ in range(850))
    wide = SOURCE.replace("senderBalance - amount", "[" + values + "]")
    with pytest.raises(UnsupportedSyntax, match="depth or node"):
        parse_finance(wide)
