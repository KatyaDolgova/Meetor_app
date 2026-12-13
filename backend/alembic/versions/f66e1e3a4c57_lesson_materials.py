"""lesson materials and personal hides

Revision ID: f66e1e3a4c57
Revises: a6d4e8b2c915
Create Date: 2026-12-07

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "f66e1e3a4c57"
down_revision: Union[str, Sequence[str], None] = "a6d4e8b2c915"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "lesson_materials",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("lesson_id", sa.UUID(), nullable=False),
        sa.Column("creator_id", sa.Integer(), nullable=False),
        sa.Column(
            "type", sa.Enum("summary", "qa", name="lessonmaterialtype"), nullable=False
        ),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING", "PROCESSING", "DONE", "FAILED", name="lessonmaterialstatus"
            ),
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column("content", postgresql.JSONB(), nullable=True),
        sa.Column("model_name", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("is_public", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column(
            "is_unpublished_by_owner",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["creator_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_lesson_materials_lesson_id"), "lesson_materials", ["lesson_id"]
    )
    op.create_index(
        op.f("ix_lesson_materials_creator_id"), "lesson_materials", ["creator_id"]
    )
    op.create_table(
        "lesson_material_hides",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("material_id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["material_id"], ["lesson_materials.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "material_id", name="uq_lesson_material_hide"),
    )
    op.create_index(
        op.f("ix_lesson_material_hides_material_id"),
        "lesson_material_hides",
        ["material_id"],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("lesson_material_hides")
    op.drop_table("lesson_materials")
    sa.Enum(name="lessonmaterialstatus").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="lessonmaterialtype").drop(op.get_bind(), checkfirst=True)
