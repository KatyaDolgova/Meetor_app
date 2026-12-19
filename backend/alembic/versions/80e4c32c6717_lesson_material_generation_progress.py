"""Add lesson material generation progress.

Revision ID: 80e4c32c6717
Revises: 2c5160e9d0b1
Create Date: 2026-12-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "80e4c32c6717"
down_revision: str | Sequence[str] | None = "2c5160e9d0b1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "lesson_materials",
        sa.Column(
            "generation_progress",
            sa.JSON(none_as_null=True).with_variant(
                JSONB(none_as_null=True), "postgresql"
            ),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("lesson_materials", "generation_progress")
