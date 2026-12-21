"""Entry point: python -m adjudicator. A missing or wrong setting stops it at once, naming the setting."""

import asyncio
import contextlib
import os
import signal
import tempfile
from pathlib import Path

import httpx
from eventkit.logs import setup_logging
from eventkit.settings import Settings as KafkaSettings

from adjudicator.adjudication import Adjudication
from adjudicator.database import Database, create_engine
from adjudicator.feedback import Feedback
from adjudicator.pre_adjudication import PreAdjudication, google_token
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
    token = google_token(settings.pre_adjudication_url) if settings.pre_adjudication_auth == "google" else None
    engine = create_engine(settings.database_url)
    async with httpx.AsyncClient(follow_redirects=False) as client:
        pre_adjudication = PreAdjudication(client, settings.pre_adjudication_url, token)
        database = Database(engine)
        handler = Adjudication(database, pre_adjudication, settings.limits).handle
        await run(stop, engine, kafka, handler, Feedback(database).handle, ready_file)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())
