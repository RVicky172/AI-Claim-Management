"""Roles, permissions, and that no endpoint is forgotten."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast

import pytest
from fastapi import APIRouter, FastAPI, Request
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from fastapi.security import HTTPAuthorizationCredentials

from claims_api.auth import PERMISSIONS, Caller, Role, allowed, caller, public
from claims_api.errors import Problem
from claims_api.routes import router
from claims_api.rules import ClaimType
from claims_api.settings import Settings

from . import LOCAL
from .test_database import Engine

ENVIRONMENT = {
    "DATABASE_URL": "x",
    "GCP_PROJECT": "demo",
    "ALLOWED_ORIGINS": "http://localhost:5173",
    "DOCUMENTS_BUCKET": "documents",
}

# docs/shared/03-users-and-access.md 7.2, row by row: claimant, adjudicator, admin
TABLE = {
    "claim:create": (True, False, False),
    "claim:submit-own": (True, False, False),
    "claim:read-own": (True, False, False),
    "document:open": (True, True, True),
    "review:read": (False, True, True),
    "review:decide": (False, True, False),
    "user:read": (False, False, True),
    "user:manage": (False, False, True),
    "failure:read": (False, False, True),
    "failure:replay": (False, False, True),
}


@pytest.mark.parametrize("permission", TABLE)
@pytest.mark.parametrize(("column", "role"), list(enumerate(Role)))
def test_access_table(permission: str, column: int, role: Role) -> None:
    assert Caller("u", role, frozenset()).may(permission) is TABLE[permission][column]


def test_no_permission_outside_the_table() -> None:
    assert frozenset().union(*PERMISSIONS.values()) == set(TABLE)


@pytest.mark.parametrize(
    ("token", "role", "types"),
    [
        ({}, "claimant", set()),
        ({"role": "root"}, "claimant", set()),
        ({"role": ["admin"]}, "claimant", set()),
        ({"role": "admin", "claim_types": ["DENTAL"]}, "admin", set()),
        ({"role": "adjudicator"}, "adjudicator", set()),
        ({"role": "adjudicator", "claim_types": "DENTAL"}, "adjudicator", set()),
        ({"role": "adjudicator", "claim_types": ["DENTAL", "PET", None, {}]}, "adjudicator", {"DENTAL"}),
        ({"claim_types": ["DENTAL"]}, "claimant", set()),
    ],
)
def test_unknown_means_less_access(token: dict[str, Any], role: str, types: set[str]) -> None:
    caller = Caller.from_token({"uid": "u", **token})
    assert (str(caller.role), set(map(str, caller.claim_types))) == (role, types)
    assert set(map(str, caller.reviews)) == (set(map(str, ClaimType)) if role == "admin" else types)


def permissions_asked(dependant: Dependant) -> Iterator[str]:
    for child in dependant.dependencies:
        if permission := getattr(child.call, "permission", None):
            yield permission
        yield from permissions_asked(child)


def undeclared(routes: list[Any]) -> list[str]:
    found = [r for r in routes if isinstance(r, APIRoute)]
    assert found
    return [
        r.path
        for r in found
        if bool(getattr(r.endpoint, "is_public", False)) == bool(list(permissions_asked(r.dependant)))
    ]


def test_every_endpoint_declares_who_may_use_it() -> None:
    assert undeclared(list(router.routes)) == []


def test_a_forgotten_declaration_is_found() -> None:
    forgetful = APIRouter()

    @forgetful.get("/open")
    async def nothing() -> None: ...

    @forgetful.get("/fine")
    @public
    async def fine() -> None: ...

    assert undeclared(list(forgetful.routes)) == ["/open"]


def test_all_endpoints_come_from_the_checked_router() -> None:
    from claims_api.main import create_app

    app: FastAPI = create_app(LOCAL)
    checked = {r.path for r in router.routes if isinstance(r, APIRoute)}
    assert set(app.openapi()["paths"]) == checked


async def test_permission_is_enforced() -> None:
    admin, claimant = (Caller("u", role, frozenset()) for role in (Role.ADMIN, Role.CLAIMANT))
    assert await allowed("user:read")(admin) is admin
    with pytest.raises(Problem) as caught:
        await allowed("user:read")(claimant)
    assert (caught.value.status, caught.value.code) == (403, "FORBIDDEN")


def test_asking_for_an_unknown_permission_refuses_everybody() -> None:
    assert not any(Caller("u", role, frozenset()).may("claim:approve-all") for role in Role)


def test_settings() -> None:
    assert Settings.from_env(ENVIRONMENT).allowed_origins == ("http://localhost:5173",)


@pytest.mark.parametrize("name", ENVIRONMENT)
def test_missing_setting_stops_the_start(name: str) -> None:
    with pytest.raises(ValueError, match=name):
        Settings.from_env({**ENVIRONMENT, name: ""})


def test_emulator_is_refused_on_cloud_run() -> None:
    local = {**ENVIRONMENT, "FIREBASE_AUTH_EMULATOR_HOST": "auth:9099"}
    Settings.from_env(local)
    with pytest.raises(ValueError, match="never"):
        Settings.from_env({**local, "K_SERVICE": "claims-api"})


def test_every_website_at_once_is_refused() -> None:
    with pytest.raises(ValueError, match="each website"):
        Settings.from_env({**ENVIRONMENT, "ALLOWED_ORIGINS": "*"})


# Which permission these routes ask for. With TABLE above, this is table 7.2 for these routes.
ROUTES = {
    ("POST", "/v1/claims"): "claim:create",  # staff: 403 (D-050)
    ("POST", "/v1/claims/{claim_id}/upload-urls"): "claim:create",
    ("POST", "/v1/claims/{claim_id}/submit"): "claim:submit-own",
    ("GET", "/v1/reviews/claims"): "review:read",
    ("GET", "/v1/reviews/claims/{claim_id}"): "review:read",
    ("POST", "/v1/reviews/claims/{claim_id}/decision"): "review:decide",  # admin and claimant: 403
    # Admins only (044)
    ("GET", "/v1/admin/users"): "user:read",
    ("POST", "/v1/admin/users"): "user:manage",
    ("GET", "/v1/admin/users/{user_id}"): "user:read",
    ("POST", "/v1/admin/users/{user_id}/access"): "user:manage",
    ("GET", "/v1/admin/failures"): "failure:read",
    ("GET", "/v1/admin/failures/{failure_id}"): "failure:read",
    ("POST", "/v1/admin/failures/{failure_id}/actions"): "failure:replay",
}


@pytest.mark.parametrize(("route", "permission"), ROUTES.items())
def test_routes_ask_for_their_permission(route: tuple[str, str], permission: str) -> None:
    method, path = route
    found = [r for r in router.routes if isinstance(r, APIRoute) and r.path == path and method in (r.methods or set())]
    assert [list(permissions_asked(r.dependant)) for r in found] == [[permission]]


@pytest.mark.parametrize("permission", sorted(set(ROUTES.values())))
@pytest.mark.parametrize("role", list(Role))
async def test_routes_allow_and_refuse_as_the_table_says(permission: str, role: Role) -> None:
    who = Caller("u", role, frozenset())
    if TABLE[permission][list(Role).index(role)]:
        assert await allowed(permission)(who) is who
    else:
        with pytest.raises(Problem) as caught:
            await allowed(permission)(who)
        assert caught.value.status == 403


def test_every_admin_route_is_in_the_table_above() -> None:
    admin = {
        (m, r.path) for r in router.routes if isinstance(r, APIRoute) and "/admin/" in r.path for m in r.methods or ()
    }
    assert admin == {route for route in ROUTES if "/admin/" in route[1]}


# Access that was taken away (044, AN-4)

ENDED = datetime(2026, 12, 22, 9, 0, 0, 500_000, tzinfo=UTC)


async def enter(role: str, signed_in: datetime | None, engine: Engine) -> Caller:
    token: dict[str, Any] = {"uid": "u", "role": role}
    if signed_in:
        token["auth_time"] = int(signed_in.timestamp())

    async def verify(_: str) -> Caller:
        return Caller.from_token(token)

    state = SimpleNamespace(verifier=SimpleNamespace(verify=verify), engine=engine)
    request = cast(Request, SimpleNamespace(app=SimpleNamespace(state=state)))
    return await caller(request, HTTPAuthorizationCredentials(scheme="Bearer", credentials="x"))


@pytest.mark.parametrize("role", ["adjudicator", "admin"])
@pytest.mark.parametrize("signed_in", [ENDED - timedelta(minutes=1), ENDED, None])
async def test_a_session_from_before_the_end_is_refused(role: str, signed_in: datetime | None) -> None:
    with pytest.raises(Problem) as caught:
        await enter(role, signed_in, Engine(ENDED))
    assert (caught.value.status, caught.value.code) == (401, "UNAUTHENTICATED")


async def test_a_new_session_counts_and_so_does_one_that_never_ended() -> None:
    assert (await enter("admin", ENDED + timedelta(seconds=1), Engine(ENDED))).role is Role.ADMIN
    engine = Engine(None)
    assert (await enter("adjudicator", ENDED, engine)).role is Role.ADJUDICATOR
    assert (len(engine.sql), engine.params[0]) == (1, {"user_id_1": "u"})


async def test_no_answer_from_the_database_lets_no_staff_in_but_claimants() -> None:
    down = OSError("refused")  # errors.UnexpectedErrors answers 503
    with pytest.raises(OSError):  # noqa: PT011
        await enter("admin", ENDED, Engine(down))
    engine = Engine(down)
    assert (await enter("claimant", ENDED, engine)).role is Role.CLAIMANT
    assert engine.sql == []
