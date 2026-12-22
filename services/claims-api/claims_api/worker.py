"""Starts claims-worker: python -m claims_api.worker

Three parts: sends the events saved by the API to Kafka (the API itself never talks to Kafka), saves the outcomes the
adjudicator sends, and reports claims that wait too long for theirs.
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
from eventkit.logs import setup_logging
from eventkit.outbox import OutboxRelay
from eventkit.ready import Ready
from eventkit.settings import Settings
from sqlalchemy.ext.asyncio import AsyncEngine

from claims_api.database import Database, create_engine
from claims_api.results import ADJUDICATED, GROUP, Results
from claims_api.settings import WorkerSettings
from claims_api.stuck import StuckCheck

CONNECTIONS = 3  # LLD 4.4; the three parts share them
DEAD_LETTER = "claims.dead-letter.v1"

log = logging.getLogger(__name__)


async def run(
    stop: asyncio.Event, engine: AsyncEngine, kafka: Settings, settings: WorkerSettings, ready_file: Path
) -> None:
    """`ready_file` exists only while the worker runs; the local container health check looks for it.

    On Google Cloud, READY_PORT opens when the consumer has its place in Kafka and the database answers.

    If one part fails, all stop and the program ends, so that it is started again.
    """
    try:
        ready = Ready.from_env(engine, [GROUP])
        await asyncio.to_thread(ready_file.touch)  # before the parts start, or a quick failure could leave it behind
        log.info("ready")
        async with asyncio.TaskGroup() as tasks:
            database = Database(engine)
            results = Results(database).handle
            tasks.create_task(OutboxRelay(engine, kafka).run(stop))
            joined = partial(ready.done, GROUP)
            consumer = EventConsumer(engine, kafka, GROUP, [ADJUDICATED], results, DEAD_LETTER, on_joined=joined)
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
