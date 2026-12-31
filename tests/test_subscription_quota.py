from dataclasses import replace

import pytest

from services.verifier_api.app.subscription_quota import QuotaRequest, is_quota_eligible

REQUEST = QuotaRequest(tier="team", requested_seats=3, max_seats=5, current_day=20, expires_day=20)


def test_quota_and_expiration_boundaries() -> None:
    assert is_quota_eligible(REQUEST)
    assert is_quota_eligible(replace(REQUEST, requested_seats=5))
    assert not is_quota_eligible(replace(REQUEST, requested_seats=6))
    assert not is_quota_eligible(replace(REQUEST, requested_seats=0))
    assert not is_quota_eligible(replace(REQUEST, current_day=21))


@pytest.mark.parametrize("tier", ["", "unknown"])
def test_unknown_tiers_are_ineligible(tier: str) -> None:
    assert not is_quota_eligible(replace(REQUEST, tier=tier))
