from uuid import UUID

from sqlalchemy import update

from src.crud.impl.base import BaseDAO
from src.models.enums.lesson_materials import LessonMaterialStatus, LessonMaterialType
from src.models.lesson_material import LessonMaterial, LessonMaterialHide


class LessonMaterialDAO(BaseDAO):
    """DAO для сохранения дополнений к уроку."""

    model = LessonMaterial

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


class LessonMaterialHideDAO(BaseDAO):
    """DAO для личных отметок о скрытии."""

    model = LessonMaterialHide
