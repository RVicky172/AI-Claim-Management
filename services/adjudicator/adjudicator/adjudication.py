"""Decides a claim once two events are here: the submitted claim and the report of AI pre-adjudication, in any order."""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from typing import Any, Protocol
from uuid import UUID

from eventkit.events import Event, PermanentError
from eventkit.logs import log_fields

from adjudicator.messages import PRE_ADJUDICATED, SUBMITTED, Claim, Facts, Report, adjudicated
from adjudicator.rules import Decision, Limits, decide, text_for, too_old

REPORT_GROUP = "ai-results"  # the consumer group for the report; the one for claims is in service.py

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Known:
    """What is saved about a claim, this event included."""

    row_id: UUID
    claim: Claim | None
    reported: bool
    facts: dict[str, Any] | None  # as the AI reported them; None also if it found nothing


class State(Enum):
    WAITING = "waiting"  # the other event is not here yet
    DECIDED_BEFORE = "decided before"


# Given what is known, returns the outcome and the event to send. None: wait for the other event.
type Conclude = Callable[[Known], tuple[Decision, Event] | None]


class Store(Protocol):
    """database.py. One short transaction each: lock the row of the claim, keep what arrived, conclude, save outcome
    and event together. The lock makes the order of the two events unimportant. What is kept never changes."""

    async def keep_claim(self, claim: Claim, event_id: UUID, conclude: Conclude) -> Decision | State: ...

    async def keep_report(self, report: Report, event_id: UUID, conclude: Conclude) -> Decision | State: ...


class Adjudication:
    def __init__(self, store: Store, limits: Limits, now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._store, self._limits, self._now = store, limits, now

    async def submitted(self, event: Event) -> None:
        """For eventkit's consumer. Repeated events and repeated attempts are harmless."""
        if event.event_type != SUBMITTED:
            raise PermanentError(f"Not {SUBMITTED}")
        claim = Claim.of(event.data)
        with log_fields(claim_id=str(claim.claim_id)):
            _tell(await self._store.keep_claim(claim, event.event_id, self._conclude), "report")

    async def reported(self, event: Event) -> None:
        """For eventkit's consumer. Repeated events and repeated attempts are harmless."""
        if event.event_type != PRE_ADJUDICATED:
            raise PermanentError(f"Not {PRE_ADJUDICATED}")
        report = Report.of(event.data)
        with log_fields(claim_id=str(report.claim_id)):
            _tell(await self._store.keep_report(report, event.event_id, self._conclude), "claim")

    def _conclude(self, known: Known) -> tuple[Decision, Event] | None:
        """Only what is saved counts, so that the event always carries the facts behind its outcome."""
        claim = known.claim
        if claim is None or not (known.reported or too_old(claim, self._limits)):
            return None
        facts = known.facts
        checked = None if facts is None else Facts.model_validate_json(json.dumps(facts))
        decision = decide(claim, checked, self._limits)
        text = text_for(decision.reason, self._limits)
        return decision, adjudicated(claim, decision, text, facts, known.row_id, self._now())


def _tell(result: Decision | State, missing: str) -> None:
    if result is State.WAITING:
        log.info("claim_waiting", extra={"for": missing})
    elif result is State.DECIDED_BEFORE:
        log.info("claim_already_decided")
    else:
        log.info("claim_decided", extra={"outcome": str(result.outcome), "reason_code": str(result.reason)})
