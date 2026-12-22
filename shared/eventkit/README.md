# eventkit

**Owner:** Platform team · **Status:** ready (feature 001)

Small Python library for the services that use Kafka. You write the code that handles one event; eventkit takes care of
lost connections, repeated events, retries, bad messages and shutdown. It contains no business logic, and a test checks
that. Why it works this way: [failure handling](../../docs/shared/04-failure-handling.md). For local setup, see the
[local development guide](../../docs/local/01-development-and-testing.md); the design is in
[Integration 4.5](../../docs/systems/integration/README.md#45-event-processing).

**System:** [Integration](../../docs/systems/integration/README.md)

## Add it to a service

1. In `pyproject.toml`: `dependencies = ["eventkit"]` and
   `[tool.uv.sources] eventkit = { path = "../../shared/eventkit", editable = true }`
2. Copy the `eventkit` lines of the adjudicator: from its `Dockerfile` and from the root `compose.yaml`.
3. Before the first migration: `add_tables(my_metadata)`. This adds `outbox`, `processed_events` and `failed_events`.

| Variable | Value |
| --- | --- |
| `KAFKA_BOOTSTRAP` | `kafka:19092` in containers; the address of the cluster on Google Cloud |
| `KAFKA_AUTH` | `none` (default) or `google` |
| `GOOGLE_MANAGED_KAFKA_AUTH_PRINCIPAL` | Only with `google`, and only if the identity's email cannot be found by itself |
| `READY_PORT` | Optional. The port that `Ready` opens, 8081 on Google Cloud. Without it no port is opened. |
| `GOOGLE_CLOUD_PROJECT` | Optional. When set, log lines carry `logging.googleapis.com/trace`, which links them to their trace in Cloud Logging. Cloud Run does not set it. |

## Use it

```python
setup_logging("my-service")
settings = Settings.from_env()
engine = create_async_engine(url, pool_pre_ping=True, hide_parameters=True, connect_args={"timeout": 10})


# Save an event together with your data. It is sent only if the transaction commits.
async with engine.begin() as connection:
    ...
    await add_event(connection, topic="order.placed.v1", key=order_id, event=Event.new("order.placed.v1", data))


# Handle events. They can arrive twice, so remember them in the same transaction as your changes.
async def handle(event: Event) -> None:
    async with engine.begin() as connection:
        if await first_time(connection, "my-group", event):
            ...


consumer = EventConsumer(engine, settings, "my-group", ["order.placed.v1"], handle, dead_letter_topic="orders.dead.v1")
async with asyncio.TaskGroup() as tasks:
    tasks.create_task(OutboxRelay(engine, settings).run(stop))
    tasks.create_task(consumer.run(stop))
```

**Always run an `OutboxRelay` beside a consumer.** Dead-letter copies are sent through the outbox too.

| The handler | What happens to the event |
| --- | --- |
| returns | Done |
| raises `PermanentError` | Stored as dead at once. Use it when the data can never be accepted. |
| raises `DependencyUnavailable` | The consumer waits and repeats it. **All events behind it wait too.** |
| raises anything else | If the database does not answer: waits and repeats. Otherwise three quick attempts, then set aside and tried again after 1, 5 and 30 minutes. |

A handler must finish within 10 minutes, and every network call in it needs a timeout.

## Tell Cloud Run that the worker is connected

A worker has no address, so Cloud Run cannot ask it anything. `Ready` opens `READY_PORT` inside the container when every named part has
reported and the database answers. Cloud Run's start check looks for that port ([LLD 4.9](../../docs/gcp/03-low-level-design.md#49-cloud-run-settings)).

```python
ready = Ready.from_env(engine, ["my-group"])
consumer = EventConsumer(..., on_joined=lambda: ready.done("my-group"))
async with asyncio.TaskGroup() as tasks:
    tasks.create_task(ready.run(stop))
    tasks.create_task(consumer.run(stop))
```

A consumer reports when Kafka has given it its place in the group, even if that place has no partition. The port stays open until the
worker stops: it says that the start went well, not that Kafka answers now.

## Failed events

Every change of a dead event is reported with `failed-event.changed.v1`, without its content, so that the admin page can show it. To let an admin
replay or discard the failed events of your service, add one consumer, with the groups whose failures are yours:

```python
actions = FailureActions(engine, "my-service-actions", ("my-group", "my-service-actions"))
consumer = EventConsumer(engine, settings, "my-service-actions", [REQUESTED], actions.handle, "orders.dead.v1")
```

Add new groups to `GROUPS` in claims-api's `failures.py`. The page and the two events: [failure
handling](../../docs/shared/04-failure-handling.md#84-replay-and-discard). The commands do the same, and more:

With `DATABASE_URL` of the service, for example `postgresql+asyncpg://user:password@host/database`:

```bash
python -m eventkit.failures list
python -m eventkit.failures replay ID --by NAME --note "fixed in release 12"
python -m eventkit.failures replay --all-dead --by NAME --note "..."
python -m eventkit.failures discard ID --by NAME --note "test data"
```

## Check it

```bash
python scripts/check.py eventkit
python scripts/check.py eventkit --integration   # real Kafka and PostgreSQL in Docker, about 2 minutes
```
