"""The envelope every event has, and how a handler reports problems."""

import json
from datetime import UTC, datetime
from typing import Any, Self
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError


class InvalidEvent(Exception):
    """The message is not a valid event."""


class PermanentError(Exception):
    """This event can never succeed. It is stored as dead at once."""


class DependencyUnavailable(Exception):
    """Something every event needs is down. The consumer waits and repeats this event.

    Use it only for that: all events behind this one wait too. A lost database is noticed without it.
    """


class Event(BaseModel):
    """What is inside `data` is the business of the services."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    event_id: UUID
    event_type: str = Field(min_length=1)
    occurred_at: AwareDatetime
    data: dict[str, Any]

    @classmethod
    def new(cls, event_type: str, data: dict[str, Any]) -> Self:
        """`data` may contain only what JSON can express."""
        return cls(event_id=uuid4(), event_type=event_type, occurred_at=datetime.now(UTC), data=data)

    @classmethod
    def parse(cls, value: bytes) -> Self:
        try:
            content = json.loads(value)
        except (ValueError, RecursionError):
            raise InvalidEvent("Not valid JSON") from None
        try:
            return cls.model_validate(content)
        except ValidationError as error:
            # Field names and reasons only. The values could be private.
            problems = (f"{'.'.join(map(str, e['loc'])) or 'event'}: {e['msg']}" for e in error.errors())
            raise InvalidEvent("; ".join(problems)) from None

    def payload(self) -> dict[str, Any]:
        return self.model_dump(mode="json")
