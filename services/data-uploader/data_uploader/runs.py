"""One run: the AI's work on one submitted claim. Open, copy the documents, ask the agent, save result and event."""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from eventkit.events import Event, PermanentError
from eventkit.logs import log_fields

from data_uploader.copies import Copies, DocumentMissing
from data_uploader.messages import SUBMITTED, Claim, Document, Result, pre_adjudicated
from data_uploader.pre_adjudication import Agent

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Opened:
    run_id: UUID
    finished: bool


class Store(Protocol):
    """database.py. Each method is one short transaction; none is open while documents are copied or the AI works."""

    async def open(self, claim: Claim, event_id: UUID) -> Opened:
        """Adds a run for the claim if there is none."""
        ...

    async def finish(self, run_id: UUID, copies: list[Document], result: Result, now: datetime, event: Event) -> bool:
        """Saves the result and the event together. False if the run was finished before: then nothing is saved."""
        ...


class Runs:
    def __init__(
        self,
        store: Store,
        copies: Copies,
        agent: Agent,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._store, self._copies, self._agent, self._now, self._clock = store, copies, agent, now, clock

    async def handle(self, event: Event) -> None:
        """For eventkit's consumer. Repeated events and repeated attempts are harmless."""
        if event.event_type != SUBMITTED:
            raise PermanentError(f"Not {SUBMITTED}")
        claim = Claim.of(event.data)
        with log_fields(claim_id=str(claim.claim_id)):
            started = self._clock()
            run = await self._store.open(claim, event.event_id)
            if run.finished:
                log.info("run_already_finished")
                return
            copies: list[Document] = []
            try:
                copies = await self._copies.copy(claim.claim_id, claim.documents)
                log.info("documents_copied", extra={"count": len(copies)})
                result = await self._agent.ask(claim, copies)
            except DocumentMissing:
                result = Result("DOCUMENT_NOT_FOUND")
            now = self._now()
            report = pre_adjudicated(claim.claim_id, run.run_id, result, now)
            if not await self._store.finish(run.run_id, copies, result, now, report):
                log.info("run_already_finished")  # another instance was quicker
                return
            log.info(
                "run_finished",
                extra={
                    "run_id": str(run.run_id),
                    "status": result.status,
                    "failure_code": result.failure,
                    "duration_ms": round((self._clock() - started) * 1000),
                },
            )
