"""Transactional outbox: save an event together with other data, and send it to Kafka afterwards."""

import asyncio
import contextlib
import json
import logging
from functools import partial
from typing import Any
from uuid import UUID

from confluent_kafka import KafkaError, Message, Producer
from sqlalchemy import func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from eventkit.events import Event
from eventkit.settings import Settings
from eventkit.tables import outbox
from eventkit.tracing import current_traceparent, new_traceparent

log = logging.getLogger(__name__)

BATCH = 50
LARGEST_PAYLOAD = 900_000  # Kafka refuses more than 1 MB. A row it refuses would stay here for ever.


async def add_event(connection: AsyncConnection, topic: str, key: str, event: Event) -> None:
    """Save the event in the caller's transaction. It is sent only if that transaction commits."""
    await add_message(connection, topic, key, event.event_id, event.payload())


async def add_message(
    connection: AsyncConnection, topic: str, key: str | None, message_id: UUID, payload: dict[str, Any]
) -> None:
    size = len(json.dumps(payload))
    if size > LARGEST_PAYLOAD:
        raise ValueError(f"The event has {size} bytes; at most {LARGEST_PAYLOAD} are allowed")
    await connection.execute(
        insert(outbox).values(
            event_id=message_id,
            topic=topic,
            key=key,
            payload=payload,
            trace_context=current_traceparent() or new_traceparent(),
        )
    )


class OutboxRelay:
    """Sends saved events. Several may run at once. After a crash an event can be sent twice, but is never lost."""

    def __init__(self, engine: AsyncEngine, settings: Settings) -> None:
        self._engine, self._settings = engine, settings
        self._producer: Producer | None = None

    async def run(self, stop: asyncio.Event) -> None:
        failures = 0
        while not stop.is_set():
            try:
                found, sent = await self._send_batch()
            except Exception:
                log.exception("outbox_failed")
                found, sent = 1, 0
            if sent < found:
                failures += 1
                self._producer = None  # a Kafka producer can break for good, so start again with a new one
            else:
                failures = 0
                if found == BATCH:
                    continue  # there is probably more
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), min(self._settings.outbox_poll * 2 ** min(failures, 10), 5.0))

    async def _send_batch(self) -> tuple[int, int]:
        """Returns how many events were found and how many Kafka confirmed."""
        async with self._engine.begin() as connection:
            rows = (
                await connection.execute(
                    select(outbox)
                    .where(outbox.c.sent_at.is_(None))
                    .order_by(outbox.c.id)
                    .limit(BATCH)
                    .with_for_update(skip_locked=True)
                )
            ).all()
            if not rows:
                return 0, 0
            producer = self._producer = self._producer or Producer(self._producer_config())
            confirmed: list[int] = []
            errors: set[str] = set()
            for row in rows:
                producer.produce(
                    row.topic,
                    json.dumps(row.payload).encode(),
                    None if row.key is None else row.key.encode(),
                    headers={"traceparent": row.trace_context.encode()},
                    on_delivery=partial(_note_result, row.id, confirmed, errors),
                )
            # Longer than the producer's own limit, so every event has a result when this returns.
            await asyncio.to_thread(producer.flush, self._settings.send_timeout + 1)
            if len(confirmed) < len(rows):
                log.warning("outbox_not_sent", extra={"count": len(rows) - len(confirmed), "errors": sorted(errors)})
            if confirmed:
                await connection.execute(update(outbox).where(outbox.c.id.in_(confirmed)).values(sent_at=func.now()))
            return len(rows), len(confirmed)

    def _producer_config(self) -> dict[str, Any]:
        return {
            **self._settings.connection(),
            "enable.idempotence": True,
            "message.timeout.ms": int(self._settings.send_timeout * 1000),
            "linger.ms": 5,
            "logger": logging.getLogger("eventkit.kafka"),
        }


def _note_result(
    row_id: int, confirmed: list[int], errors: set[str], error: KafkaError | None, _message: Message
) -> None:
    if error is None:
        confirmed.append(row_id)
    else:
        errors.add(error.str())
