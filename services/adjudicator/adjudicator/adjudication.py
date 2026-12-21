"""Handles one submitted claim in the steps of plan §1: open, ask AI pre-adjudication, keep the facts, decide."""

import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID

from eventkit.events import Event, PermanentError
from eventkit.logs import log_fields

from adjudicator.messages import SUBMITTED, Claim, Facts, adjudicated
from adjudicator.rules import Decision, Limits, decide, text_for, too_old

log = logging.getLogger(__name__)

# Given the saved facts and the ID of the row, returns the outcome and the event to send.
type Conclude = Callable[[dict[str, Any] | None, UUID], tuple[Decision, Event]]


@dataclass(frozen=True)
class Saved:
    decided: bool
    facts: dict[str, Any] | None


class Store(Protocol):
    """database.py. Each method is one short transaction; none is open while the AI pre-adjudication service works."""

    async def open(self, claim_id: UUID, event_id: UUID) -> Saved:
        """Adds a row for the claim if there is none."""
        ...

    async def keep_facts(self, claim_id: UUID, facts: dict[str, Any]) -> None:
        """Only if no facts are saved yet: saved facts never change."""
        ...

    async def finish(self, claim: Claim, conclude: Conclude) -> Decision | None:
        """Locks the row, concludes from the facts in it, saves outcome and event together. None if decided before."""
        ...


class Asks(Protocol):
    async def ask(self, claim: Claim) -> dict[str, Any] | None: ...


class Adjudication:
    def __init__(
        self,
        store: Store,
        pre_adjudication: Asks,
        limits: Limits,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._store, self._pre_adjudication, self._limits, self._now, self._clock = (
            store,
            pre_adjudication,
            limits,
            now,
            clock,
        )

    async def handle(self, event: Event) -> None:
        """For eventkit's consumer. Repeated events and repeated attempts are harmless."""
        if event.event_type != SUBMITTED:
            raise PermanentError(f"Not {SUBMITTED}")
        claim = Claim.of(event.data)
        with log_fields(claim_id=str(claim.claim_id)):
            started = self._clock()
            saved = await self._store.open(claim.claim_id, event.event_id)
            if saved.decided:
                log.info("claim_already_decided")
                return
            if saved.facts is None and not too_old(claim, self._limits):
                facts = await self._pre_adjudication.ask(claim)
                if facts is not None:
                    await self._store.keep_facts(claim.claim_id, facts)
            decision = await self._store.finish(claim, lambda facts, row_id: self._conclude(claim, facts, row_id))
            if decision is None:  # another instance was quicker
                log.info("claim_already_decided")
                return
            log.info(
                "claim_decided",
                extra={
                    "outcome": str(decision.outcome),
                    "reason_code": str(decision.reason),
                    "duration_ms": round((self._clock() - started) * 1000),
                },
            )

    def _conclude(self, claim: Claim, facts: dict[str, Any] | None, row_id: UUID) -> tuple[Decision, Event]:
        """Only the saved facts count, so that the event always carries the facts behind its outcome."""
        checked = None if facts is None else Facts.model_validate_json(json.dumps(facts))
        decision = decide(claim, checked, self._limits)
        text = text_for(decision.reason, self._limits)
        return decision, adjudicated(claim, decision, text, facts, row_id, self._now())
