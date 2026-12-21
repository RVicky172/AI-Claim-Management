"""The running service: the consumer decides claims, the relay sends the events it saved."""

import asyncio
import logging
from pathlib import Path

from eventkit.consumer import EventConsumer
from eventkit.handling import Handler
from eventkit.outbox import OutboxRelay
from eventkit.settings import Settings
from sqlalchemy.ext.asyncio import AsyncEngine

from adjudicator.messages import SUBMITTED

GROUP = "adjudicator"
DEAD_LETTER = "claims.dead-letter.v1"

log = logging.getLogger(__name__)


async def run(stop: asyncio.Event, engine: AsyncEngine, kafka: Settings, handler: Handler, ready_file: Path) -> None:
    """`ready_file` exists only while the service runs; the container health check looks for it.

    If one part fails, both stop and the program ends, so that it is started again.
    """
    try:
        await asyncio.to_thread(ready_file.touch)  # before the parts start, or a quick failure could leave it behind
        log.info("ready")
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(EventConsumer(engine, kafka, GROUP, [SUBMITTED], handler, DEAD_LETTER).run(stop))
            tasks.create_task(OutboxRelay(engine, kafka).run(stop))
    finally:
        await asyncio.to_thread(ready_file.unlink, missing_ok=True)
        await engine.dispose()
        log.info("stopped")
