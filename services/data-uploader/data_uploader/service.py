"""The running service: one consumer works on claims, one on an admin's requests; the relay sends events, the export
fills BigQuery."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from functools import partial
from pathlib import Path

from eventkit.consumer import EventConsumer
from eventkit.failure_actions import REQUESTED, FailureActions
from eventkit.handling import Handler
from eventkit.outbox import OutboxRelay
from eventkit.ready import Ready
from eventkit.settings import Settings
from sqlalchemy.ext.asyncio import AsyncEngine

from data_uploader.messages import SUBMITTED

GROUP = "data-uploader"
ACTIONS_GROUP = "data-uploader-actions"  # replay and discard, asked for on the admin page (044)
DEAD_LETTER = "claims.dead-letter.v1"

log = logging.getLogger(__name__)


async def run(
    stop: asyncio.Event,
    engine: AsyncEngine,
    kafka: Settings,
    handler: Handler,
    export: Callable[[asyncio.Event], Awaitable[None]],
    ready_file: Path,
) -> None:
    """`ready_file` exists only while the service runs; the container health check looks for it.

    If one part fails, all stop and the program ends, so that it is started again.
    """
    try:
        actions = FailureActions(engine, ACTIONS_GROUP, (GROUP, ACTIONS_GROUP))
        consumers = ((GROUP, SUBMITTED, handler), (ACTIONS_GROUP, REQUESTED, actions.handle))
        ready = Ready.from_env(engine, [group for group, _, _ in consumers])
        await asyncio.to_thread(ready_file.touch)  # before the parts start, or a quick failure could leave it behind
        log.info("ready")
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(ready.run(stop))
            for group, topic, handle in consumers:
                joined = partial(ready.done, group)
                consumer = EventConsumer(engine, kafka, group, [topic], handle, DEAD_LETTER, on_joined=joined)
                tasks.create_task(consumer.run(stop))
            tasks.create_task(OutboxRelay(engine, kafka).run(stop))
            tasks.create_task(_run(export, stop))
    finally:
        await asyncio.to_thread(ready_file.unlink, missing_ok=True)
        await engine.dispose()
        log.info("stopped")


async def _run(part: Callable[[asyncio.Event], Awaitable[None]], stop: asyncio.Event) -> None:
    await part(stop)
