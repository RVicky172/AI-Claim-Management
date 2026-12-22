"""Which claims staff may see: one condition, used by every staff query (docs/07 7.3, D-029). No database."""

from typing import cast
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncConnection
from sqlalchemy.sql.elements import ColumnElement

from claims_api.auth import Caller, Role
from claims_api.database import claims, find_document, staff_may_see
from claims_api.rules import ClaimType

from .test_database import Engine

DENTAL_ONLY = Caller("staff-001", Role.ADJUDICATOR, frozenset({ClaimType.DENTAL}))
NO_GROUPS = Caller("staff-002", Role.ADJUDICATOR, frozenset())
ADMIN = Caller("admin-001", Role.ADMIN, frozenset())


def may(caller: Caller) -> ColumnElement[bool]:
    return staff_may_see(caller.user_id, caller.reviews)


def sql(condition: ColumnElement[bool]) -> str:
    compiled = (
        select(claims.c.id)
        .where(condition)
        .compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True, "render_postcompile": True})
    )
    return " ".join(str(compiled).split()).split(" WHERE ", 1)[1]


def test_an_adjudicator_sees_submitted_claims_of_their_groups_but_never_their_own() -> None:
    assert sql(may(DENTAL_ONLY)) == (
        "claims.status != 'DRAFT' AND claims.claim_type IN ('DENTAL') AND claims.claimant_id != 'staff-001'"
    )


def test_an_admin_sees_every_type_but_never_their_own() -> None:
    condition = sql(may(ADMIN))
    assert "claims.claim_type IN ('MEDICAL', 'DENTAL', 'OPTICAL')" in condition
    assert "claims.claimant_id != 'admin-001'" in condition
    assert "claims.status != 'DRAFT'" in condition


def test_no_groups_means_nothing_never_everything() -> None:
    condition = sql(may(NO_GROUPS))
    assert "1 != 1" in condition  # SQLAlchemy's empty IN: false for every row
    assert "claim_type IN ('" not in condition


def test_a_claimant_sees_no_claim_of_others() -> None:
    assert "1 != 1" in sql(may(Caller("user-001", Role.CLAIMANT, frozenset())))


async def test_documents_open_for_the_owner_as_claimant_or_for_staff_who_review() -> None:
    engine = Engine(None)
    connection = cast(AsyncConnection, engine)
    await find_document(connection, "user-001", None, uuid4(), uuid4())
    await find_document(connection, "staff-001", {ClaimType.DENTAL}, uuid4(), uuid4())
    await find_document(connection, "staff-001", set(), uuid4(), uuid4())
    owner, staff, no_groups = (query.split(" WHERE ", 1)[1] for query in engine.sql)
    assert "claims.claimant_id = " in owner
    assert "claims.status" not in owner
    for where in (staff, no_groups):  # never their own claim, also not as its owner
        assert "claims.claimant_id != " in where
        assert "claims.claimant_id = " not in where
