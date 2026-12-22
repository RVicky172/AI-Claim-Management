"""Entry point: python -m adjudicator. A missing or wrong setting stops it at once, naming the setting."""

import asyncio
import contextlib
import os
import signal
import tempfile
from pathlib import Path

from eventkit.logs import setup_logging
from eventkit.settings import Settings as KafkaSettings

from adjudicator.adjudication import Adjudication
from adjudicator.database import Database, create_engine
from adjudicator.feedback import Feedback
from adjudicator.service import run
from adjudicator.settings import Settings


async def main() -> None:
    setup_logging("adjudicator")
    settings, kafka = Settings.from_env(), KafkaSettings.from_env()
    stop = asyncio.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        # Windows has no signal handlers in asyncio. There, Ctrl+C ends the program directly.
        with contextlib.suppress(NotImplementedError):
            asyncio.get_running_loop().add_signal_handler(name, stop.set)
    ready_file = Path(os.environ.get("READY_FILE", Path(tempfile.gettempdir()) / "adjudicator-ready"))
    engine = create_engine(settings.database_url)
    database = Database(engine)
    adjudication, feedback = Adjudication(database, settings.limits), Feedback(database)
    await run(stop, engine, kafka, adjudication.submitted, adjudication.reported, feedback.handle, ready_file)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())
