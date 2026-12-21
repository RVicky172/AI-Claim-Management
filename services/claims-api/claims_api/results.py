"""Outcomes arriving from the adjudicator: claim.adjudicated.v1."""

import json
import math
import re
from collections.abc import Iterator
from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from eventkit.events import Event, PermanentError
from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from claims_api.rules import Outcome, ReasonCode

ADJUDICATED = "claim.adjudicated.v1"
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def _a_day(value: str) -> str:
    if not _DAY.fullmatch(value):
        raise ValueError("not a day")
    date.fromisoformat(value)
    return value


class _Form(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore", strict=True)


class _LineItem(_Form):
    description: str
    amount_cents: int


class _Assessment(_Form):
    """Only checked: what is stored is the report exactly as received."""

    has_valid_invoice: bool
    provider_name: str | None = None
    service_date: Annotated[str, AfterValidator(_a_day)] | None = None
    line_items: list[_LineItem] = []
    invoice_total_cents: Annotated[int, Field(ge=0)] | None = None
    currency: str | None = None
    suspicious_content: bool = False
    confidence: float = Field(ge=0, le=1)
    notes: str = Field(default="", max_length=1000)
    model: str
    prompt_version: str


class Adjudicated(_Form):
    """The data of claim.adjudicated.v1. Unknown fields are ignored."""

    claim_id: UUID
    adjudication_id: UUID
    outcome: Outcome
    approved_amount_cents: int = Field(ge=0)
    currency: Literal["USD"]
    reason_codes: list[ReasonCode] = Field(min_length=1)
    summary: str = Field(max_length=500)
    decided_at: AwareDatetime
    assessment: _Assessment | None = None


def read(event: Event) -> tuple[Adjudicated, dict[str, Any] | None]:
    """The outcome, and the AI report exactly as received. An event of the wrong form can never succeed: it is dead."""
    if event.event_type != ADJUDICATED:
        raise PermanentError(f"Not {ADJUDICATED}")
    raw = event.data.get("assessment")
    if not all(_can_be_stored(value) for value in _values(raw)):
        raise PermanentError("assessment: a character or number that cannot be stored")
    try:
        return Adjudicated.model_validate_json(json.dumps(event.data)), raw
    except ValidationError as error:
        raise PermanentError(_problems(error)) from None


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
