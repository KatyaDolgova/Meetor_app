from src.crud.impl.base import BaseDAO
from src.models.lesson_material import LessonMaterial, LessonMaterialHide


class LessonMaterialDAO(BaseDAO):
    """DAO для сохранения дополнений к уроку."""

    model = LessonMaterial


class LessonMaterialHideDAO(BaseDAO):
    """DAO для личных отметок о скрытии."""

    model = LessonMaterialHide
