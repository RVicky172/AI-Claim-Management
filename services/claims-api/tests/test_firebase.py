"""Our use of Firebase's library: what we pass, what we read, and which errors become ours."""

from types import SimpleNamespace
from typing import Any, cast

import pytest
from firebase_admin import App, auth
from firebase_admin.exceptions import InvalidArgumentError, UnavailableError

from claims_api.auth import Role
from claims_api.errors import Problem
from claims_api.firebase import Directory, DirectoryUnavailable, EmailInUse, Person
from claims_api.rules import ClaimType
from claims_api.users import list_users

from .test_reviews import fits

APP = cast(App, object())


def record(uid: str = "u1", claims: dict[str, Any] | None = None, signed_in: int | None = 1797956101125) -> Any:
    metadata = SimpleNamespace(last_sign_in_timestamp=signed_in)
    return SimpleNamespace(uid=uid, email=f"{uid}@example.com", custom_claims=claims, user_metadata=metadata)


def answers(monkeypatch: pytest.MonkeyPatch, name: str, answer: Any) -> list[Any]:
    calls: list[Any] = []

    def function(*arguments: Any, app: App, **options: Any) -> Any:
        assert app is APP
        calls.append((arguments, options))
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(auth, name, function)
    return calls


@pytest.mark.parametrize(
    ("claims", "role", "types"),
    [
        (None, Role.CLAIMANT, set()),
        ({"role": "root", "claim_types": ["DENTAL"]}, Role.CLAIMANT, set()),
        ({"role": "adjudicator", "claim_types": ["DENTAL", "PET"]}, Role.ADJUDICATOR, {ClaimType.DENTAL}),
        ({"role": "admin"}, Role.ADMIN, set()),
    ],
)
def test_access_is_read_as_the_platform_reads_a_token(claims: Any, role: Role, types: set[ClaimType]) -> None:
    person = Person.of(record(claims=claims))
    assert (person.role, set(person.claim_types)) == (role, types)


async def test_the_list_has_50_per_page_and_goes_on(monkeypatch: pytest.MonkeyPatch) -> None:
    people = [record("u1", {"role": "admin"}), record("u2", signed_in=None)]
    calls = answers(monkeypatch, "list_users", SimpleNamespace(users=people, next_page_token="next"))
    page = await list_users(Directory(APP), "here")
    assert calls == [((), {"page_token": "here", "max_results": 50})]
    assert ([u.role for u in page.items], page.next_cursor) == ([Role.ADMIN, Role.CLAIMANT], "next")
    assert page.items[1].last_sign_in_at is None
    fits("UserPage", page.model_dump(mode="json"))
    answers(monkeypatch, "list_users", SimpleNamespace(users=[], next_page_token=""))
    assert (await list_users(Directory(APP), None)).next_cursor is None


async def test_a_wrong_cursor_is_the_callers_mistake(monkeypatch: pytest.MonkeyPatch) -> None:
    answers(monkeypatch, "list_users", InvalidArgumentError("x"))
    with pytest.raises(Problem) as caught:
        await list_users(Directory(APP), "wrong")
    assert caught.value.status == 422


async def test_errors_become_ours_without_private_text(monkeypatch: pytest.MonkeyPatch) -> None:
    directory = Directory(APP)
    answers(monkeypatch, "get_user", auth.UserNotFoundError("x"))
    assert await directory.find("u1") is None
    answers(monkeypatch, "get_user", UnavailableError("alex.sample@example.com"))
    with pytest.raises(DirectoryUnavailable) as caught:
        await directory.find("u1")
    assert str(caught.value) == "UnavailableError"
    answers(monkeypatch, "create_user", auth.EmailAlreadyExistsError("x", None, None))
    with pytest.raises(EmailInUse):
        await directory.create("u1", "a@example.com", "secret")
    answers(monkeypatch, "get_user_by_email", auth.UserNotFoundError("x"))
    assert not await directory.email_known("a@example.com")


async def test_setting_access_keeps_the_rest_of_the_token(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = answers(monkeypatch, "set_custom_user_claims", None)
    await Directory(APP).set_access("u1", Role.ADJUDICATOR, {ClaimType.OPTICAL, ClaimType.MEDICAL}, {"theme": "x"})
    await Directory(APP).set_access("u1", Role.CLAIMANT, [], {})
    assert [arguments[1] for arguments, _ in calls] == [
        {"theme": "x", "role": "adjudicator", "claim_types": ["MEDICAL", "OPTICAL"]},
        {"role": "claimant"},
    ]


async def test_emails_are_a_help_and_never_stop_a_page(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = answers(monkeypatch, "get_users", SimpleNamespace(users=[record("u1")]))
    assert await Directory(APP).emails({"u1", "x" * 129, ""}) == {"u1": "u1@example.com"}
    assert len(calls[0][0][0]) == 1
    assert await Directory(APP).emails(set()) == {}
    answers(monkeypatch, "get_users", UnavailableError("x"))
    assert await Directory(APP).emails({"u1"}) == {}
