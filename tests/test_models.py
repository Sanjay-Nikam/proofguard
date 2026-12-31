import pytest
from pydantic import ValidationError

from services.verifier_api.app.models import (
    Counterexample,
    Metrics,
    Verdict,
    VerificationReport,
)


def test_report_round_trip() -> None:
    report = VerificationReport(verdict=Verdict.VERIFIED_BOUNDED)
    assert VerificationReport.model_validate_json(report.model_dump_json()) == report


def test_proven_requires_confirmation() -> None:
    with pytest.raises(ValidationError):
        VerificationReport(verdict=Verdict.COUNTEREXAMPLE_PROVEN)
    with pytest.raises(ValidationError):
        VerificationReport(
            verdict=Verdict.COUNTEREXAMPLE_PROVEN,
            counterexample=Counterexample(inputs={"value": 1}),
        )


def test_confirmed_report_is_serializable() -> None:
    report = VerificationReport(
        verdict=Verdict.COUNTEREXAMPLE_PROVEN,
        counterexample=Counterexample(inputs={"value": 1}, sandbox_confirmed=True),
    )
    assert report.model_dump(mode="json")["verdict"] == "COUNTEREXAMPLE_PROVEN"


def test_unknown_is_distinct_from_verified() -> None:
    assert Verdict.INCONCLUSIVE_SOLVER_UNKNOWN != Verdict.VERIFIED_BOUNDED


def test_metrics_reject_negative_values() -> None:
    with pytest.raises(ValidationError):
        Metrics(elapsed_ms=-1)
