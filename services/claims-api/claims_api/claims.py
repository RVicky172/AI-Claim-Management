"""What the service does with claims."""

import hashlib
import re
from datetime import UTC, date, datetime
from typing import Annotated, Any
from uuid import UUID, uuid4

from eventkit.events import Event
from eventkit.outbox import add_event
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StrictInt, StringConstraints
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from claims_api import database, rules
from claims_api.auth import Caller
from claims_api.errors import Problem, documents_missing, documents_wrong, not_found
from claims_api.rules import ClaimStatus, ClaimType, ContentType, StoredFile
from claims_api.storage import DocumentStorage

SUBMITTED = "claim.submitted.v1"


def _printable(value: str) -> str:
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

    filename: Annotated[str, StringConstraints(min_length=1, max_length=rules.FILENAME_MAX), AfterValidator(_printable)]
    content_type: ContentType
    size_bytes: Annotated[StrictInt, Field(ge=1, le=rules.FILE_BYTES_MAX)]


def _total_size(files: list[NewDocument]) -> list[NewDocument]:
    if sum(file.size_bytes for file in files) > rules.TOTAL_BYTES_MAX:
        raise ValueError("All files together must not exceed 10 MiB")
    return files


ProviderName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=rules.PROVIDER_NAME[0], max_length=rules.PROVIDER_NAME[1]),
    AfterValidator(_printable),
]


class NewClaim(BaseModel):
    """What the claimant sends. All wrong fields are reported at once."""

    model_config = ConfigDict(extra="forbid")

    claim_type: ClaimType
    provider_name: ProviderName
    service_date: Annotated[date, BeforeValidator(_iso_date), AfterValidator(_not_future)]
    amount_cents: Annotated[StrictInt, Field(ge=1, le=rules.AMOUNT_CENTS_MAX)]
    description: Annotated[str, Field(max_length=rules.DESCRIPTION_MAX), AfterValidator(_printable)] = ""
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


class Claim(BaseModel):
    """What the claimant sees."""

    claim_id: UUID
    status: ClaimStatus
    claim_type: ClaimType
    provider_name: str
    service_date: date
    amount_cents: int
    currency: str
    description: str | None
    created_at: datetime
    submitted_at: datetime | None
    documents: list[Document]
    history: list[HistoryEntry]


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


async def _load(connection: AsyncConnection, caller: Caller, claim_id: UUID) -> Claim:
    found = await database.find_own_claim(connection, caller.user_id, claim_id)
    if found is None:
        raise not_found()
    claim, files, history = found
    return Claim(
        claim_id=claim.id,
        status=claim.status,
        claim_type=claim.claim_type,
        provider_name=claim.provider_name,
        service_date=claim.service_date,
        amount_cents=claim.amount_cents,
        currency=claim.currency,
        description=claim.description,
        created_at=claim.created_at,
        submitted_at=claim.submitted_at,
        documents=[
            Document(document_id=f.id, filename=f.filename, content_type=f.content_type, size_bytes=f.size_bytes)
            for f in files
        ],
        history=[HistoryEntry(status=h.status, at=h.at) for h in history],
    )
