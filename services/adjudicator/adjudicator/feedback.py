"""A person's feedback on the AI, from claim.reviewed.v1 (023). Stored beside the AI result, which never changes."""

import logging
from enum import Enum
from typing import Protocol

from eventkit.events import Event, PermanentError
from eventkit.logs import log_fields

from adjudicator.messages import REVIEWED, Reviewed

GROUP = "ai-feedback"  # a second consumer group in this service

log = logging.getLogger(__name__)


class Kept(Enum):
    SAVED = "saved"
    REPEATED = "repeated"


class Store(Protocol):
    async def keep(self, event: Event, reviewed: Reviewed) -> Kept:
        """One transaction. Raises PermanentError if this service never decided the claim."""
        ...


class Feedback:
    def __init__(self, store: Store) -> None:
        self._store = store

    async def handle(self, event: Event) -> None:
        """For eventkit's consumer. The same event twice keeps one row."""
        if event.event_type != REVIEWED:
            raise PermanentError(f"Not {REVIEWED}")
        reviewed = Reviewed.of(event.data)
        with log_fields(claim_id=str(reviewed.claim_id), review_id=str(reviewed.review_id)):
            if await self._store.keep(event, reviewed) is Kept.REPEATED:
                log.info("event_already_processed")
                return
            verdict = reviewed.ai_feedback.verdict if reviewed.ai_feedback else None
            log.info("feedback_saved", extra={"verdict": verdict})
