from uuid import UUID, uuid4

from sqlalchemy import JSON, BigInteger, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import BaseWithTimestamps


class AIChat(BaseWithTimestamps):
    __tablename__ = "ai_chats"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(255))


class AIChatSource(BaseWithTimestamps):
    __tablename__ = "ai_chat_sources"
    __table_args__ = (
        UniqueConstraint("chat_id", "lesson_id", name="uq_ai_chat_source_lesson"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    chat_id: Mapped[UUID] = mapped_column(ForeignKey("ai_chats.id", ondelete="CASCADE"))
    lesson_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("lessons.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(255))


class AIChatExchange(BaseWithTimestamps):
    __tablename__ = "ai_chat_exchanges"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    chat_id: Mapped[UUID] = mapped_column(
        ForeignKey("ai_chats.id", ondelete="CASCADE"), index=True
    )
    source_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("ai_chat_sources.id", ondelete="SET NULL"), index=True
    )
    source_title: Mapped[str] = mapped_column(String(255))
    transcript_version: Mapped[str] = mapped_column(String(64))
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str | None] = mapped_column(Text)
    model_name: Mapped[str] = mapped_column(Text)
    citations: Mapped[list[dict]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql")
    )
