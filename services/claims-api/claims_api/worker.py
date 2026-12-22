"""Starts claims-worker: python -m claims_api.worker

It sends the events saved by the API to Kafka (the API itself never talks to Kafka), saves the outcomes the adjudicator
sends, reports claims that wait too long for theirs, keeps the list of failed events for the admin page, and carries out
what an admin asks for with its own failed events.
"""

import asyncio
import contextlib
import logging
import os
import signal
import tempfile
from datetime import timedelta
from functools import partial
from pathlib import Path

from eventkit.consumer import EventConsumer
from eventkit.failure_actions import REQUESTED, FailureActions
from eventkit.failures import CHANGED, LIST_GROUP
from eventkit.logs import setup_logging
from eventkit.outbox import OutboxRelay
from eventkit.ready import Ready
from eventkit.settings import Settings
from sqlalchemy.ext.asyncio import AsyncEngine

from claims_api.database import Database, create_engine
from claims_api.failures import FailureReports
from claims_api.results import ADJUDICATED, GROUP, Results
from claims_api.settings import WorkerSettings
from claims_api.stuck import StuckCheck

CONNECTIONS = 3  # LLD 4.4; all parts share them, each for short transactions only
ACTIONS_GROUP = "claims-worker-actions"
DEAD_LETTER = "claims.dead-letter.v1"

log = logging.getLogger(__name__)


async def run(
    stop: asyncio.Event, engine: AsyncEngine, kafka: Settings, settings: WorkerSettings, ready_file: Path
) -> None:
    """`ready_file` exists only while the worker runs; the local container health check looks for it.

    On Google Cloud, READY_PORT opens when all consumers have their place in Kafka and the database answers.

    If one part fails, all stop and the program ends, so that it is started again.
    """
    try:
        database = Database(engine)
        consumers = (
            (GROUP, ADJUDICATED, Results(database).handle),
            (LIST_GROUP, CHANGED, FailureReports(engine).handle),
            (ACTIONS_GROUP, REQUESTED, FailureActions(engine, ACTIONS_GROUP, (GROUP, ACTIONS_GROUP)).handle),
        )
        ready = Ready.from_env(engine, [group for group, _, _ in consumers])
        await asyncio.to_thread(ready_file.touch)  # before the parts start, or a quick failure could leave it behind
        log.info("ready")
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(OutboxRelay(engine, kafka).run(stop))
            for group, topic, handle in consumers:
                joined = partial(ready.done, group)
                consumer = EventConsumer(engine, kafka, group, [topic], handle, DEAD_LETTER, on_joined=joined)
                tasks.create_task(consumer.run(stop))
            tasks.create_task(ready.run(stop))
            after, every = (
                timedelta(minutes=settings.stuck_after_minutes),
                timedelta(minutes=settings.stuck_check_minutes),
            )
            tasks.create_task(StuckCheck(database.find_stuck, after, every).run(stop))
            await stop.wait()
    finally:
        await asyncio.to_thread(ready_file.unlink, missing_ok=True)
        await engine.dispose()
        log.info("stopped")


async def main() -> None:
    setup_logging("claims-worker")
    settings = WorkerSettings.from_env()  # a wrong setting stops the start here
    stop = asyncio.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        # Windows has no signal handlers in asyncio. There, Ctrl+C ends the program directly.
        with contextlib.suppress(NotImplementedError):
            asyncio.get_running_loop().add_signal_handler(name, stop.set)
    ready_file = Path(os.environ.get("READY_FILE", Path(tempfile.gettempdir()) / "claims-worker-ready"))
    await run(stop, create_engine(settings.database_url, CONNECTIONS), Settings.from_env(), settings, ready_file)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())
