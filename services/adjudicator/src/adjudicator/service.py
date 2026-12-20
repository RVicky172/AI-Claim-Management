"""The running service: start, report ready, work until asked to stop. The Kafka consumer arrives in feature 021."""

import asyncio
import logging
from pathlib import Path

log = logging.getLogger(__name__)


async def run(stop: asyncio.Event, ready_file: Path) -> None:
    """`ready_file` exists only while the service is ready. The container health check looks for it."""
    await asyncio.to_thread(ready_file.touch)
    log.info("ready")
    try:
        await stop.wait()
    finally:
        await asyncio.to_thread(ready_file.unlink, missing_ok=True)
        log.info("stopped")
