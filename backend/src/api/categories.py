from fastapi import APIRouter, Depends

from src.schemas.categories import CategoryRead
from src.services.category import CategoryService

router = APIRouter(tags=["Categories"])


@router.get(
    "/",
    summary="Справочник категорий и подкатегорий",
    description=(
        "Публичный эндпоинт (без авторизации). "
        "Возвращает дерево: корневые категории с вложенными подкатегориями."
    ),
)
async def list_categories(
    service: CategoryService = Depends(),
) -> list[CategoryRead]:
    return await service.get_tree()
