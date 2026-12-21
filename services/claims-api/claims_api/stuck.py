"""Claims waiting too long for their outcome. Only reported: a person looks at the cause (LLD 4.8)."""

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from claims_api.rules import STUCK_LIST_MAX

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Stuck:
    claim_id: UUID
    submitted_at: datetime


# Given a time and a limit: the oldest claims SUBMITTED before it, and how many there are in all.
type Find = Callable[[datetime, int], Awaitable[tuple[list[Stuck], int]]]


class StuckCheck:
    def __init__(
        self,
        find: Find,
        after: timedelta,
        every: timedelta,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._find, self._after, self._every, self._now, self._sleep = find, after, every, now, sleep

    async def run(self, stop: asyncio.Event) -> None:
        """Checks at start, then after every interval, until `stop`."""
        while not stop.is_set():
            await self.check_once()
            await self._wait(stop)

    async def check_once(self) -> None:
        now = self._now()
        try:
            stuck, total = await self._find(now - self._after, STUCK_LIST_MAX)
        except Exception as error:
            # The worker also sends events and saves outcomes: a failed check must not stop it.
            log.warning("stuck_check_failed", extra={"error_type": type(error).__name__})
            return
        for claim in stuck:
            minutes = int((now - claim.submitted_at).total_seconds() // 60)
            log.warning("claim_stuck", extra={"claim_id": str(claim.claim_id), "minutes_waiting": minutes})
        if total > len(stuck):
            log.warning("claims_stuck_not_listed", extra={"count": total - len(stuck)})

    async def _wait(self, stop: asyncio.Event) -> None:
        """The interval, or less if the worker is stopped meanwhile."""
        sleeping = asyncio.ensure_future(self._sleep(self._every.total_seconds()))
        stopping = asyncio.ensure_future(stop.wait())
        try:
            await asyncio.wait({sleeping, stopping}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in (sleeping, stopping):
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
