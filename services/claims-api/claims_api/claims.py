"""What the service does with claims."""

import hashlib
import re
from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from eventkit.events import Event
from eventkit.outbox import add_event
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StrictInt, StringConstraints
from sqlalchemy import Row
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from claims_api import database, rules
from claims_api.auth import Caller
from claims_api.errors import Problem, documents_missing, documents_wrong, invalid_field, not_found
from claims_api.rules import ClaimStatus, ClaimType, ContentType, StoredFile
from claims_api.storage import DocumentStorage

SUBMITTED = "claim.submitted.v1"


def printable(value: str) -> str:
    if any(ord(c) < 32 and c not in "\n\t" for c in value):  # PostgreSQL cannot store some of them
        raise ValueError("Must not contain control characters")
    return value


def _iso_date(value: Any) -> Any:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value, re.ASCII):
        raise ValueError("Must be a date like 2026-12-31")
    return value


def _not_future(value: date) -> date:
    if rules.is_future(value, datetime.now(UTC)):
        raise ValueError("Must not be in the future")
    return value


class NewDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: Annotated[str, StringConstraints(min_length=1, max_length=rules.FILENAME_MAX), AfterValidator(printable)]
    content_type: ContentType
    size_bytes: Annotated[StrictInt, Field(ge=1, le=rules.FILE_BYTES_MAX)]


def _total_size(files: list[NewDocument]) -> list[NewDocument]:
    if sum(file.size_bytes for file in files) > rules.TOTAL_BYTES_MAX:
        raise ValueError("All files together must not exceed 10 MiB")
    return files


ProviderName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=rules.PROVIDER_NAME[0], max_length=rules.PROVIDER_NAME[1]),
    AfterValidator(printable),
]


class NewClaim(BaseModel):
    """What the claimant sends. All wrong fields are reported at once."""

    model_config = ConfigDict(extra="forbid")

    claim_type: ClaimType
    provider_name: ProviderName
    service_date: Annotated[date, BeforeValidator(_iso_date), AfterValidator(_not_future)]
    amount_cents: Annotated[StrictInt, Field(ge=1, le=rules.AMOUNT_CENTS_MAX)]
    description: Annotated[str, Field(max_length=rules.DESCRIPTION_MAX), AfterValidator(printable)] = ""
    documents: Annotated[
        list[NewDocument], Field(min_length=1, max_length=rules.DOCUMENTS_MAX), AfterValidator(_total_size)
    ]


class Document(BaseModel):
    document_id: UUID
    filename: str
    content_type: ContentType
    size_bytes: int


class HistoryEntry(BaseModel):
    status: ClaimStatus
    at: datetime
    by: Literal["CLAIMANT", "SYSTEM", "STAFF"]  # never which person


_left_out_if_empty: Any = Field(exclude_if=lambda value: value is None)


class Decision(BaseModel):
    """The outcome as the claimant sees it. The AI report has no place here, or anywhere a claimant can reach."""

    approved_amount_cents: int
    reason_codes: list[str]
    summary: str
    decided_by: Literal["SYSTEM", "ADJUDICATOR"]
    decided_at: datetime


def decision_for_claimant(stored: dict[str, Any] | None) -> Decision | None:
    """From claims.decision, which keeps every reason code: the claimant never sees the suspicion."""
    if stored is None:
        return None
    return decision_for_staff({**stored, "reason_codes": rules.for_claimant(stored["reason_codes"])})


def decision_for_staff(stored: dict[str, Any] | None) -> Decision | None:
    """Every reason code; without the internal IDs (adjudication_id, review_id)."""
    if stored is None:
        return None
    return Decision(
        approved_amount_cents=stored["approved_amount_cents"],
        reason_codes=stored["reason_codes"],
        summary=stored["summary"],
        decided_by=stored["decided_by"],
        decided_at=stored["decided_at"],
    )


class Claim(BaseModel):
    """What the claimant sees."""

    claim_id: UUID
    status: ClaimStatus
    claim_type: ClaimType
    provider_name: str
    service_date: date
    amount_cents: int
    currency: str
    description: str | None = _left_out_if_empty
    created_at: datetime
    submitted_at: datetime | None = _left_out_if_empty
    decision: Decision | None = _left_out_if_empty
    documents: list[Document]
    history: list[HistoryEntry]


class ClaimPage(BaseModel):
    items: list[Claim]
    next_cursor: str | None


class DownloadUrl(BaseModel):
    """Whoever has the address can open the document: never log it."""

    url: str
    expires_at: datetime


async def create_claim(
    engine: AsyncEngine, caller: Caller, key: UUID, new: NewClaim, now: datetime
) -> tuple[Claim, bool]:
    """Save a draft. The same key and content again returns the first claim, and False for "is new"."""
    claim_id = uuid4()
    request_hash = hashlib.sha256(new.model_dump_json().encode()).hexdigest()
    async with engine.begin() as connection:
        is_new = await database.insert_claim(
            connection,
            {
                **new.model_dump(exclude={"documents", "description"}),
                "id": claim_id,
                "claimant_id": caller.user_id,
                "currency": "USD",
                "description": new.description or None,
                "status": ClaimStatus.DRAFT,
                "idempotency_key": key,
                "request_hash": request_hash,
                "created_at": now,
            },
        )
        if is_new:
            await database.insert_documents(connection, claim_id, [d.model_dump() for d in new.documents])
            await database.add_history(connection, claim_id, ClaimStatus.DRAFT, caller.user_id, now)
        else:
            claim_id, first_hash = await database.find_by_key(connection, caller.user_id, key)
            if first_hash != request_hash:
                raise Problem(409, "IDEMPOTENCY_KEY_REUSED", "This key was already used for a different claim")
        return await _load(connection, caller, claim_id), is_new


async def read_own_claim(engine: AsyncEngine, caller: Caller, claim_id: UUID) -> Claim:
    async with engine.connect() as connection:
        return await _load(connection, caller, claim_id)


async def read_own_draft(engine: AsyncEngine, caller: Caller, claim_id: UUID) -> Claim:
    claim = await read_own_claim(engine, caller, claim_id)
    if claim.status is not ClaimStatus.DRAFT:
        raise Problem(409, "CLAIM_NOT_DRAFT", "This claim was already submitted")
    return claim


async def submit_claim(
    engine: AsyncEngine, storage: DocumentStorage, caller: Caller, claim_id: UUID, now: datetime
) -> Claim:
    """Check the files, then save the new status and the event together. Safe to repeat."""
    claim = await read_own_claim(engine, caller, claim_id)
    if claim.status is not ClaimStatus.DRAFT:
        return claim
    stored = await storage.look_at(claim_id, claim.documents)  # no database connection is held here
    _check_files(claim.documents, stored)
    async with engine.begin() as connection:
        if await database.mark_submitted(connection, claim_id, now):  # of several requests at once, one gets here
            await database.save_generations(connection, {key: file.generation for key, file in stored.items()})
            await database.add_history(connection, claim_id, ClaimStatus.SUBMITTED, caller.user_id, now)
            event = _submitted_event(claim, caller, stored, storage, now)
            await add_event(connection, SUBMITTED, str(claim_id), event)
        return await _load(connection, caller, claim_id)


def _check_files(files: list[Document], stored: dict[UUID, StoredFile]) -> None:
    """Documents are named by place, like wrong fields when a claim is created."""
    missing = [i for i, f in enumerate(files) if f.document_id not in stored]
    if missing:
        raise documents_missing([{"field": f"documents.{i}", "message": "Not uploaded yet"} for i in missing])
    wrong = [
        i for i, f in enumerate(files) if not rules.is_as_declared(f.content_type, f.size_bytes, stored[f.document_id])
    ]
    if wrong:
        message = "Size or content does not match the declared type"
        raise documents_wrong([{"field": f"documents.{i}", "message": message} for i in wrong])


def _submitted_event(
    claim: Claim, caller: Caller, stored: dict[UUID, StoredFile], storage: DocumentStorage, now: datetime
) -> Event:
    """Only what adjudication needs: no description and no file names."""
    data = {
        "claim_id": str(claim.claim_id),
        "claimant_id": caller.user_id,
        "claim_type": claim.claim_type.value,
        "provider_name": claim.provider_name,
        "service_date": claim.service_date.isoformat(),
        "amount_cents": claim.amount_cents,
        "currency": claim.currency,
        "submitted_at": now.isoformat(),
        "documents": [
            {
                "document_id": str(f.document_id),
                "uri": storage.address(rules.object_name(claim.claim_id, f.document_id)),
                "generation": str(stored[f.document_id].generation),  # text, because it is too large for JavaScript
                "content_type": f.content_type.value,
                "size_bytes": f.size_bytes,
            }
            for f in claim.documents
        ],
    }
    return Event(event_id=uuid4(), event_type=SUBMITTED, occurred_at=now, data=data)


async def list_claims(engine: AsyncEngine, caller: Caller, limit: int, cursor: str | None) -> ClaimPage:
    after = read_cursor(cursor) if cursor is not None else None
    async with engine.connect() as connection:
        rows = await database.list_own_claims(connection, caller.user_id, limit + 1, after)  # is there another page?
        items = await _complete(connection, rows[:limit])
    last = items[-1] if len(rows) > limit else None
    return ClaimPage(items=items, next_cursor=make_cursor(last.created_at, last.claim_id) if last else None)


def make_cursor(created_at: datetime, claim_id: UUID) -> str:
    """The place of one claim in a list: its time and ID. Not secret: it only names a claim the caller may see."""
    return urlsafe_b64encode(f"{created_at.astimezone(UTC).isoformat()} {claim_id}".encode()).decode()


def read_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        time, claim_id = urlsafe_b64decode(cursor).decode().split(" ")
        place = datetime.fromisoformat(time).astimezone(UTC), UUID(claim_id)
        if make_cursor(*place) == cursor:
            return place
    except (ValueError, OverflowError):
        pass
    raise invalid_field("cursor", "Use next_cursor from the previous page")


async def open_document(
    engine: AsyncEngine, storage: DocumentStorage, caller: Caller, claim_id: UUID, document_id: UUID
) -> DownloadUrl:
    async with engine.connect() as connection:
        reviews = None if caller.may("claim:read-own") else caller.reviews
        file = await database.find_document(connection, caller.user_id, reviews, claim_id, document_id)
    if file is None:
        raise not_found()
    if file.status == ClaimStatus.DRAFT or file.generation is None:  # nobody has checked this file yet
        raise Problem(409, "CLAIM_NOT_SUBMITTED", "Documents can be opened after the claim is submitted")
    url, expires_at = await storage.sign_download(file.object_name, file.generation, file.filename)
    return DownloadUrl(url=url, expires_at=expires_at)


async def _load(connection: AsyncConnection, caller: Caller, claim_id: UUID) -> Claim:
    row = await database.find_own_claim(connection, caller.user_id, claim_id)
    if row is None:
        raise not_found()
    return (await _complete(connection, [row]))[0]


async def _complete(connection: AsyncConnection, rows: list[Row[Any]]) -> list[Claim]:
    """Add documents and history. The same for one claim and for a page of them."""
    files, history = await database.find_details(connection, [row.id for row in rows])
    return [
        Claim(
            **claim_fields(row, files[row.id]),
            decision=decision_for_claimant(row.decision),
            history=claimant_history(row, history[row.id]),
        )
        for row in rows
    ]


def claim_fields(row: Row[Any], files: list[Row[Any]]) -> dict[str, Any]:
    """What claimant and staff see alike: the claim's own fields and its documents."""
    return {
        "claim_id": row.id,
        "status": row.status,
        "claim_type": row.claim_type,
        "provider_name": row.provider_name,
        "service_date": row.service_date,
        "amount_cents": row.amount_cents,
        "currency": row.currency,
        "description": row.description,
        "created_at": row.created_at,
        "submitted_at": row.submitted_at,
        "documents": [
            Document(document_id=f.id, filename=f.filename, content_type=f.content_type, size_bytes=f.size_bytes)
            for f in files
        ],
    }


def claimant_history(row: Row[Any], history: list[Row[Any]]) -> list[HistoryEntry]:
    return [HistoryEntry(status=h.status, at=h.at, by=rules.history_by(h.actor, row.claimant_id)) for h in history]
