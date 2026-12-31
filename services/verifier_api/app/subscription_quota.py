"""Reference rules for subscription plan quotas and expiration."""

from dataclasses import dataclass
from enum import StrEnum


class PlanTier(StrEnum):
    STARTER = "starter"
    TEAM = "team"
    ENTERPRISE_GLOBAL = "enterprise_global"


@dataclass(frozen=True)
class QuotaRequest:
    tier: str
    requested_seats: int
    max_seats: int
    current_day: int
    expires_day: int


def is_quota_eligible(request: QuotaRequest) -> bool:
    """Check plan tier, seat count and expiration for a quota request."""
    try:
        PlanTier(request.tier)
    except ValueError:
        return False
    values = (request.requested_seats, request.max_seats, request.current_day, request.expires_day)
    if any(type(value) is not int for value in values):
        return False
    return 0 < request.requested_seats <= request.max_seats and request.current_day <= request.expires_day
