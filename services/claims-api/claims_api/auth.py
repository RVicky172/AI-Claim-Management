"""Who is calling, and what they may do. See docs/shared/03-users-and-access.md.

Every route either asks for a permission with `Depends(allowed("..."))` or is marked `@public`. A test checks that.
Which claims somebody may touch is decided in the database queries.
"""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Any
from uuid import uuid4

import firebase_admin
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth

from claims_api.errors import Problem
from claims_api.rules import ClaimType


class Role(StrEnum):
    CLAIMANT = "claimant"
    ADJUDICATOR = "adjudicator"
    ADMIN = "admin"


EVERYONE = frozenset({"claim:read-own"})  # staff may have claims from before they became staff
PERMISSIONS: dict[Role, frozenset[str]] = {
    Role.CLAIMANT: EVERYONE | {"claim:create", "claim:submit-own"},
    Role.ADJUDICATOR: EVERYONE | {"review:read", "review:decide"},
    Role.ADMIN: EVERYONE | {"review:read", "user:read", "user:manage", "failure:read", "failure:replay"},
}


@dataclass(frozen=True)
class Caller:
    user_id: str
    role: Role
    claim_types: frozenset[ClaimType]

    @classmethod
    def from_token(cls, token: dict[str, Any]) -> "Caller":
        """Anything missing or unknown means less access, never more."""
        value = token.get("role")
        role = Role(value) if isinstance(value, str) and value in set(Role) else Role.CLAIMANT
        types = token.get("claim_types")
        known = {ClaimType(t) for t in types if t in list(ClaimType)} if isinstance(types, list) else set()
        return cls(token["uid"], role, frozenset(known) if role is Role.ADJUDICATOR else frozenset())

    def may(self, permission: str) -> bool:
        return permission in PERMISSIONS[self.role]

    @property
    def reviews(self) -> frozenset[ClaimType]:
        """The types of other people's submitted claims this person may see."""
        if not self.may("review:read"):
            return frozenset()
        return frozenset(ClaimType) if self.role is Role.ADMIN else self.claim_types


class TokenVerifier:
    """Checks Firebase ID tokens: signature, expiry, project and issuer.

    With FIREBASE_AUTH_EMULATOR_HOST set, the library checks neither signature nor expiry. `Settings` refuses that in
    the cloud.
    """

    def __init__(self, project: str, credential: Any = None) -> None:
        self._app = firebase_admin.initialize_app(credential, {"projectId": project}, name=uuid4().hex)

    async def verify(self, token: str) -> Caller:
        try:
            # In a thread, because now and then it downloads Google's public keys.
            content = await asyncio.to_thread(auth.verify_id_token, token, self._app, clock_skew_seconds=10)
        except (auth.InvalidIdTokenError, ValueError):
            raise unauthenticated() from None
        return Caller.from_token(content)


def unauthenticated() -> Problem:
    """The same answer for every reason, so that it helps nobody to guess."""
    return Problem(401, "UNAUTHENTICATED", "Sign in to continue", headers={"WWW-Authenticate": "Bearer"})


_bearer = HTTPBearer(auto_error=False, scheme_name="firebase")


async def caller(
    request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> Caller:
    if credentials is None:
        raise unauthenticated()
    verifier: TokenVerifier = request.app.state.verifier
    return await verifier.verify(credentials.credentials)


def allowed(permission: str) -> Callable[..., Awaitable[Caller]]:
    async def check(who: Annotated[Caller, Depends(caller)]) -> Caller:
        if not who.may(permission):
            raise Problem(403, "FORBIDDEN", "You do not have access to this")
        return who

    check.permission = permission  # type: ignore[attr-defined]
    return check


def public[F: Callable[..., Any]](route: F) -> F:
    route.is_public = True  # type: ignore[attr-defined]
    return route
