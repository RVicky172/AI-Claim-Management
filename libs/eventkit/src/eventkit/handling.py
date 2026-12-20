"""Runs a handler once and decides what a failure means: this event, or everything?"""

import asyncio
import enum
import logging
from collections.abc import Awaitable, Callable

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from eventkit.events import DependencyUnavailable, Event, InvalidEvent, PermanentError
from eventkit.logs import log_fields
from eventkit.tables import processed_events

log = logging.getLogger(__name__)

type Handler = Callable[[Event], Awaitable[None]]


class Result(enum.Enum):
    DONE = "done"
    FAILED = "failed"  # try again later
    PERMANENT = "permanent"  # never try again
    UNAVAILABLE = "unavailable"  # wait; not the fault of this event


async def attempt(engine: AsyncEngine, handler: Handler, value: bytes) -> tuple[Result, Exception | None]:
    try:
        event = Event.parse(value)
        with log_fields(event_id=event.event_id):
            await handler(event)
    except (InvalidEvent, PermanentError) as error:
        return Result.PERMANENT, error
    except DependencyUnavailable as error:
        return Result.UNAVAILABLE, error
    except Exception as error:
        # A lost database shows itself as many kinds of exceptions. Asking the database is simpler and safer.
        if not await database_answers(engine):
            return Result.UNAVAILABLE, error
        log.warning("event_attempt_failed", exc_info=error)
        return Result.FAILED, error
    return Result.DONE, None


async def database_answers(engine: AsyncEngine) -> bool:
    try:
        async with asyncio.timeout(5), engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception:
        return False
    return True


async def first_time(connection: AsyncConnection, group: str, event: Event) -> bool:
    """Remember the event in the caller's transaction. False if it was processed before: then do nothing."""
    result = await connection.execute(
        insert(processed_events)
        .values(consumer_group=group, event_id=event.event_id)
        .on_conflict_do_nothing()
        .returning(processed_events.c.event_id)
    )
    return result.first() is not None


def describe(error: Exception) -> tuple[str, str]:
    """Type and short text of an error, safe to store: PostgreSQL text cannot hold NUL or half characters."""
    original = getattr(error, "orig", None)  # SQLAlchemy adds the statement and its values; leave them out
    message = str(original or error).replace("\x00", "").encode("utf-8", "replace").decode()
    return type(error).__name__, message[:500]
