"""Entry point: python -m data_uploader. A missing or wrong setting stops it at once, naming the setting."""

import asyncio
import contextlib
import os
import signal
import tempfile
from pathlib import Path

import httpx
from eventkit.logs import setup_logging
from eventkit.settings import Settings as KafkaSettings

from data_uploader import bigquery, pre_adjudication
from data_uploader.copies import DocumentCopies
from data_uploader.database import Database, create_engine
from data_uploader.runs import Runs
from data_uploader.service import run
from data_uploader.settings import Settings


async def main() -> None:
    setup_logging("data-uploader")
    settings, kafka = Settings.from_env(), KafkaSettings.from_env()
    stop = asyncio.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        # Windows has no signal handlers in asyncio. There, Ctrl+C ends the program directly.
        with contextlib.suppress(NotImplementedError):
            asyncio.get_running_loop().add_signal_handler(name, stop.set)
    ready_file = Path(os.environ.get("READY_FILE", Path(tempfile.gettempdir()) / "data-uploader-ready"))
    agent_token = pre_adjudication.google_token(settings.pre_adjudication_url) if settings.google else None
    copies = DocumentCopies(
        settings.source_bucket, settings.documents_bucket, settings.project, settings.storage_emulator
    )
    engine = create_engine(settings.database_url)
    try:
        async with httpx.AsyncClient(follow_redirects=False) as client:
            agent = pre_adjudication.PreAdjudication(client, settings.pre_adjudication_url, agent_token)
            database = Database(engine)
            dataset = f"{settings.project}.{settings.dataset}"
            table_token = bigquery.google_token() if settings.google else None
            export = bigquery.Export(database, client, settings.bigquery_url, dataset, table_token)
            await run(stop, engine, kafka, Runs(database, copies, agent).handle, export.run, ready_file)
    finally:
        copies.close()


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())
