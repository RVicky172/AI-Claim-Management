"""HTTP: check the request, call claims.py, return the answer."""

import asyncio
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy import text

from claims_api import claims, failures, reviews, users
from claims_api.auth import Caller, allowed, public
from claims_api.claims import Claim, ClaimPage, DownloadUrl, NewClaim
from claims_api.errors import database_unavailable
from claims_api.failures import FailureAction, FailureDetails, FailurePage, Service, State
from claims_api.reviews import ReviewClaim, ReviewClaimPage, ReviewDecision, StaffStatus
from claims_api.rules import ClaimStatus
from claims_api.storage import DocumentStorage, Upload
from claims_api.users import AccessChange, UserCreate, UserCreated, UserDetails, UserPage

router = APIRouter()


class Uploads(BaseModel):
    uploads: list[Upload]


class ClaimCreated(Uploads):
    claim: Claim


@router.post("/v1/claims", operation_id="createClaim", tags=["claims"], status_code=201)
async def create_claim(
    request: Request,
    response: Response,
    new: NewClaim,
    key: Annotated[UUID, Header(alias="Idempotency-Key")],
    caller: Annotated[Caller, Depends(allowed("claim:create"))],
) -> ClaimCreated:
    claim, is_new = await claims.create_claim(request.app.state.engine, caller, key, new, datetime.now(UTC))
    request.scope["claim_id"] = str(claim.claim_id)
    response.headers["Location"] = f"/v1/claims/{claim.claim_id}"
    # The draft is saved and its database connection given back. If storage fails now, a repeated request goes on here.
    uploads: list[Upload] = []
    if claim.status is ClaimStatus.DRAFT:
        storage: DocumentStorage = request.app.state.storage
        uploads = await storage.missing_uploads(claim.claim_id, claim.documents, is_new=is_new)
    return ClaimCreated(claim=claim, uploads=uploads)


@router.get("/v1/claims", operation_id="listClaims", tags=["claims"])
async def list_claims(
    request: Request,
    caller: Annotated[Caller, Depends(allowed("claim:read-own"))],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: str | None = None,
) -> ClaimPage:
    return await claims.list_claims(request.app.state.engine, caller, limit, cursor)


@router.get("/v1/claims/{claim_id}", operation_id="getClaim", tags=["claims"])
async def get_claim(
    request: Request, claim_id: UUID, caller: Annotated[Caller, Depends(allowed("claim:read-own"))]
) -> Claim:
    request.scope["claim_id"] = str(claim_id)
    return await claims.read_own_claim(request.app.state.engine, caller, claim_id)


@router.post("/v1/claims/{claim_id}/upload-urls", operation_id="renewUploadUrls", tags=["claims"])
async def renew_upload_urls(
    request: Request, claim_id: UUID, caller: Annotated[Caller, Depends(allowed("claim:create"))]
) -> Uploads:
    request.scope["claim_id"] = str(claim_id)
    claim = await claims.read_own_draft(request.app.state.engine, caller, claim_id)
    storage: DocumentStorage = request.app.state.storage
    return Uploads(uploads=await storage.missing_uploads(claim_id, claim.documents))


@router.post(
    "/v1/claims/{claim_id}/submit",
    operation_id="submitClaim",
    tags=["claims"],
    status_code=202,
)
async def submit_claim(
    request: Request, claim_id: UUID, caller: Annotated[Caller, Depends(allowed("claim:submit-own"))]
) -> Claim:
    request.scope["claim_id"] = str(claim_id)
    state = request.app.state
    return await claims.submit_claim(state.engine, state.storage, caller, claim_id, datetime.now(UTC))


@router.get(
    "/v1/claims/{claim_id}/documents/{document_id}/download-url", operation_id="getDownloadUrl", tags=["claims"]
)
async def get_download_url(
    request: Request, claim_id: UUID, document_id: UUID, caller: Annotated[Caller, Depends(allowed("document:open"))]
) -> DownloadUrl:
    """Claimants open documents of their own claims, staff those of submitted claims of the types they review."""
    request.scope["claim_id"] = str(claim_id)
    state = request.app.state
    return await claims.open_document(state.engine, state.storage, caller, claim_id, document_id)


@router.get("/v1/reviews/claims", operation_id="listReviewClaims", tags=["reviews"])
async def list_review_claims(
    request: Request,
    caller: Annotated[Caller, Depends(allowed("review:read"))],
    status: StaffStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: str | None = None,
) -> ReviewClaimPage:
    return await reviews.list_for_staff(request.app.state.engine, caller, status, limit, cursor)


@router.get("/v1/reviews/claims/{claim_id}", operation_id="getReviewClaim", tags=["reviews"])
async def get_review_claim(
    request: Request, claim_id: UUID, caller: Annotated[Caller, Depends(allowed("review:read"))]
) -> ReviewClaim:
    request.scope["claim_id"] = str(claim_id)
    claim = await reviews.read_for_staff(request.app.state.engine, caller, claim_id)
    return await reviews.with_names(claim, caller, request.app.state.directory)


@router.post("/v1/reviews/claims/{claim_id}/decision", operation_id="reviewClaim", tags=["reviews"])
async def review_claim(
    request: Request,
    claim_id: UUID,
    decision: ReviewDecision,
    caller: Annotated[Caller, Depends(allowed("review:decide"))],
) -> ReviewClaim:
    request.scope["claim_id"] = str(claim_id)
    claim = await reviews.decide(request.app.state.engine, caller, claim_id, decision, datetime.now(UTC))
    return await reviews.with_names(claim, caller, request.app.state.directory)


@router.get("/v1/admin/users", operation_id="listUsers", tags=["admin"])
async def list_users(
    request: Request, caller: Annotated[Caller, Depends(allowed("user:read"))], cursor: str | None = None
) -> UserPage:
    return await users.list_users(request.app.state.directory, cursor)


@router.post("/v1/admin/users", operation_id="createUser", tags=["admin"], status_code=201)
async def create_user(
    request: Request,
    response: Response,
    wanted: UserCreate,
    caller: Annotated[Caller, Depends(allowed("user:manage"))],
) -> UserCreated:
    response.headers["Cache-Control"] = "no-store"  # the answer holds the first password
    state = request.app.state
    return await users.create_user(state.engine, state.directory, caller, wanted, _now)


@router.get("/v1/admin/users/{user_id}", operation_id="getUser", tags=["admin"])
async def get_user(
    request: Request, user_id: str, caller: Annotated[Caller, Depends(allowed("user:read"))]
) -> UserDetails:
    return await users.read_user(request.app.state.engine, request.app.state.directory, caller, user_id)


@router.post("/v1/admin/users/{user_id}/access", operation_id="changeAccess", tags=["admin"])
async def change_access(
    request: Request, user_id: str, change: AccessChange, caller: Annotated[Caller, Depends(allowed("user:manage"))]
) -> UserDetails:
    state = request.app.state
    return await users.change_access(state.engine, state.directory, caller, user_id, change, _now)


@router.get("/v1/admin/failures", operation_id="listFailures", tags=["admin"])
async def list_failures(
    request: Request,
    caller: Annotated[Caller, Depends(allowed("failure:read"))],
    service: Service | None = None,
    state: State | None = None,
    claim_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: str | None = None,
) -> FailurePage:
    return await failures.list_failures(request.app.state.engine, service, state, claim_id, limit, cursor)


@router.get("/v1/admin/failures/{failure_id}", operation_id="getFailure", tags=["admin"])
async def get_failure(
    request: Request, failure_id: UUID, caller: Annotated[Caller, Depends(allowed("failure:read"))]
) -> FailureDetails:
    failure = await failures.read_failure(request.app.state.engine, failure_id)
    return failure.with_names(await request.app.state.directory.emails(failure.people()))


@router.post(
    "/v1/admin/failures/{failure_id}/actions", operation_id="requestFailureAction", tags=["admin"], status_code=202
)
async def request_failure_action(
    request: Request,
    failure_id: UUID,
    wanted: FailureAction,
    caller: Annotated[Caller, Depends(allowed("failure:replay"))],
) -> FailureDetails:
    failure = await failures.request_action(request.app.state.engine, caller, failure_id, wanted, _now())
    return failure.with_names(await request.app.state.directory.emails(failure.people()))


def _now() -> datetime:
    return datetime.now(UTC)


@router.get("/health/live", operation_id="live", tags=["operations"])
@public
async def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready", operation_id="ready", tags=["operations"])
@public
async def ready(request: Request) -> dict[str, str]:
    try:
        async with asyncio.timeout(2), request.app.state.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception:
        raise database_unavailable() from None
    return {"status": "ok"}
