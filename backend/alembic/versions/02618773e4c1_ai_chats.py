"""Add personal AI chats and lesson history.

Revision ID: 02618773e4c1
Revises: 80e4c32c6717
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "02618773e4c1"
down_revision = "80e4c32c6717"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_chats",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "owner_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_ai_chats_owner_id", "ai_chats", ["owner_id"])
    op.create_table(
        "ai_chat_sources",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "chat_id",
            sa.Uuid(),
            sa.ForeignKey("ai_chats.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "lesson_id", sa.Uuid(), sa.ForeignKey("lessons.id", ondelete="SET NULL")
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("chat_id", "lesson_id", name="uq_ai_chat_source_lesson"),
    )
    op.create_index("ix_ai_chat_sources_lesson_id", "ai_chat_sources", ["lesson_id"])
    op.create_table(
        "ai_chat_exchanges",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "chat_id",
            sa.Uuid(),
            sa.ForeignKey("ai_chats.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_id",
            sa.Uuid(),
            sa.ForeignKey("ai_chat_sources.id", ondelete="SET NULL"),
        ),
        sa.Column("source_title", sa.String(255), nullable=False),
        sa.Column("transcript_version", sa.String(64), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text()),
        sa.Column("model_name", sa.Text(), nullable=False),
        sa.Column(
            "citations", sa.JSON().with_variant(JSONB(), "postgresql"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_ai_chat_exchanges_chat_id", "ai_chat_exchanges", ["chat_id"])
    op.create_index(
        "ix_ai_chat_exchanges_source_id", "ai_chat_exchanges", ["source_id"]
    )


def downgrade() -> None:
    op.drop_table("ai_chat_exchanges")
    op.drop_table("ai_chat_sources")
    op.drop_table("ai_chats")
