"""HTTP: check the request, call claims.py, return the answer."""

import asyncio
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response
from pydantic import BaseModel
from sqlalchemy import text

from claims_api import claims
from claims_api.auth import Caller, allowed, public
from claims_api.claims import Claim, NewClaim
from claims_api.errors import database_unavailable

router = APIRouter()


class ClaimCreated(BaseModel):
    claim: Claim
    uploads: list[dict[str, Any]]  # empty until feature 011


@router.post(
    "/v1/claims", operation_id="createClaim", tags=["claims"], status_code=201, response_model_exclude_none=True
)
async def create_claim(
    request: Request,
    response: Response,
    new: NewClaim,
    key: Annotated[UUID, Header(alias="Idempotency-Key")],
    caller: Annotated[Caller, Depends(allowed("claim:create"))],
) -> ClaimCreated:
    claim = await claims.create_claim(request.app.state.engine, caller, key, new, datetime.now(UTC))
    request.scope["claim_id"] = str(claim.claim_id)
    response.headers["Location"] = f"/v1/claims/{claim.claim_id}"
    return ClaimCreated(claim=claim, uploads=[])


@router.get("/v1/claims/{claim_id}", operation_id="getClaim", tags=["claims"], response_model_exclude_none=True)
async def get_claim(
    request: Request, claim_id: UUID, caller: Annotated[Caller, Depends(allowed("claim:read-own"))]
) -> Claim:
    request.scope["claim_id"] = str(claim_id)
    return await claims.read_own_claim(request.app.state.engine, caller, claim_id)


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
