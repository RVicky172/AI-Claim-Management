"""reviews"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Written by hand, as autogenerate would. Checked against PostgreSQL with `alembic check` in T050.
    op.create_table(
        "claim_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("claim_id", sa.Uuid(), nullable=False),
        sa.Column("adjudicator_id", sa.Text(), nullable=False),
        sa.Column("previous_outcome", sa.Text(), nullable=False),
        sa.Column("previous_decision", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("approved_amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("ai_feedback", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("outcome IN ('APPROVED', 'REJECTED')", name=op.f("ck_claim_reviews_outcome")),
        sa.CheckConstraint(
            "previous_outcome IN ('APPROVED', 'REJECTED', 'NEEDS_REVIEW')",
            name=op.f("ck_claim_reviews_previous_outcome"),
        ),
        sa.CheckConstraint(
            "(outcome = 'APPROVED') = (approved_amount_cents > 0) AND approved_amount_cents >= 0",
            name=op.f("ck_claim_reviews_amount"),
        ),
        sa.CheckConstraint(
            "ai_feedback IS NULL OR jsonb_typeof(ai_feedback) = 'object'", name=op.f("ck_claim_reviews_feedback")
        ),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], name=op.f("fk_claim_reviews_claim_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_claim_reviews")),
        sa.UniqueConstraint("claim_id", name=op.f("uq_claim_reviews_claim_id")),
    )
    op.create_index("ix_claims_review", "claims", ["status", "submitted_at", "id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_claims_review", table_name="claims")
    op.drop_table("claim_reviews")
