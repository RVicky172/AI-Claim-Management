"""The running service: start, report ready, work until asked to stop. The Kafka consumer arrives in feature 021."""

import asyncio
import json
import sys
from pathlib import Path


def log(severity: str, message: str) -> None:
    """Write one JSON line, the format Cloud Logging understands. `eventkit` replaces this in feature 001."""
    print(json.dumps({"severity": severity, "service": "adjudicator", "message": message}), file=sys.stdout, flush=True)


async def run(stop: asyncio.Event, ready_file: Path) -> None:
    """`ready_file` exists only while the service is ready. The container health check looks for it."""
    await asyncio.to_thread(ready_file.touch)
    log("INFO", "ready")
    try:
        await stop.wait()
    finally:
        await asyncio.to_thread(ready_file.unlink, missing_ok=True)
        log("INFO", "stopped")
