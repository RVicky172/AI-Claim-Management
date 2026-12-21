"""feedback"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Written by hand, as autogenerate would. Checked against PostgreSQL with `alembic check` in T050.
    op.create_table(
        "assessment_feedback",
        sa.Column("review_id", sa.Uuid(), nullable=False),
        sa.Column("claim_id", sa.Uuid(), nullable=False),
        sa.Column("adjudicator_id", sa.Text(), nullable=False),
        sa.Column("previous_outcome", sa.Text(), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("verdict", sa.Text(), nullable=True),
        sa.Column("corrections", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "verdict IN ('CORRECT', 'PARTLY_CORRECT', 'INCORRECT')", name=op.f("ck_assessment_feedback_verdict")
        ),
        sa.CheckConstraint("(verdict IS NULL) = (corrections IS NULL)", name=op.f("ck_assessment_feedback_judged")),
        sa.ForeignKeyConstraint(["claim_id"], ["adjudications.claim_id"], name=op.f("fk_assessment_feedback_claim_id")),
        sa.PrimaryKeyConstraint("review_id", name=op.f("pk_assessment_feedback")),
        sa.UniqueConstraint("claim_id", name=op.f("uq_assessment_feedback_claim_id")),
    )


def downgrade() -> None:
    op.drop_table("assessment_feedback")
