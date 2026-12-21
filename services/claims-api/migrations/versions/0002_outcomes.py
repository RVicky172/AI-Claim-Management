"""outcomes"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Written by hand, as autogenerate would. Checked against PostgreSQL with `alembic check` in T040.
    # Every claim so far is DRAFT or SUBMITTED, so the checks hold; a wrong row makes this fail loudly.
    op.add_column(
        "claims", sa.Column("decision", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True)
    )
    op.add_column(
        "claims", sa.Column("assessment", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True)
    )
    op.create_check_constraint(
        op.f("ck_claims_decision"), "claims", "(status IN ('DRAFT', 'SUBMITTED')) = (decision IS NULL)"
    )
    op.create_check_constraint(
        op.f("ck_claims_assessment"), "claims", "assessment IS NULL OR jsonb_typeof(assessment) = 'object'"
    )
    op.create_index(
        "ix_claims_waiting", "claims", ["submitted_at"], unique=False, postgresql_where=sa.text("status = 'SUBMITTED'")
    )


def downgrade() -> None:
    op.drop_index("ix_claims_waiting", table_name="claims", postgresql_where=sa.text("status = 'SUBMITTED'"))
    op.drop_constraint(op.f("ck_claims_assessment"), "claims", type_="check")
    op.drop_constraint(op.f("ck_claims_decision"), "claims", type_="check")
    op.drop_column("claims", "assessment")
    op.drop_column("claims", "decision")
