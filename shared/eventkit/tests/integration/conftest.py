"""Real Kafka and PostgreSQL in containers, with fixed ports so that they can be stopped and started again."""

import asyncio
import json
import socket
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import pytest
from confluent_kafka import Consumer, Producer
from confluent_kafka.admin import AdminClient
from confluent_kafka.cimpl import NewTopic
from sqlalchemy import MetaData, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from testcontainers.core.container import DockerContainer

from eventkit.consumer import EventConsumer
from eventkit.handling import Handler
from eventkit.outbox import OutboxRelay
from eventkit.settings import Settings
from eventkit.tables import add_tables


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


async def until(condition: Callable[[], Awaitable[Any]] | Callable[[], Any], seconds: float = 20) -> Any:
    """Wait until the condition is true, and return its value."""
    end = time.monotonic() + seconds
    while True:
        value = condition()
        if asyncio.iscoroutine(value):
            value = await value
        if value:
            return value
        assert time.monotonic() < end, f"still not true after {seconds} s"
        await asyncio.sleep(0.05)


@dataclass
class Server:
    container: Any
    address: str

    async def stop(self) -> None:
        await asyncio.to_thread(self.container.get_wrapped_container().stop, timeout=10)

    async def start(self) -> None:
        await asyncio.to_thread(self.container.get_wrapped_container().start)


@pytest.fixture(scope="session")
def kafka() -> Iterator[Server]:
    port = free_port()
    container = DockerContainer("apache/kafka:3.9.1").with_bind_ports(9092, port)
    for name, value in {
        "KAFKA_NODE_ID": "1",
        "KAFKA_PROCESS_ROLES": "broker,controller",
        "KAFKA_LISTENERS": "HOST://:9092,CONTROLLER://:9093",
        "KAFKA_ADVERTISED_LISTENERS": f"HOST://127.0.0.1:{port}",
        "KAFKA_LISTENER_SECURITY_PROTOCOL_MAP": "HOST:PLAINTEXT,CONTROLLER:PLAINTEXT",
        "KAFKA_INTER_BROKER_LISTENER_NAME": "HOST",
        "KAFKA_CONTROLLER_LISTENER_NAMES": "CONTROLLER",
        "KAFKA_CONTROLLER_QUORUM_VOTERS": "1@localhost:9093",
        "KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR": "1",
        "KAFKA_GROUP_INITIAL_REBALANCE_DELAY_MS": "0",
        "KAFKA_AUTO_CREATE_TOPICS_ENABLE": "false",
        "KAFKA_HEAP_OPTS": "-Xms256m -Xmx512m",
    }.items():
        container.with_env(name, value)
    with container:
        server = Server(container, f"127.0.0.1:{port}")
        admin, end = AdminClient({"bootstrap.servers": server.address}), time.monotonic() + 60
        while True:
            try:
                admin.list_topics(timeout=2)
                break
            except Exception:
                assert time.monotonic() < end
        yield server


@pytest.fixture(scope="session")
def postgres() -> Iterator[Server]:
    port = free_port()
    container = DockerContainer("postgres:16-alpine").with_bind_ports(5432, port).with_env("POSTGRES_PASSWORD", "test")
    with container:
        yield Server(container, f"postgresql+asyncpg://postgres:test@127.0.0.1:{port}/postgres")


@pytest.fixture
async def engine(postgres: Server) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(postgres.address, pool_pre_ping=True, connect_args={"timeout": 3})
    metadata = MetaData()
    add_tables(metadata)

    async def create() -> bool:
        try:
            async with engine.begin() as connection:
                await connection.run_sync(metadata.drop_all)
                await connection.run_sync(metadata.create_all)
                await connection.execute(text("DROP TABLE IF EXISTS things"))
                await connection.execute(text("CREATE TABLE things (id text)"))
            return True
        except Exception:
            return False

    await until(create, 60)
    yield engine
    await engine.dispose()


@dataclass
class Bench:
    """One test's own topic and group, with short delays."""

    engine: AsyncEngine
    settings: Settings
    topic: str = field(default_factory=lambda: f"test.{uuid.uuid4().hex}")

    @property
    def dead(self) -> str:
        return f"{self.topic}.dead"

    def create_topics(self) -> None:
        topics = [NewTopic(name, num_partitions=1, replication_factor=1) for name in (self.topic, self.dead)]
        admin = AdminClient({"bootstrap.servers": self.settings.bootstrap})
        for future in admin.create_topics(topics).values():
            future.result(20)

    def send(self, *values: bytes, headers: dict[str, bytes] | None = None) -> None:
        producer = Producer({"bootstrap.servers": self.settings.bootstrap})
        for value in values:
            producer.produce(self.topic, value, b"key", headers=dict(headers or {}))
        assert producer.flush(10) == 0

    async def read(self, topic: str, count: int, seconds: float = 20, more: float = 0.0) -> list[Any]:
        """Read `count` messages from the start, then look `more` seconds longer for unexpected ones."""

        def work() -> list[Any]:
            consumer = Consumer(
                {
                    "bootstrap.servers": self.settings.bootstrap,
                    "group.id": uuid.uuid4().hex,
                    "auto.offset.reset": "earliest",
                }
            )
            consumer.subscribe([topic])
            found: list[Any] = []
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                message = consumer.poll(0.1)
                if message is not None and message.error() is None:
                    found.append(message)
                    if len(found) == count:
                        end = min(end, time.monotonic() + more)
            consumer.close()
            return found

        found = await asyncio.to_thread(work)
        assert len(found) >= count, f"only {len(found)} of {count} arrived"
        return found

    async def rows(self, query: str) -> list[Any]:
        async with self.engine.connect() as connection:
            return list((await connection.execute(text(query))).all())

    @asynccontextmanager
    async def consuming(self, handler: Handler, settings: Settings | None = None) -> AsyncIterator[asyncio.Event]:
        stop = asyncio.Event()
        consumer = EventConsumer(self.engine, settings or self.settings, "group", [self.topic], handler, self.dead)
        async with running(consumer.run(stop), stop):
            yield stop

    @asynccontextmanager
    async def relaying(self) -> AsyncIterator[asyncio.Event]:
        stop = asyncio.Event()
        async with running(OutboxRelay(self.engine, self.settings).run(stop), stop):
            yield stop


@asynccontextmanager
async def running(work: Any, stop: asyncio.Event) -> AsyncIterator[None]:
    task = asyncio.create_task(work)
    try:
        yield
        assert not task.done() or stop.is_set(), "stopped by itself"
    finally:
        stop.set()
        await asyncio.wait_for(task, 12)


@pytest.fixture
def bench(kafka: Server, engine: AsyncEngine) -> Bench:
    settings = Settings(
        bootstrap=kafka.address,
        quick_delays=(0.1, 0.2),
        retry_delays=(0.5, 0.5, 0.5),
        retry_poll=0.1,
        pause_first=0.2,
        pause_longest=1.0,
        session_timeout=6.0,
        send_timeout=3.0,
    )
    bench = Bench(engine, settings)
    bench.create_topics()
    return bench


def payload(event: Any) -> bytes:
    return json.dumps(event.payload()).encode()
