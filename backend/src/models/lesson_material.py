import uuid

from sqlalchemy import JSON, Enum, ForeignKey, Text, UniqueConstraint, false
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import BaseWithTimestamps
from src.models.enums.lesson_materials import LessonMaterialStatus, LessonMaterialType


class LessonMaterial(BaseWithTimestamps):
    """Конспект или пара «вопрос-ответ», созданные внутри урока."""

    __tablename__ = "lesson_materials"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lessons.id", ondelete="CASCADE"), index=True
    )
    creator_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    type: Mapped[LessonMaterialType] = mapped_column(
        Enum(
            LessonMaterialType,
            name="lessonmaterialtype",
            values_callable=lambda material_types: [
                material_type.value for material_type in material_types
            ],
        )
    )
    status: Mapped[LessonMaterialStatus] = mapped_column(
        Enum(LessonMaterialStatus, name="lessonmaterialstatus"),
        server_default=LessonMaterialStatus.PENDING.value,
    )
    content: Mapped[dict | None] = mapped_column(
        JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")
    )
    generation_progress: Mapped[dict | None] = mapped_column(
        JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")
    )
    model_name: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    is_public: Mapped[bool] = mapped_column(server_default=false())
    is_unpublished_by_owner: Mapped[bool] = mapped_column(server_default=false())


class LessonMaterialHide(BaseWithTimestamps):
    """Личная отметка пользователя о скрытии материала из своего списка."""

    __tablename__ = "lesson_material_hides"
    __table_args__ = (
        UniqueConstraint("user_id", "material_id", name="uq_lesson_material_hide"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    material_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lesson_materials.id", ondelete="CASCADE"), index=True
    )
