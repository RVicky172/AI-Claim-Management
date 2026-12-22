"""What arrives and what is sent: the submitted claim, the agent's answer, the event with the AI's report."""

import json
import math
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from eventkit.events import Event, PermanentError
from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, ValidationError

SUBMITTED, PRE_ADJUDICATED = "claim.submitted.v1", "claim.pre-adjudicated.v1"
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")

type Failure = Literal[
    "DOCUMENT_NOT_FOUND", "DOCUMENT_UNREADABLE", "TOO_MANY_PAGES", "AGENT_UNAVAILABLE", "ANSWER_UNUSABLE"
]


class InvalidAnswer(Exception):
    """The agent's answer cannot be used."""


def _only_a_day(value: Any) -> Any:
    """Pydantic would also take a time at midnight. Converted here, because strict mode refuses a text afterwards."""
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
    """The data of claim.submitted.v1, without the claimant: nobody here needs to know who it was."""

    claim_id: UUID
    claim_type: Literal["MEDICAL", "DENTAL", "OPTICAL"]
    provider_name: str = Field(min_length=2, max_length=120)
    service_date: Day
    amount_cents: int = Field(ge=1, le=10_000_000)
    currency: Literal["USD"]
    submitted_at: AwareDatetime
    documents: list[Document] = Field(min_length=1, max_length=3)

    @classmethod
    def of(cls, data: dict[str, Any]) -> Self:
        if not all(_can_be_stored(value) for value in _values(data)):
            raise PermanentError("data: a text PostgreSQL cannot store")
        try:
            return cls.model_validate_json(json.dumps(data))
        except ValidationError as error:
            raise PermanentError(_problems(error)) from None


class _LineItem(_Form):
    description: str
    amount_cents: int


class _Compared(_Form):
    field: str
    claimed: str
    found: str | None
    agrees: bool


class _Step(_Form):
    step: str
    attempt: int
    result: str
    duration_ms: int
    input_tokens: int | None
    output_tokens: int | None


class _Answer(_Form):
    """Assessment in ai-pre-adjudication.v1.yaml."""

    has_valid_invoice: bool
    provider_name: str | None
    service_date: Day | None
    line_items: list[_LineItem]
    invoice_total_cents: Annotated[int, Field(ge=0)] | None
    currency: str | None
    suspicious_content: bool
    confidence: float = Field(ge=0, le=1)
    notes: str = Field(max_length=1000)
    model: str
    prompt_version: str
    comparison: list[_Compared] = []
    trace: list[_Step] = []


@dataclass(frozen=True)
class Result:
    """What a run ends with: an assessment, or the reason why there is none."""

    failure: Failure | None = None
    assessment: dict[str, Any] | None = None
    comparison: list[dict[str, Any]] = field(default_factory=list)
    trace: list[dict[str, Any]] = field(default_factory=list)

    @property
    def status(self) -> Literal["COMPLETED", "UNAVAILABLE"]:
        return "COMPLETED" if self.failure is None else "UNAVAILABLE"


def parse_answer(body: bytes) -> Result:
    """The assessment stays exactly as received; the comparison and the trace are taken out of it."""
    try:
        received = json.loads(body)
        if not all(_can_be_stored(value) for value in _values(received)):
            raise InvalidAnswer("a character or number that cannot be stored")
        checked = _Answer.model_validate_json(body)
    except ValidationError as error:
        raise InvalidAnswer(_problems(error)) from None
    except (ValueError, RecursionError):
        raise InvalidAnswer("not valid JSON") from None
    assessment = {key: value for key, value in received.items() if key not in ("comparison", "trace")}
    return Result(
        assessment=assessment,
        comparison=[row.model_dump() for row in checked.comparison],
        trace=[step.model_dump() for step in checked.trace],
    )


def pre_adjudicated(claim_id: UUID, run_id: UUID, result: Result, now: datetime) -> Event:
    return Event.new(
        PRE_ADJUDICATED,
        {
            "claim_id": str(claim_id),
            "run_id": str(run_id),
            "status": result.status,
            "failure_code": result.failure,
            "assessment": result.assessment,
            "completed_at": now.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        },
    )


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
