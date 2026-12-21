"""The tables as PostgreSQL will see them, and migrations that say the same. Real PostgreSQL: `alembic check` (T040)."""

from pathlib import Path

from sqlalchemy import CheckConstraint, Index
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from claims_api.database import claims

MIGRATION = Path(__file__).resolve().parents[1] / "migrations/versions/0002_outcomes.py"


def check(name: str) -> str:
    found = [c for c in claims.constraints if isinstance(c, CheckConstraint) and c.name == name]
    assert len(found) == 1, name
    return str(found[0].sqltext)


def index(name: str) -> Index:
    return next(i for i in claims.indexes if i.name == name)


def test_a_claim_has_room_for_its_decision_and_the_ai_report() -> None:
    table = str(CreateTable(claims).compile(dialect=postgresql.dialect()))
    assert "decision JSONB," in table
    assert "assessment JSONB," in table


def test_only_a_decided_claim_has_a_decision() -> None:
    assert check("ck_claims_decision") == "(status IN ('DRAFT', 'SUBMITTED')) = (decision IS NULL)"


def test_the_ai_report_is_an_object_or_nothing() -> None:
    assert check("ck_claims_assessment") == "assessment IS NULL OR jsonb_typeof(assessment) = 'object'"


def test_waiting_claims_are_found_by_a_small_index() -> None:
    statement = str(CreateIndex(index("ix_claims_waiting")).compile(dialect=postgresql.dialect()))
    assert statement == "CREATE INDEX ix_claims_waiting ON claims (submitted_at) WHERE status = 'SUBMITTED'"


def test_the_migration_says_the_same() -> None:
    migration = MIGRATION.read_text(encoding="utf-8")
    assert 'revision: str = "0002"' in migration
    assert 'down_revision: str | None = "0001"' in migration
    for name in ("ck_claims_decision", "ck_claims_assessment"):
        assert f'"{check(name)}"' in migration
        assert f'op.f("{name}")' in migration
    assert '"ix_claims_waiting", "claims", ["submitted_at"]' in migration
    assert "postgresql_where=sa.text(\"status = 'SUBMITTED'\")" in migration
