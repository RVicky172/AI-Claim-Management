import asyncio
import time

from .conftest import Api, Postgres


async def test_readiness_follows_the_database(api: Api, postgres: Postgres) -> None:
    assert (await api.client.get("/health/ready")).status_code == 200
    await postgres.stop()
    try:
        started = time.monotonic()
        assert (await api.client.get("/health/ready")).status_code == 503
        assert time.monotonic() - started < 3
        assert (await api.client.get("/health/live")).status_code == 200
    finally:
        await postgres.start()
    end = time.monotonic() + 30
    while (await api.client.get("/health/ready")).status_code != 200:
        assert time.monotonic() < end
        await asyncio.sleep(0.2)
    assert (await api.create("claimant")).status_code == 201
