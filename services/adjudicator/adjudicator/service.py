"""The running service: consumers for claims, AI reports, a person's feedback and an admin's requests; the
relay sends events."""

import asyncio
import logging
from functools import partial
from pathlib import Path

from eventkit.consumer import EventConsumer
from eventkit.failure_actions import REQUESTED, FailureActions
from eventkit.handling import Handler
from eventkit.outbox import OutboxRelay
from eventkit.ready import Ready
from eventkit.settings import Settings
from sqlalchemy.ext.asyncio import AsyncEngine

from adjudicator.adjudication import REPORT_GROUP
from adjudicator.feedback import GROUP as FEEDBACK_GROUP
from adjudicator.messages import PRE_ADJUDICATED, REVIEWED, SUBMITTED

GROUP = "adjudicator"
ACTIONS_GROUP = "adjudicator-actions"  # replay and discard, asked for on the admin page (044)
DEAD_LETTER = "claims.dead-letter.v1"

log = logging.getLogger(__name__)


async def run(
    stop: asyncio.Event,
    engine: AsyncEngine,
    kafka: Settings,
    submitted: Handler,
    reported: Handler,
    feedback: Handler,
    ready_file: Path,
) -> None:
    """`ready_file` exists only while the service runs; the local container health check looks for it.

    On Google Cloud, READY_PORT opens when all consumers have their place in Kafka and the database answers.

    If one part fails, all stop and the program ends, so that it is started again. The parts share the pool of 2
    connections (LLD 4.4); each holds one for a short transaction only.
    """
    try:
        owned = (GROUP, REPORT_GROUP, FEEDBACK_GROUP, ACTIONS_GROUP)
        actions = FailureActions(engine, ACTIONS_GROUP, owned)
        consumers = (
            (GROUP, SUBMITTED, submitted),
            (REPORT_GROUP, PRE_ADJUDICATED, reported),
            (FEEDBACK_GROUP, REVIEWED, feedback),
            (ACTIONS_GROUP, REQUESTED, actions.handle),
        )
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
    finally:
        await asyncio.to_thread(ready_file.unlink, missing_ok=True)
        await engine.dispose()
        log.info("stopped")
