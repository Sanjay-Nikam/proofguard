"""Reference rules for the order lifecycle."""

from enum import StrEnum


class OrderState(StrEnum):
    CREATED = "CREATED"
    PAID = "PAID"
    SHIPPED = "SHIPPED"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"
    REFUNDED = "REFUNDED"


TRANSITIONS: frozenset[tuple[OrderState, OrderState]] = frozenset({
    (OrderState.CREATED, OrderState.PAID),
    (OrderState.PAID, OrderState.SHIPPED),
    (OrderState.SHIPPED, OrderState.DELIVERED),
    (OrderState.CREATED, OrderState.CANCELLED),
    (OrderState.PAID, OrderState.CANCELLED),
    (OrderState.PAID, OrderState.REFUNDED),
})


def can_transition(current: str, next_state: str) -> bool:
    """Return whether the order may move along a defined transition."""
    try:
        return (OrderState(current), OrderState(next_state)) in TRANSITIONS
    except ValueError:
        return False
