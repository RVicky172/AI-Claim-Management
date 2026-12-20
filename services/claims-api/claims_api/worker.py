"""Starts claims-worker: python -m claims_api.worker

Sends the events saved by the API to Kafka. The API itself never talks to Kafka. Saving outcomes follows in feature 022.
"""

import asyncio
import contextlib
import logging
import os
import signal
import tempfile
from pathlib import Path

from eventkit.logs import setup_logging
from eventkit.outbox import OutboxRelay
from eventkit.settings import Settings
from sqlalchemy.ext.asyncio import AsyncEngine

from claims_api.database import create_engine

CONNECTIONS = 3  # LLD 4.4

log = logging.getLogger(__name__)


async def run(stop: asyncio.Event, engine: AsyncEngine, kafka: Settings, ready_file: Path) -> None:
    """`ready_file` exists only while the worker runs; the container health check looks for it.

    If one part fails, all stop and the program ends, so that it is started again.
    """
    try:
        await asyncio.to_thread(ready_file.touch)  # before the parts start, or a quick failure could leave it behind
        log.info("ready")
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(OutboxRelay(engine, kafka).run(stop))
            await stop.wait()
    finally:
        await asyncio.to_thread(ready_file.unlink, missing_ok=True)
        await engine.dispose()
        log.info("stopped")


async def main() -> None:
    setup_logging("claims-worker")
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise ValueError("Not set: DATABASE_URL")
    stop = asyncio.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        # Windows has no signal handlers in asyncio. There, Ctrl+C ends the program directly.
        with contextlib.suppress(NotImplementedError):
            asyncio.get_running_loop().add_signal_handler(name, stop.set)
    ready_file = Path(os.environ.get("READY_FILE", Path(tempfile.gettempdir()) / "claims-worker-ready"))
    await run(stop, create_engine(url, CONNECTIONS), Settings.from_env(), ready_file)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())
