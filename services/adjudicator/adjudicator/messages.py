"""What arrives and what is sent: the submitted claim, the report of AI pre-adjudication, the outcome event."""

import json
import math
import re
from collections.abc import Iterator
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Annotated, Any, Literal, Self
from uuid import UUID

from eventkit.events import Event, PermanentError
from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, ValidationError

if TYPE_CHECKING:
    from adjudicator.rules import Decision

SUBMITTED, PRE_ADJUDICATED = "claim.submitted.v1", "claim.pre-adjudicated.v1"
ADJUDICATED, REVIEWED = "claim.adjudicated.v1", "claim.reviewed.v1"
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


class InvalidFacts(Exception):
    """The facts in a report cannot be used."""


def _only_a_day(value: Any) -> Any:
    """Pydantic would also take a time at midnight or a number of seconds.

    The conversion happens here, because in strict mode the check after this one refuses a text.
    """
    if isinstance(value, str):
        if not _DAY.fullmatch(value):
            raise ValueError("not a day")
        return date.fromisoformat(value)
    return value


Day = Annotated[date, BeforeValidator(_only_a_day)]


class _Form(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore", strict=True)


class Document(_Form):
    document_id: UUID
    uri: Annotated[str, StringConstraints(pattern=r"^gs://[^/]+/claims/[0-9a-f-]{36}/[0-9a-f-]{36}$")]
    generation: Annotated[str, StringConstraints(pattern=r"^[0-9]+$")]
    content_type: Literal["application/pdf", "image/jpeg", "image/png"]
    size_bytes: int = Field(ge=1, le=5_242_880)


class Claim(_Form):
    """The data of claim.submitted.v1."""

    claim_id: UUID
    claimant_id: str = Field(max_length=128)
    claim_type: Literal["MEDICAL", "DENTAL", "OPTICAL"]
    provider_name: str = Field(min_length=2, max_length=120)
    service_date: Day
    amount_cents: int = Field(ge=1, le=10_000_000)
    currency: Literal["USD"]
    submitted_at: AwareDatetime
    documents: list[Document] = Field(min_length=1, max_length=3)

    @classmethod
    def of(cls, data: dict[str, Any]) -> Self:
        try:
            return cls.model_validate_json(json.dumps(data))
        except ValidationError as error:
            raise PermanentError(_problems(error)) from None


class LineItem(_Form):
    description: str
    amount_cents: int


class Facts(_Form):
    """The assessment in claim.pre-adjudicated.v1."""

    has_valid_invoice: bool
    provider_name: str | None
    service_date: Day | None
    line_items: list[LineItem]
    invoice_total_cents: Annotated[int, Field(ge=0)] | None
    currency: str | None
    suspicious_content: bool
    confidence: float = Field(ge=0, le=1)
    notes: str = Field(max_length=1000)
    model: str
    prompt_version: str


def parse_facts(body: bytes) -> dict[str, Any]:
    """The facts exactly as received, after checking that it has the right form and can be stored."""
    try:
        received = json.loads(body)
        if not all(_can_be_stored(value) for value in _values(received)):
            raise InvalidFacts("a character or number that cannot be stored")
        Facts.model_validate_json(body)
    except ValidationError as error:
        raise InvalidFacts(_problems(error)) from None
    except (ValueError, RecursionError):
        raise InvalidFacts("not valid JSON") from None
    assert isinstance(received, dict)  # checked by Facts
    return received


class Report(_Form):
    """The data of claim.pre-adjudicated.v1: what the AI found, or why it found nothing."""

    claim_id: UUID
    run_id: UUID
    status: Literal["COMPLETED", "UNAVAILABLE"]
    failure_code: str | None = Field(max_length=50)
    assessment: dict[str, Any] | None  # as received; checked by parse_facts
    completed_at: AwareDatetime

    @classmethod
    def of(cls, data: dict[str, Any]) -> Self:
        try:
            report = cls.model_validate_json(json.dumps(data))
            if report.assessment is not None:
                parse_facts(json.dumps(report.assessment).encode())
        except ValidationError as error:
            raise PermanentError(_problems(error)) from None
        except InvalidFacts as error:
            raise PermanentError(f"assessment: {error}") from None
        found = report.status == "COMPLETED"
        if found is (report.assessment is None) or found is (report.failure_code is not None):
            raise PermanentError("data: status, failure_code and assessment do not fit together")
        return report


def adjudicated(
    claim: Claim, decision: "Decision", text: str, facts: dict[str, Any] | None, adjudication_id: UUID, now: datetime
) -> Event:
    return Event.new(
        ADJUDICATED,
        {
            "claim_id": str(claim.claim_id),
            "adjudication_id": str(adjudication_id),
            "outcome": str(decision.outcome),
            "approved_amount_cents": decision.approved_cents,
            "currency": claim.currency,
            "reason_codes": [str(decision.reason)],
            "summary": text,
            "decided_at": now.astimezone(UTC).isoformat().replace("+00:00", "Z"),
            "assessment": facts,
        },
    )


class Correction(_Form):
    field: Literal[
        "has_valid_invoice", "provider_name", "service_date", "invoice_total_cents", "currency", "suspicious_content"
    ]
    correct_value: str | int | bool | None


class AiFeedback(_Form):
    verdict: Literal["CORRECT", "PARTLY_CORRECT", "INCORRECT"]
    corrections: list[Correction] = Field(max_length=10)
    comment: str | None = Field(default=None, max_length=500)


class Reviewed(_Form):
    """The data of claim.reviewed.v1: a person's outcome and what they said about the AI."""

    claim_id: UUID
    review_id: UUID
    adjudicator_id: str = Field(max_length=128)
    previous_outcome: Literal["APPROVED", "REJECTED", "NEEDS_REVIEW"]
    outcome: Literal["APPROVED", "REJECTED"]
    approved_amount_cents: int = Field(ge=0)
    ai_feedback: AiFeedback | None  # required, but may be null: there was no AI result to judge
    reviewed_at: AwareDatetime

    @classmethod
    def of(cls, data: dict[str, Any]) -> Self:
        if not all(_can_be_stored(value) for value in _values(data)):
            raise PermanentError("data: a text PostgreSQL cannot store")
        try:
            return cls.model_validate_json(json.dumps(data))
        except ValidationError as error:
            raise PermanentError(_problems(error)) from None

    def feedback(self) -> dict[str, Any] | None:
        """As the person gave it; unknown fields left out."""
        if self.ai_feedback is None:
            return None
        feedback = self.ai_feedback.model_dump(mode="json")
        if feedback["comment"] is None:  # left out; a correction to null keeps its null
            del feedback["comment"]
        return feedback


def _problems(error: ValidationError) -> str:
    """Fields and reasons only. The values could be private, and this text is logged and stored."""
    return "; ".join(f"{'.'.join(map(str, e['loc'])) or 'data'}: {e['type']}" for e in error.errors())


def _values(value: Any) -> Iterator[Any]:
    """Every text and number inside, also the names of fields."""
    if isinstance(value, dict):
        for key, inner in value.items():
            yield key
            yield from _values(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _values(inner)
    else:
        yield value


def _can_be_stored(value: Any) -> bool:
    """PostgreSQL refuses NUL and half characters in texts, and JSON has no NaN or infinity."""
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, str):
        return "\x00" not in value and not any("\ud800" <= character <= "\udfff" for character in value)
    return True
