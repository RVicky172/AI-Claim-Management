"""The people who can sign in, kept by Firebase Authentication. The only file that reads or changes them (044)."""

import asyncio
from collections.abc import Callable, Collection
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from firebase_admin import App, auth
from firebase_admin.exceptions import FirebaseError, InvalidArgumentError
from google.auth.exceptions import GoogleAuthError

from claims_api.auth import Caller, Role
from claims_api.errors import invalid_field
from claims_api.rules import ClaimType

PAGE = 50


class DirectoryUnavailable(Exception):
    """Firebase did not answer, or refused. It is not known whether a change was made."""


class EmailInUse(Exception):
    pass


@dataclass(frozen=True)
class Person:
    user_id: str
    email: str | None
    role: Role
    claim_types: frozenset[ClaimType]
    last_sign_in_at: datetime | None
    other_claims: dict[str, Any]  # anything else in the token; kept when the access changes

    @classmethod
    def of(cls, record: Any) -> "Person":
        claims = dict(record.custom_claims or {})
        # Read exactly as from a token, so that the page shows what the platform will do.
        who = Caller.from_token({**claims, "uid": record.uid})
        milliseconds = record.user_metadata.last_sign_in_timestamp if record.user_metadata else None
        return cls(
            record.uid,
            record.email,
            who.role,
            who.claim_types,
            datetime.fromtimestamp(milliseconds / 1000, UTC) if milliseconds else None,
            {name: value for name, value in claims.items() if name not in ("role", "claim_types")},
        )


class Directory:
    def __init__(self, app: App) -> None:
        self._app = app

    async def page(self, cursor: str | None) -> tuple[list[Person], str | None]:
        try:
            page = await self._call(auth.list_users, page_token=cursor, max_results=PAGE)
        except (InvalidArgumentError, ValueError):
            raise invalid_field("cursor", "Use next_cursor from the previous page") from None
        return [Person.of(user) for user in page.users], page.next_page_token or None

    async def find(self, user_id: str) -> Person | None:
        with suppress(auth.UserNotFoundError, ValueError):  # ValueError: cannot be a user ID
            return Person.of(await self._call(auth.get_user, user_id))
        return None

    async def email_known(self, email: str) -> bool:
        with suppress(auth.UserNotFoundError):
            await self._call(auth.get_user_by_email, email)
            return True
        return False

    async def emails(self, user_ids: Collection[str]) -> dict[str, str]:
        """Emails of those who exist. Nothing if Firebase does not answer: a page without names is better than none."""
        chosen = [auth.UidIdentifier(user_id) for user_id in sorted(user_ids) if 0 < len(user_id) <= 128][:100]
        if not chosen:
            return {}
        with suppress(DirectoryUnavailable):
            found = await self._call(auth.get_users, chosen)
            return {user.uid: user.email for user in found.users if user.email}
        return {}

    async def create(self, user_id: str, email: str, password: str) -> None:
        try:
            await self._call(auth.create_user, uid=user_id, email=email, password=password)
        except auth.EmailAlreadyExistsError:
            raise EmailInUse from None

    async def set_access(self, person_id: str, role: Role, types: Collection[ClaimType], other: dict[str, Any]) -> None:
        claims: dict[str, Any] = {**other, "role": str(role)}
        if types:
            claims["claim_types"] = [str(t) for t in ClaimType if t in types]
        await self._call(auth.set_custom_user_claims, person_id, claims)

    async def end_sessions(self, user_id: str) -> None:
        await self._call(auth.revoke_refresh_tokens, user_id)

    async def _call(self, function: Callable[..., Any], *arguments: Any, **options: Any) -> Any:
        try:
            return await asyncio.to_thread(function, *arguments, app=self._app, **options)
        except (auth.UserNotFoundError, auth.EmailAlreadyExistsError, InvalidArgumentError):
            raise
        except (FirebaseError, GoogleAuthError, OSError) as error:
            raise DirectoryUnavailable(type(error).__name__) from None  # its text could hold an email address
