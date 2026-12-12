from fastapi import Depends

from src.core.dependencies import get_store
from src.crud import Store
from src.schemas.categories import CategoryRead


class CategoryService:
    """Сервис справочника категорий и подкатегорий (Т-20)."""

    def __init__(self, store: Store = Depends(get_store)):
        self._store = store

    async def get_tree(self) -> list[CategoryRead]:
        """Возвращает дерево категорий: корневые + подкатегории."""
        roots = await self._store.category.get_tree()
        return [CategoryRead.model_validate(r) for r in roots]
