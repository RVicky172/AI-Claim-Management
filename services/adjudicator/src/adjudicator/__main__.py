"""Entry point: python -m adjudicator"""

import asyncio
import contextlib
import os
import signal
import tempfile
from pathlib import Path

from eventkit.logs import setup_logging

from adjudicator.service import run


async def main() -> None:
    setup_logging("adjudicator")
    stop = asyncio.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        # Windows has no signal handlers in asyncio. There, Ctrl+C ends the program directly.
        with contextlib.suppress(NotImplementedError):
            asyncio.get_running_loop().add_signal_handler(name, stop.set)
    default = Path(tempfile.gettempdir()) / "adjudicator-ready"
    await run(stop, Path(os.environ.get("READY_FILE", default)))


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())
