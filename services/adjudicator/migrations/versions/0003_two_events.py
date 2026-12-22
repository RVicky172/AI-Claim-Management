"""two events"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    claim = postgresql.JSONB(none_as_null=True, astext_type=sa.Text())
    op.add_column("adjudications", sa.Column("claim", claim, nullable=True))
    op.add_column("adjudications", sa.Column("assessment_failure", sa.Text(), nullable=True))
    op.add_column("adjudications", sa.Column("assessment_received_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    for column in ("assessment_received_at", "assessment_failure", "claim"):
        op.drop_column("adjudications", column)
