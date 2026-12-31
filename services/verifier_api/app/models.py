"""Report data structures for the planned verification pipeline."""

from enum import StrEnum

from pydantic import BaseModel, Field, JsonValue, model_validator


class Verdict(StrEnum):
    COUNTEREXAMPLE_PROVEN = "COUNTEREXAMPLE_PROVEN"
    VERIFIED_BOUNDED = "VERIFIED_BOUNDED"
    INCONCLUSIVE_SOLVER_UNKNOWN = "INCONCLUSIVE_SOLVER_UNKNOWN"
    UNSUPPORTED_CONSTRUCT = "UNSUPPORTED_CONSTRUCT"


class Counterexample(BaseModel):
    inputs: dict[str, JsonValue]
    observed: JsonValue = None
    sandbox_confirmed: bool = False


class VerifiedPatch(BaseModel):
    source: str
    unified_diff: str
    liveness_witnesses_passed: int = Field(ge=0)


class Metrics(BaseModel):
    solver_status: str | None = None
    elapsed_ms: float = Field(default=0, ge=0)
    liveness_witnesses: int = Field(default=0, ge=0)


class VerificationReport(BaseModel):
    verdict: Verdict
    reason: str | None = None
    counterexample: Counterexample | None = None
    patch: VerifiedPatch | None = None
    metrics: Metrics = Field(default_factory=Metrics)
    generated_vitest: str | None = None
    model_assumptions: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_confirmation_for_proven_verdict(self) -> "VerificationReport":
        if self.verdict == Verdict.COUNTEREXAMPLE_PROVEN and (
            self.counterexample is None or not self.counterexample.sandbox_confirmed
        ):
            raise ValueError("A proven counterexample requires concrete confirmation")
        return self
