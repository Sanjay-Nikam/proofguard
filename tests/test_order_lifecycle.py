from pathlib import Path
import os
import subprocess

import pytest

from services.verifier_api.app.order_lifecycle import OrderState, can_transition


@pytest.mark.parametrize(("current", "next_state"), [
    ("CREATED", "PAID"), ("PAID", "SHIPPED"), ("SHIPPED", "DELIVERED"),
    ("CREATED", "CANCELLED"), ("PAID", "CANCELLED"), ("PAID", "REFUNDED"),
])
def test_valid_transitions(current: str, next_state: str) -> None:
    assert can_transition(current, next_state)


@pytest.mark.parametrize("current", ["CANCELLED", "FAILED", "REFUNDED", "DELIVERED"])
def test_terminal_states_have_no_outgoing_transitions(current: str) -> None:
    assert all(not can_transition(current, target) for target in OrderState)


def test_unknown_and_skipped_states_are_rejected() -> None:
    assert not can_transition("CREATED", "DELIVERED")
    assert not can_transition("", "PAID")
    assert not can_transition("PAID", "UNKNOWN")


def test_order_example_runs_in_deno() -> None:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    fixture = Path(__file__).resolve().parent / "fixtures" / "order_example.ts"
    result = subprocess.run(["deno", "run", fixture.as_posix()], capture_output=True,
                            text=True, encoding="utf-8", timeout=2.5, env=env, check=True)
    assert result.stdout.strip() == "order example checks passed"
