import asyncio
from typing import Any

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import CheckConstraint, Connection, make_url, text
from sqlalchemy.ext.asyncio import create_async_engine

from claims_api.database import metadata

from .conftest import Postgres, alembic


async def test_up_down_up_and_equal_to_the_code(postgres: Postgres) -> None:
    admin = create_async_engine(postgres.url, isolation_level="AUTOCOMMIT")
    async with admin.connect() as connection:
        await connection.execute(text("DROP DATABASE IF EXISTS migrations"))
        await connection.execute(text("CREATE DATABASE migrations"))
    await admin.dispose()
    url = make_url(postgres.url).set(database="migrations").render_as_string(hide_password=False)

    def compare(connection: Connection) -> tuple[Any, set[str]]:
        difference = compare_metadata(MigrationContext.configure(connection), metadata)
        checks = text("SELECT conname FROM pg_constraint WHERE contype = 'c' AND connamespace = 'public'::regnamespace")
        return difference, {name for (name,) in connection.execute(checks)}

    async def state() -> tuple[Any, set[str]]:
        engine = create_async_engine(url)
        async with engine.connect() as connection:
            result = await connection.run_sync(compare)
        await engine.dispose()
        return result

    await asyncio.to_thread(alembic, url, "upgrade", "head")
    await asyncio.to_thread(alembic, url, "upgrade", "head")  # again changes nothing
    in_code = {str(c.name) for t in metadata.tables.values() for c in t.constraints if isinstance(c, CheckConstraint)}
    assert await state() == ([], in_code)
    await asyncio.to_thread(alembic, url, "downgrade", "-1")
    assert len((await state())[0]) > 0
    await asyncio.to_thread(alembic, url, "upgrade", "head")
    assert await state() == ([], in_code)
