from uuid import UUID

from sqlalchemy import select, update

from src.crud.impl.base import BaseDAO
from src.crud.impl.lesson_participant import display_name
from src.models.enums.lesson_materials import LessonMaterialStatus, LessonMaterialType
from src.models.lesson import Lesson
from src.models.lesson_material import LessonMaterial, LessonMaterialHide


class LessonMaterialDAO(BaseDAO):
    """DAO для сохранения дополнений к уроку."""

    model = LessonMaterial

    async def lock_lesson_for_summary(self, lesson_id: UUID) -> None:
        await self.session.execute(
            select(Lesson.id).where(Lesson.id == lesson_id).with_for_update()
        )

    async def find_summary_job(
        self, lesson_id: UUID, creator_id: int, transcript_version: str
    ) -> LessonMaterial | None:
        stmt = (
            select(LessonMaterial)
            .where(
                LessonMaterial.lesson_id == lesson_id,
                LessonMaterial.creator_id == creator_id,
                LessonMaterial.type == LessonMaterialType.SUMMARY,
                LessonMaterial.generation_progress["transcript_updated_at"].as_string()
                == transcript_version,
            )
            .order_by(LessonMaterial.created_at.desc(), LessonMaterial.id.desc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_published_summaries(self, lesson_id: UUID, transcript_version: str):
        name, joins = display_name(LessonMaterial.creator_id)
        stmt = select(LessonMaterial, name.label("creator_name"))
        for profile, condition in joins:
            stmt = stmt.outerjoin(profile, condition)
        stmt = stmt.where(
            LessonMaterial.lesson_id == lesson_id,
            LessonMaterial.type == LessonMaterialType.SUMMARY,
            LessonMaterial.status == LessonMaterialStatus.DONE,
            LessonMaterial.content.is_not(None),
            LessonMaterial.is_public.is_(True),
            LessonMaterial.is_unpublished_by_owner.is_(False),
            LessonMaterial.generation_progress["transcript_updated_at"].as_string()
            == transcript_version,
        ).order_by(LessonMaterial.created_at.desc(), LessonMaterial.id.desc())
        return (await self.session.execute(stmt)).all()

    async def claim_pending_summary(self, material_id: UUID) -> LessonMaterial | None:
        result = await self.session.execute(
            update(LessonMaterial)
            .where(
                LessonMaterial.id == material_id,
                LessonMaterial.type == LessonMaterialType.SUMMARY,
                LessonMaterial.status == LessonMaterialStatus.PENDING,
            )
            .values(status=LessonMaterialStatus.PROCESSING, error=None)
            .returning(LessonMaterial)
        )
        return result.scalar_one_or_none()

    async def fail_pending_summary(self, material_id: UUID, error: str) -> None:
        await self.session.execute(
            update(LessonMaterial)
            .where(
                LessonMaterial.id == material_id,
                LessonMaterial.status == LessonMaterialStatus.PENDING,
            )
            .values(status=LessonMaterialStatus.FAILED, error=error)
        )


class LessonMaterialHideDAO(BaseDAO):
    """DAO для личных отметок о скрытии."""

    model = LessonMaterialHide
