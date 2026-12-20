"""The tables eventkit needs. Each service creates them in its own database with its own migrations.

from eventkit.tables import add_tables
add_tables(my_metadata)  # before Alembic looks at my_metadata
"""

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    Identity,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

_metadata = MetaData()
_Time = DateTime(timezone=True)

outbox = Table(
    "outbox",
    _metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("event_id", Uuid, nullable=False),
    Column("topic", Text, nullable=False),
    Column("key", Text),
    Column("payload", JSONB, nullable=False),
    Column("trace_context", Text, nullable=False),
    Column("created_at", _Time, nullable=False, server_default=func.now()),
    Column("sent_at", _Time),
    UniqueConstraint("event_id", name="uq_outbox_event_id"),
    Index("ix_outbox_unsent", "id", postgresql_where=text("sent_at IS NULL")),
)

processed_events = Table(
    "processed_events",
    _metadata,
    Column("consumer_group", Text, primary_key=True),
    Column("event_id", Uuid, primary_key=True),
    Column("processed_at", _Time, nullable=False, server_default=func.now()),
)

failed_events = Table(
    "failed_events",
    _metadata,
    Column("id", Uuid, primary_key=True),
    Column("consumer_group", Text, nullable=False),
    Column("topic", Text, nullable=False),
    Column("partition", Integer, nullable=False),
    Column("offset", BigInteger, nullable=False),
    # Part of the identity: a Kafka cluster that is deleted and created again counts offsets from 0 again.
    Column("message_time", _Time, nullable=False),
    Column("key", LargeBinary),
    Column("payload", LargeBinary, nullable=False),
    Column("headers", JSONB, nullable=False),  # [[name, value in base64], ...]
    Column("error_type", Text, nullable=False),
    Column("error_message", Text, nullable=False),
    Column("attempts", Integer, nullable=False),  # all of them
    Column("retries", Integer, nullable=False, server_default="0"),  # delayed ones, since set aside or replayed
    Column("status", Text, nullable=False),
    Column("next_attempt_at", _Time),
    Column("first_failed_at", _Time, nullable=False, server_default=func.now()),
    Column("updated_at", _Time, nullable=False, server_default=func.now()),
    Column("handled_by", Text),
    Column("note", Text),
    UniqueConstraint("consumer_group", "topic", "partition", "offset", "message_time", name="uq_failed_events_source"),
    CheckConstraint("status IN ('WAITING', 'DEAD', 'RESOLVED', 'DISCARDED')", name="ck_failed_events_status"),
    CheckConstraint("status <> 'WAITING' OR next_attempt_at IS NOT NULL", name="ck_failed_events_waiting"),
    Index("ix_failed_events_due", "next_attempt_at", postgresql_where=text("status = 'WAITING'")),
)


def add_tables(metadata: MetaData) -> None:
    for table in _metadata.sorted_tables:
        table.to_metadata(metadata)
