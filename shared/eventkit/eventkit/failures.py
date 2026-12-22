"""Events that could not be processed: stored, tried again, and repaired by a person.

What happens to a dead event is reported as failed-event.changed.v1, for the admin page.

Needs DATABASE_URL, for example postgresql+asyncpg://user:password@host/database

python -m eventkit.failures list
python -m eventkit.failures replay ID --by NAME --note "fixed in release 12"
python -m eventkit.failures replay --all-dead --by NAME --note "..."
python -m eventkit.failures discard ID --by NAME --note "test data"
"""

import argparse
import asyncio
import base64
import contextlib
import logging
import os
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Self
from uuid import UUID, uuid4

from confluent_kafka import Message
from sqlalchemy import ColumnElement, Row, and_, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from eventkit.events import Event
from eventkit.handling import Handler, Result, attempt, describe
from eventkit.logs import log_fields
from eventkit.outbox import add_event, add_message
from eventkit.settings import Settings
from eventkit.tables import failed_events as table
from eventkit.tracing import use_trace

log = logging.getLogger(__name__)

LARGEST_COPY = 500_000  # bytes of the original in the dead-letter copy. The table always has all of it.

CHANGED = "failed-event.changed.v1"
# The consumer that saves those reports for the admin page. Its own failures are not: each would cause one more.
LIST_GROUP = "failed-event-list"

type Headers = list[tuple[str, bytes | None]]


@dataclass(frozen=True)
class Source:
    """One Kafka message, with all that is needed to handle it again later."""

    group: str
    topic: str
    partition: int
    offset: int
    time: datetime
    key: bytes | None
    payload: bytes
    headers: Headers

    @classmethod
    def of(cls, group: str, message: Message) -> Self:
        topic, partition, offset = message.topic(), message.partition(), message.offset()
        assert topic is not None and partition is not None and offset is not None
        headers: Any = message.headers() or []
        return cls(
            group=group,
            topic=topic,
            partition=partition,
            offset=offset,
            time=datetime.fromtimestamp(max(message.timestamp()[1], 0) / 1000, UTC),
            key=_bytes(message.key()),
            payload=_bytes(message.value()) or b"",
            headers=[(name, _bytes(value)) for name, value in headers],
        )


def _bytes(value: str | bytes | None) -> bytes | None:
    return value.encode() if isinstance(value, str) else value


def traceparent(headers: Headers) -> str | None:
    value = next((value for name, value in headers if name == "traceparent"), None)
    return value.decode("ascii", "replace") if value else None


async def store_failure(
    engine: AsyncEngine,
    settings: Settings,
    source: Source,
    error: Exception,
    *,
    attempts: int,
    dead: bool,
    dead_letter_topic: str,
) -> None:
    error_type, error_message = describe(error)
    failure_id = uuid4()
    dead = dead or not settings.retry_delays
    async with engine.begin() as connection:
        result = await connection.execute(
            insert(table)
            .values(
                id=failure_id,
                consumer_group=source.group,
                topic=source.topic,
                partition=source.partition,
                offset=source.offset,
                message_time=source.time,
                key=source.key,
                payload=source.payload,
                headers=[[n, None if v is None else base64.b64encode(v).decode()] for n, v in source.headers],
                error_type=error_type,
                error_message=error_message,
                attempts=attempts,
                status="DEAD" if dead else "WAITING",
                next_attempt_at=None if dead else _in_seconds(settings.retry_delays[0]),
            )
            .on_conflict_do_nothing(constraint="uq_failed_events_source")
            .returning(table)
        )
        row = result.first()
        if row is None:
            return  # stored before, and delivered again after a restart
        if dead:
            await _announce_dead(connection, row, dead_letter_topic)
            await report(connection, row)
    _log_failure(row)


def _log_failure(row: Row[Any]) -> None:
    dead = row.status == "DEAD"
    log.log(
        logging.ERROR if dead else logging.WARNING,
        "event_dead" if dead else "event_set_aside",
        extra={"failure_id": row.id, "error_type": row.error_type, "error_message": row.error_message},
    )


def _in_seconds(seconds: float) -> ColumnElement[Any]:
    return func.now() + timedelta(seconds=seconds)


async def _announce_dead(connection: AsyncConnection, row: Row[Any], topic: str) -> None:
    copy = {
        "failure_id": str(row.id),
        "failed_at": datetime.now(UTC).isoformat(),
        "consumer_group": row.consumer_group,
        "source": {"topic": row.topic, "partition": row.partition, "offset": row.offset},
        "error": {"type": row.error_type, "message": row.error_message},
        "attempts": row.attempts,
        "payload_base64": base64.b64encode(row.payload[:LARGEST_COPY]).decode(),
    }
    # A new message ID, because after a replay the same failure can be announced again.
    await add_message(connection, topic, _key(row), uuid4(), copy)


def _key(row: Row[Any]) -> str | None:
    return None if row.key is None else row.key.decode("utf-8", "replace").replace("\x00", "")


async def report(connection: AsyncConnection, row: Row[Any]) -> None:
    """The complete state of a failed event, without its content. Saved with the change it describes."""
    if row.consumer_group == LIST_GROUP:
        return
    data = {
        "failure_id": str(row.id),
        "consumer_group": row.consumer_group,
        "source_topic": row.topic,
        "key": _key(row),
        "status": row.status,
        "error": {"type": row.error_type, "message": row.error_message},
        "attempts": row.attempts,
        "first_failed_at": row.first_failed_at.isoformat(),
        "changed_at": row.updated_at.isoformat(),
        "next_attempt_at": None if row.next_attempt_at is None else row.next_attempt_at.isoformat(),
        "handled_by": row.handled_by,
        "note": row.note,
    }
    await add_event(connection, CHANGED, str(row.id), Event.new(CHANGED, data))


class FailedEventRetrier:
    """Tries stored events again when they are due. `EventConsumer` runs one by itself."""

    def __init__(
        self, engine: AsyncEngine, settings: Settings, group: str, handler: Handler, dead_letter_topic: str
    ) -> None:
        self._engine, self._settings, self._group = engine, settings, group
        self._handler, self._dead_letter_topic = handler, dead_letter_topic

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                if await self._retry_one():
                    continue
            except Exception:
                log.exception("retry_failed")
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), self._settings.retry_poll)

    async def _retry_one(self) -> bool:
        row = await self._take()
        if row is None:
            return False
        headers = [(name, None if value is None else base64.b64decode(value)) for name, value in row.headers]
        with use_trace(traceparent(headers)), log_fields(failure_id=row.id, topic=row.topic):
            result, error = await attempt(self._engine, self._handler, row.payload)
            await self._record(row, result, error)
        return result is not Result.UNAVAILABLE

    async def _take(self) -> Row[Any] | None:
        """Reserve one due event. Nothing stays locked while it is handled; the reservation ends by itself."""
        due = (
            select(table.c.id)
            .where(table.c.consumer_group == self._group, table.c.status == "WAITING")
            .where(table.c.next_attempt_at <= func.now())
            .order_by(table.c.next_attempt_at)
            .limit(1)
            .with_for_update(skip_locked=True)
            .scalar_subquery()
        )
        reserve = update(table).where(table.c.id == due).values(next_attempt_at=_in_seconds(self._settings.retry_lease))
        async with self._engine.begin() as connection:
            return (await connection.execute(reserve.returning(table))).first()

    async def _record(self, row: Row[Any], result: Result, error: Exception | None) -> None:
        delays, retries = self._settings.retry_delays, row.retries + 1
        dead = False
        values: dict[str, Any]
        if result is Result.DONE:
            values = {"status": "RESOLVED", "next_attempt_at": None, "attempts": row.attempts + 1}
        elif result is Result.UNAVAILABLE:
            values = {"next_attempt_at": _in_seconds(self._settings.pause_longest)}
        else:
            assert error is not None
            error_type, error_message = describe(error)
            dead = result is Result.PERMANENT or retries >= len(delays)
            values = {
                "status": "DEAD" if dead else "WAITING",
                "next_attempt_at": None if dead else _in_seconds(delays[retries]),
                "attempts": row.attempts + 1,
                "retries": retries,
                "error_type": error_type,
                "error_message": error_message,
            }
        # Only while the reservation is still ours: somebody may have replayed or discarded the event meanwhile.
        ours = and_(table.c.id == row.id, table.c.status == "WAITING", table.c.next_attempt_at == row.next_attempt_at)
        change = update(table).where(ours).values(updated_at=func.clock_timestamp(), **values).returning(table)
        async with self._engine.begin() as connection:
            changed = (await connection.execute(change)).first()
            if changed is not None and dead:
                await _announce_dead(connection, changed, self._dead_letter_topic)
            # Until an event is dead for the first time, its delayed attempts are nobody's business.
            if changed is not None and result is not Result.UNAVAILABLE and (dead or changed.handled_by is not None):
                await report(connection, changed)
        if changed is None:
            log.warning("retry_result_ignored")
        elif result is Result.DONE:
            log.info("event_resolved")
        elif result is not Result.UNAVAILABLE:
            _log_failure(changed)


REPLAYED: dict[str, Any] = {"status": "WAITING", "next_attempt_at": func.now(), "retries": 0}
DISCARDED: dict[str, Any] = {"status": "DISCARDED", "next_attempt_at": None}


async def list_failures(engine: AsyncEngine) -> list[Row[Any]]:
    """Events that still need attention, oldest first."""
    async with engine.connect() as connection:
        query = select(table).where(table.c.status.in_(("WAITING", "DEAD"))).order_by(table.c.first_failed_at)
        return list((await connection.execute(query)).all())


async def replay(engine: AsyncEngine, failure_id: UUID | None, by: str, note: str) -> int:
    """Give one event, or all dead ones, fresh attempts. The running service picks them up."""
    chosen = table.c.status == "DEAD" if failure_id is None else table.c.id == failure_id
    async with engine.begin() as connection:
        return await change(connection, chosen, by, note, **REPLAYED)


async def discard(engine: AsyncEngine, failure_id: UUID, by: str, note: str) -> int:
    chosen = and_(table.c.id == failure_id, table.c.status.in_(("WAITING", "DEAD")))
    async with engine.begin() as connection:
        return await change(connection, chosen, by, note, **DISCARDED)


async def change(connection: AsyncConnection, chosen: ColumnElement[bool], by: str, note: str, **values: Any) -> int:
    """What a person does with failed events, and the report about it."""
    # The clock and not now(): the later of two changes must have the later time, whichever began first.
    values = {"handled_by": by, "note": note, "updated_at": func.clock_timestamp(), **values}
    rows = (await connection.execute(update(table).where(chosen).values(**values).returning(table))).all()
    for row in rows:
        await report(connection, row)
    return len(rows)


async def run_command(arguments: argparse.Namespace) -> int:
    engine = create_async_engine(os.environ["DATABASE_URL"], hide_parameters=True, connect_args={"timeout": 10})
    try:
        if arguments.command == "list":
            rows = await list_failures(engine)
            for row in rows:
                print(
                    f"{row.id}  {row.status:<7}  {row.attempts} attempts  {row.first_failed_at:%Y-%m-%d %H:%M}Z  "
                    f"{row.consumer_group}  {row.topic}[{row.partition}]@{row.offset}  "
                    f"{row.error_type}: {row.error_message}"
                )
            print(f"{len(rows)} failed event(s)")
            return 0
        if arguments.command == "replay":
            changed = await replay(engine, arguments.id, arguments.by, arguments.note)
        else:
            changed = await discard(engine, arguments.id, arguments.by, arguments.note)
        print(f"{changed} event(s) changed")
        return 0 if changed or arguments.id is None else 1
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m eventkit.failures", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    replaying, discarding = commands.add_parser("replay"), commands.add_parser("discard")
    which = replaying.add_mutually_exclusive_group(required=True)
    which.add_argument("id", nargs="?", type=UUID)
    which.add_argument("--all-dead", action="store_true")
    discarding.add_argument("id", type=UUID)
    for changing in (replaying, discarding):
        changing.add_argument("--by", required=True, help="who does this")
        changing.add_argument("--note", required=True, help="why")
    arguments = parser.parse_args(argv)
    if "DATABASE_URL" not in os.environ:
        parser.error("DATABASE_URL is not set")
    return asyncio.run(run_command(arguments))


if __name__ == "__main__":
    sys.exit(main())
