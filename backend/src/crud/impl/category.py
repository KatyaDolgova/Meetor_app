from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.crud.impl.base import BaseDAO
from src.models import Category


class CategoryDAO(BaseDAO):
    """DAO для справочника категорий и подкатегорий (Т-20)."""

    model = Category

    async def get_tree(self) -> list[Category]:
        """Возвращает корневые категории с подкатегориями (2 уровня), сортировка по sort_order."""
        stmt = (
            select(Category)
            .where(Category.parent_id.is_(None))
            .options(selectinload(Category.children).selectinload(Category.children))
            .order_by(Category.sort_order, Category.id)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
