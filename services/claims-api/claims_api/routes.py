"""HTTP: check the request, call claims.py, return the answer."""

import asyncio
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy import text

from claims_api import claims, reviews
from claims_api.auth import Caller, allowed, public
from claims_api.claims import Claim, ClaimPage, DownloadUrl, NewClaim
from claims_api.errors import database_unavailable
from claims_api.reviews import ReviewClaim, ReviewClaimPage, ReviewDecision, StaffStatus
from claims_api.rules import ClaimStatus
from claims_api.storage import DocumentStorage, Upload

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
    request: Request, claim_id: UUID, document_id: UUID, caller: Annotated[Caller, Depends(allowed("claim:read-own"))]
) -> DownloadUrl:
    """For staff the query also allows submitted claims of the types they review."""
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
    return await reviews.read_for_staff(request.app.state.engine, caller, claim_id)


@router.post("/v1/reviews/claims/{claim_id}/decision", operation_id="reviewClaim", tags=["reviews"])
async def review_claim(
    request: Request,
    claim_id: UUID,
    decision: ReviewDecision,
    caller: Annotated[Caller, Depends(allowed("review:decide"))],
) -> ReviewClaim:
    request.scope["claim_id"] = str(claim_id)
    return await reviews.decide(request.app.state.engine, caller, claim_id, decision, datetime.now(UTC))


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
