"""Receives events one at a time. An event counts as done only when its handler succeeded or its failure is stored."""

import asyncio
import contextlib
import logging
import threading
from collections.abc import Awaitable, Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Any

from confluent_kafka import Consumer, KafkaException, Message, TopicPartition
from sqlalchemy.ext.asyncio import AsyncEngine

from eventkit.failures import FailedEventRetrier, Source, store_failure, traceparent
from eventkit.handling import Handler, Result, attempt, describe
from eventkit.logs import log_fields
from eventkit.settings import Settings
from eventkit.tracing import use_trace

log = logging.getLogger(__name__)

type Call = Callable[..., Awaitable[Any]]


class EventConsumer:
    """What the handler raises decides what happens to the event:

    nothing                                 done
    InvalidEvent, PermanentError            stored as dead, next event
    DependencyUnavailable, database lost    wait and repeat the same event
    anything else                           a few quick attempts, then set aside, next event

    Events can arrive twice. Use `eventkit.handling.first_time` or an equivalent check in the handler.

    `on_joined` is called once, when Kafka has given this consumer its place in the group for the first time.
    """

    def __init__(
        self,
        engine: AsyncEngine,
        settings: Settings,
        group: str,
        topics: list[str],
        handler: Handler,
        dead_letter_topic: str,
        on_joined: Callable[[], None] | None = None,
    ) -> None:
        self._engine, self._settings, self._group, self._topics = engine, settings, group, topics
        self._handler, self._dead_letter_topic = handler, dead_letter_topic
        self._retrier = FailedEventRetrier(engine, settings, group, handler, dead_letter_topic)
        self._paused = False
        self._joined = False
        self._on_joined = on_joined

    async def run(self, stop: asyncio.Event) -> None:
        """Work until `stop` is set. Also tries events again that were set aside."""
        async with asyncio.TaskGroup() as tasks:
            retrying = tasks.create_task(self._retrier.run(stop))
            await self._receive(stop)
            retrying.cancel()  # an abandoned retry is repeated when its reservation ends

    def _config(self) -> dict[str, Any]:
        session = int(self._settings.session_timeout * 1000)
        return {
            **self._settings.connection(),
            "group.id": self._group,
            "auto.offset.reset": "earliest",
            # Only finished events are stored for commit. The client commits them every second and when it closes.
            # A crash in between repeats events, which is allowed.
            "enable.auto.offset.store": False,
            "enable.auto.commit": True,
            "auto.commit.interval.ms": 1000,
            "session.timeout.ms": session,
            "heartbeat.interval.ms": session // 5,
            "logger": logging.getLogger("eventkit.kafka"),
        }

    async def _receive(self, stop: asyncio.Event) -> None:
        # All calls to Kafka happen in this one thread, so none can block the event loop or overlap.
        kafka = ThreadPoolExecutor(1, thread_name_prefix="kafka")
        loop = asyncio.get_running_loop()

        async def call(function: Callable[[], Any]) -> Any:
            return await loop.run_in_executor(kafka, function)

        consumer: Consumer = await call(lambda: Consumer(self._config()))
        try:
            await call(lambda: consumer.subscribe(self._topics, on_assign=self._on_assign))
            while not stop.is_set():
                message: Message | None = await call(lambda: consumer.poll(0.2))
                if self._joined and self._on_joined:
                    self._on_joined()  # here, not in `_on_assign`, which runs in the Kafka thread
                    self._on_joined = None
                if message is None:
                    continue
                if error := message.error():
                    log.warning("kafka_error", extra={"error": error.str()})
                    if error.fatal():
                        raise KafkaException(error)
                    continue
                if await self._finish(call, consumer, message, stop):
                    # Fails if the partition now belongs to another instance, which then repeats the event.
                    with contextlib.suppress(KafkaException):
                        await call(partial(consumer.store_offsets, message=message))
        finally:
            kafka.shutdown(wait=False)
            await _close(consumer)

    async def _finish(self, call: Call, consumer: Consumer, message: Message, stop: asyncio.Event) -> bool:
        """Process one message while keeping contact with Kafka. False if it was abandoned because of `stop`."""
        work = asyncio.create_task(self._process(Source.of(self._group, message), stop))
        stopping = asyncio.create_task(stop.wait())
        try:
            await asyncio.wait({work, stopping}, timeout=1, return_when=asyncio.FIRST_COMPLETED)
            while not work.done() and not stopping.done():
                # Kafka removes a consumer that does not poll. Paused partitions deliver nothing.
                await call(lambda: self._poll_paused(consumer))
                await asyncio.wait({work, stopping}, timeout=1, return_when=asyncio.FIRST_COMPLETED)
            await asyncio.wait({work}, timeout=self._settings.stop_grace)
            if work.done():
                return work.result()
            log.warning("event_abandoned", extra={"topic": message.topic(), "offset": message.offset()})
            return False
        finally:
            stopping.cancel()
            if not work.done():
                work.cancel()
                await asyncio.wait({work}, timeout=1)
            if self._paused:
                await call(lambda: self._resume(consumer))

    def _poll_paused(self, consumer: Consumer) -> None:
        if not self._paused:
            self._paused = True
            consumer.pause(consumer.assignment())
        message = consumer.poll(0)
        if message is not None and message.error() is None:  # must not happen; if it does, read it again later
            topic, partition, offset = message.topic(), message.partition(), message.offset()
            assert topic is not None and partition is not None and offset is not None
            consumer.seek(TopicPartition(topic, partition, offset))

    def _resume(self, consumer: Consumer) -> None:
        self._paused = False
        consumer.resume(consumer.assignment())

    def _on_assign(self, consumer: Consumer, partitions: list[TopicPartition]) -> None:
        consumer.assign(partitions)
        self._joined = True
        if self._paused:
            consumer.pause(partitions)

    async def _process(self, source: Source, stop: asyncio.Event) -> bool:
        place = {"topic": source.topic, "partition": source.partition, "offset": source.offset}
        attempts, pause = 0, self._settings.pause_first
        with use_trace(traceparent(source.headers)), log_fields(**place):
            while True:
                result, error = await attempt(self._engine, self._handler, source.payload)
                if error is None:
                    log.info("event_done")
                    return True
                if result is Result.UNAVAILABLE:
                    _log_pause(pause, error)
                    delay, pause = pause, min(pause * 2, self._settings.pause_longest)
                else:
                    attempts, pause = attempts + 1, self._settings.pause_first
                    if result is Result.PERMANENT or attempts > len(self._settings.quick_delays):
                        return await self._store(source, error, attempts, result is Result.PERMANENT, stop)
                    delay = self._settings.quick_delays[attempts - 1]
                if await _stopped_within(stop, delay):
                    return False

    async def _store(self, source: Source, error: Exception, attempts: int, dead: bool, stop: asyncio.Event) -> bool:
        """Never go on before the failure is stored, however long that takes."""
        pause = self._settings.pause_first
        while True:
            try:
                await store_failure(
                    self._engine,
                    self._settings,
                    source,
                    error,
                    attempts=attempts,
                    dead=dead,
                    dead_letter_topic=self._dead_letter_topic,
                )
                return True
            except Exception as problem:
                _log_pause(pause, problem)
            if await _stopped_within(stop, pause):
                return False
            pause = min(pause * 2, self._settings.pause_longest)


def _log_pause(seconds: float, error: Exception) -> None:
    error_type, error_message = describe(error)
    fields = {"seconds": seconds, "error_type": error_type, "error_message": error_message}
    log.warning("consumer_paused", extra=fields)


async def _stopped_within(stop: asyncio.Event, seconds: float) -> bool:
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(stop.wait(), seconds)
    return stop.is_set()


async def _close(consumer: Consumer) -> None:
    """Commit and leave the group. If Kafka is down this can hang, so it must not keep the program alive."""
    closing = threading.Thread(target=consumer.close, name="kafka-close", daemon=True)
    closing.start()
    await asyncio.to_thread(closing.join, 3)
    if closing.is_alive():
        log.warning("kafka_close_timed_out")
