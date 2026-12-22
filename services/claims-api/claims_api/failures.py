"""Failed events of every service, for the admin page (044).

The services report with failed-event.changed.v1; claims-worker saves the newest state here. What an admin asks for goes
back as failed-event.action-requested.v1. See docs/shared/04-failure-handling.md 8.4.
"""

import logging
from collections.abc import Iterable
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from eventkit.events import Event, PermanentError
from eventkit.failure_actions import REQUESTED
from eventkit.failures import CHANGED
from eventkit.logs import log_fields
from eventkit.outbox import add_event
from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, StringConstraints, ValidationError
from sqlalchemy import Row, and_, insert, or_, select, update
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from sqlalchemy.sql.elements import ColumnElement

from claims_api.auth import Caller
from claims_api.claims import make_cursor, printable, read_cursor
from claims_api.database import failure_history, failure_reports
from claims_api.errors import Problem, not_found

log = logging.getLogger(__name__)
_reports = failure_reports.c

type Service = Literal["claims-worker", "adjudicator", "data-uploader"]
type State = Literal["OPEN", "REPLAYED", "SOLVED", "DISCARDED"]
type Action = Literal["REPLAY", "DISCARD"]

# Which service reads with which consumer group. tests/repo compares this with the code of the services.
GROUPS: dict[Service, tuple[str, ...]] = {
    "claims-worker": ("claims-results", "claims-worker-actions"),
    "adjudicator": ("adjudicator", "ai-results", "ai-feedback", "adjudicator-actions"),
    "data-uploader": ("data-uploader", "data-uploader-actions"),
}
_SERVICE = {group: service for service, groups in GROUPS.items() for group in groups}


# Saving what the services report


class _Error(BaseModel):
    type: str
    message: str


class Changed(BaseModel):
    """The data of failed-event.changed.v1."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    failure_id: UUID
    consumer_group: str
    source_topic: str
    key: str | None
    status: Literal["WAITING", "DEAD", "RESOLVED", "DISCARDED"]
    error: _Error
    attempts: int
    first_failed_at: AwareDatetime
    changed_at: AwareDatetime
    next_attempt_at: AwareDatetime | None
    handled_by: str | None
    note: str | None

    def claim_id(self) -> UUID | None:
        """Every event about a claim has the claim ID as its key. A broken one may have anything."""
        if self.source_topic.startswith("claim.") and self.key:
            try:
                return UUID(self.key)
            except ValueError:
                pass
        return None


class FailureReports:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def handle(self, event: Event) -> None:
        """For eventkit's consumer. Each report is complete, so repeated and overtaken ones are simply left out."""
        if event.event_type != CHANGED:
            raise PermanentError(f"Not {CHANGED}")
        try:
            new = Changed.model_validate(event.data)
        except ValidationError as error:
            wrong = sorted({".".join(map(str, e["loc"])) for e in error.errors()})
            raise PermanentError(f"Wrong fields: {', '.join(wrong)}") from None
        chosen = _reports.id == new.failure_id
        values = {
            "consumer_group": new.consumer_group,
            "source_topic": new.source_topic,
            "claim_id": new.claim_id(),
            "status": new.status,
            "error_type": new.error.type,
            "error_message": new.error.message,
            "attempts": new.attempts,
            "failed_at": new.first_failed_at,
            "changed_at": new.changed_at,
            "next_attempt_at": new.next_attempt_at,
            "requested_action": None,  # whatever was asked for has been answered
        }
        with log_fields(failure_id=new.failure_id):
            async with self._engine.begin() as connection:
                before = (await connection.execute(select(failure_reports).where(chosen).with_for_update())).first()
                if before is None:
                    await connection.execute(insert(failure_reports).values(id=new.failure_id, **values))
                elif before.changed_at < new.changed_at:
                    await connection.execute(update(failure_reports).where(chosen).values(**values))
                else:
                    log.info("failure_report_outdated")
                    return
                if what := _what_happened(before, new):
                    person = what in ("REPLAYED", "DISCARDED")
                    await _add_history(
                        connection,
                        new.failure_id,
                        what,
                        new.changed_at,
                        by=new.handled_by if person else None,
                        note=new.note if person else None,
                        error_type=new.error.type if what in ("FAILED", "TRIED_AGAIN") else None,
                    )
            log.info("failure_report_saved", extra={"status": new.status})


def _what_happened(before: Row[Any] | None, new: Changed) -> str | None:
    if before is not None and (before.status, before.attempts) == (new.status, new.attempts):
        return None  # the answer to a request that came too late
    match new.status:
        case "DEAD":
            return "FAILED"
        case "RESOLVED":
            return "SOLVED"
        case "DISCARDED":
            return "DISCARDED"
        case "WAITING":
            return "TRIED_AGAIN" if before is not None and new.attempts > before.attempts else "REPLAYED"


async def _add_history(
    connection: AsyncConnection,
    failure_id: UUID,
    event: str,
    at: datetime,
    *,
    by: str | None = None,
    note: str | None = None,
    error_type: str | None = None,
) -> None:
    await connection.execute(
        insert(failure_history).values(
            failure_id=failure_id, event=event, at=at, by=by, note=note, error_type=error_type
        )
    )


# The admin page


class Failure(BaseModel):
    failure_id: UUID
    service: str
    source_topic: str
    claim_id: UUID | None
    state: State
    requested: Action | None
    error_type: str
    attempts: int
    failed_at: datetime
    changed_at: datetime


class FailurePage(BaseModel):
    items: list[Failure]
    next_cursor: str | None


class HistoryEntry(BaseModel):
    event: str
    at: datetime
    by: str | None
    note: str | None
    error_type: str | None


class FailureDetails(Failure):
    error_message: str
    next_attempt_at: datetime | None
    history: list[HistoryEntry]

    def people(self) -> set[str]:
        return {entry.by for entry in self.history if entry.by}

    def with_names(self, names: dict[str, str]) -> "FailureDetails":
        history = [h.model_copy(update={"by": names.get(h.by, h.by) if h.by else None}) for h in self.history]
        return self.model_copy(update={"history": history})


class FailureAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Action
    note: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500), AfterValidator(printable)
    ]


def _state(row: Row[Any]) -> State:
    match row.status:
        case "RESOLVED":
            return "SOLVED"
        case "DISCARDED":
            return "DISCARDED"
        case "DEAD" if row.requested_action != "REPLAY":
            return "OPEN"
        case _:
            return "REPLAYED"


def _in_state(state: State) -> ColumnElement[bool]:
    """The same as `_state`, for the database."""
    replay_requested = _reports.requested_action.is_not_distinct_from("REPLAY")
    match state:
        case "OPEN":
            return and_(_reports.status == "DEAD", ~replay_requested)
        case "REPLAYED":
            return or_(_reports.status == "WAITING", and_(_reports.status == "DEAD", replay_requested))
        case "SOLVED":
            return _reports.status == "RESOLVED"
        case "DISCARDED":
            return _reports.status == "DISCARDED"


def _fields(row: Row[Any]) -> dict[str, Any]:
    return {
        "failure_id": row.id,
        "service": _SERVICE.get(row.consumer_group, row.consumer_group),
        "source_topic": row.source_topic,
        "claim_id": row.claim_id,
        "state": _state(row),
        "requested": row.requested_action,
        "error_type": row.error_type,
        "attempts": row.attempts,
        "failed_at": row.failed_at,
        "changed_at": row.changed_at,
    }


async def list_failures(
    engine: AsyncEngine,
    service: Service | None,
    state: State | None,
    claim_id: UUID | None,
    limit: int,
    cursor: str | None,
) -> FailurePage:
    """Newest first. ix_failure_reports_list has the same order."""
    query = select(failure_reports)
    if service:
        query = query.where(_reports.consumer_group.in_(GROUPS[service]))
    if state:
        query = query.where(_in_state(state))
    if claim_id:
        query = query.where(_reports.claim_id == claim_id)
    if cursor is not None:
        time, last_id = read_cursor(cursor)
        query = query.where(_reports.failed_at <= time, or_(_reports.failed_at < time, _reports.id > last_id))
    query = query.order_by(_reports.failed_at.desc(), _reports.id).limit(limit + 1)
    async with engine.connect() as connection:
        rows = (await connection.execute(query)).all()
    last = rows[limit - 1] if len(rows) > limit else None
    return FailurePage(
        items=[Failure(**_fields(row)) for row in rows[:limit]],
        next_cursor=make_cursor(last.failed_at, last.id) if last else None,
    )


async def read_failure(engine: AsyncEngine, failure_id: UUID) -> FailureDetails:
    async with engine.connect() as connection:
        return await _read(connection, failure_id)


async def _read(connection: AsyncConnection, failure_id: UUID) -> FailureDetails:
    row = (await connection.execute(select(failure_reports).where(_reports.id == failure_id))).first()
    if row is None:
        raise not_found()
    query = select(failure_history).where(failure_history.c.failure_id == failure_id).order_by(failure_history.c.id)
    history: Iterable[Row[Any]] = await connection.execute(query)
    return FailureDetails(
        **_fields(row),
        error_message=row.error_message,
        next_attempt_at=row.next_attempt_at,
        history=[HistoryEntry(event=h.event, at=h.at, by=h.by, note=h.note, error_type=h.error_type) for h in history],
    )


async def request_action(
    engine: AsyncEngine, caller: Caller, failure_id: UUID, wanted: FailureAction, now: datetime
) -> FailureDetails:
    """Note the request and send it, in one transaction. The service that failed does the work."""
    async with engine.begin() as connection:
        chosen = _reports.id == failure_id
        row = (await connection.execute(select(failure_reports).where(chosen).with_for_update())).first()
        if row is None:
            raise not_found()
        if row.status != "DEAD" or row.requested_action is not None:
            raise Problem(409, "NOT_OPEN", "This event is no longer open")
        await connection.execute(update(failure_reports).where(chosen).values(requested_action=wanted.action))
        await _add_history(
            connection, failure_id, f"{wanted.action}_REQUESTED", now, by=caller.user_id, note=wanted.note
        )
        data = {
            "failure_id": str(failure_id),
            "consumer_group": row.consumer_group,
            "action": wanted.action,
            "by": caller.user_id,
            "note": wanted.note,
        }
        await add_event(connection, REQUESTED, str(failure_id), Event.new(REQUESTED, data))
        details = await _read(connection, failure_id)
    log.info("failure_action_requested", extra={"failure_id": str(failure_id), "action": wanted.action})
    return details
