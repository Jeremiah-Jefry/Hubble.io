"""create profiles

Revision ID: d1338666ddfb
Revises: d13cc0089f3d
Create Date: 2026-12-27 14:51:08.359969

"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d1338666ddfb"
down_revision: str | Sequence[str] | None = "d13cc0089f3d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "profiles",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("display_name", sa.String(length=50), nullable=False),
        sa.Column("headline", sa.String(length=120), nullable=True),
        sa.Column("bio", sa.String(length=500), nullable=True),
        sa.Column("location", sa.String(length=100), nullable=True),
        sa.Column("website", sa.String(length=200), nullable=True),
        sa.Column("avatar_url", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )

    now = datetime.now(UTC)
    op.execute(
        sa.text(
            "INSERT INTO profiles (user_id, display_name, created_at, updated_at) "
            "SELECT id, username, :now, :now FROM users"
        ).bindparams(now=now)
    )


def downgrade() -> None:
    op.drop_table("profiles")
