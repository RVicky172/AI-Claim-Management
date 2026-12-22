"""Alembic: changes to the database of data-uploader. Needs DATABASE_URL.

alembic upgrade head                              apply all
alembic downgrade -1                              one step back
alembic revision --autogenerate -m "add x"        write a new one from data_uploader/database.py, then read it
"""

import asyncio
import os

from alembic import context
from sqlalchemy import Connection, text

from data_uploader.database import create_engine, metadata


def migrate(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=metadata)
    with context.begin_transaction():
        connection.execute(text("SELECT pg_advisory_xact_lock(10)"))  # two at once would disturb each other
        context.run_migrations()


async def main() -> None:
    engine = create_engine(os.environ["DATABASE_URL"])
    async with engine.connect() as connection:
        await connection.run_sync(migrate)
        await connection.commit()
    await engine.dispose()


asyncio.run(main())
