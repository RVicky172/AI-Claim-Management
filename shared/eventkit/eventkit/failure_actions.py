"""Carries out what an admin asks for on the admin page: replay or discard a failed event of this service."""

import logging
from collections.abc import Collection
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from eventkit.events import Event, PermanentError
from eventkit.failures import DISCARDED, REPLAYED, change, report
from eventkit.handling import first_time
from eventkit.logs import log_fields
from eventkit.tables import failed_events as table

REQUESTED = "failed-event.action-requested.v1"

log = logging.getLogger(__name__)

type _Text = Annotated[str, StringConstraints(min_length=1, max_length=500)]


class ActionRequested(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    failure_id: UUID
    consumer_group: str
    action: Literal["REPLAY", "DISCARD"]
    by: _Text
    note: _Text


class FailureActions:
    """A handler for `EventConsumer`. `owned`: the consumer groups of this service; requests for others are skipped."""

    def __init__(self, engine: AsyncEngine, group: str, owned: Collection[str]) -> None:
        self._engine, self._group, self._owned = engine, group, frozenset(owned)

    async def handle(self, event: Event) -> None:
        if event.event_type != REQUESTED:
            raise PermanentError(f"Not {REQUESTED}")
        try:
            request = ActionRequested.model_validate(event.data)
        except ValidationError as error:
            wrong = sorted({".".join(map(str, e["loc"])) for e in error.errors()})
            raise PermanentError(f"Wrong fields: {', '.join(wrong)}") from None
        if request.consumer_group not in self._owned:
            return
        chosen = table.c.id == request.failure_id
        with log_fields(failure_id=request.failure_id):
            async with self._engine.begin() as connection:
                if not await first_time(connection, self._group, event):
                    log.info("event_already_processed")
                    return
                row = (await connection.execute(select(table).where(chosen).with_for_update())).first()
                if row is None or row.consumer_group != request.consumer_group:
                    raise PermanentError("No such failed event")
                if request.action == "REPLAY" and row.status == "DEAD":
                    await change(connection, chosen, request.by, request.note, **REPLAYED)
                elif request.action == "DISCARD" and row.status in ("DEAD", "WAITING"):
                    await change(connection, chosen, request.by, request.note, **DISCARDED)
                else:
                    # Somebody was faster, for example with the command. Say how things stand, as the page is waiting.
                    again = update(table).where(chosen).values(updated_at=func.clock_timestamp()).returning(table)
                    await report(connection, (await connection.execute(again)).one())
                    log.info("failure_action_ignored", extra={"action": request.action, "status": row.status})
                    return
            log.info("failure_action_done", extra={"action": request.action})
