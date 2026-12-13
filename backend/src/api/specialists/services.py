from fastapi import APIRouter, Depends, status

from src.core.dependencies import get_current_specialist_id
from src.schemas.services import ServiceCreate, ServiceRead, ServiceUpdate
from src.services.offering import OfferingService

router = APIRouter(tags=["Specialists Services"])

# --- Эндпоинты для текущего специалиста (/me) ---


@router.post(
    "/me",
    summary="Создать услугу",
    response_model=ServiceRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_service(
    data: ServiceCreate,
    specialist_id: int = Depends(get_current_specialist_id),
    service: OfferingService = Depends(),
):
    return await service.create_service(specialist_id=specialist_id, data=data)


@router.get(
    "/me",
    summary="Мои услуги (включая скрытые)",
    response_model=list[ServiceRead],
)
async def list_my_services(
    specialist_id: int = Depends(get_current_specialist_id),
    service: OfferingService = Depends(),
):
    return await service.list_my_services(specialist_id=specialist_id)


@router.patch(
    "/me/{service_id}",
    summary="Редактировать услугу",
    response_model=ServiceRead,
)
async def update_service(
    service_id: int,
    data: ServiceUpdate,
    specialist_id: int = Depends(get_current_specialist_id),
    service: OfferingService = Depends(),
):
    return await service.update_service(
        service_id=service_id, specialist_id=specialist_id, data=data
    )


@router.patch(
    "/me/{service_id}/hide",
    summary="Скрыть услугу (мягкое удаление)",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def hide_service(
    service_id: int,
    specialist_id: int = Depends(get_current_specialist_id),
    service: OfferingService = Depends(),
):
    await service.hide_service(service_id=service_id, specialist_id=specialist_id)


# --- Публичный эндпоинт (без авторизации) ---


@router.get(
    "/public/{specialist_id}",
    summary="Публичные услуги специалиста",
    response_model=list[ServiceRead],
    description="Возвращает список видимых услуг специалиста (без авторизации).",
)
async def list_public_services(
    specialist_id: int,
    service: OfferingService = Depends(),
):
    return await service.get_public_services(specialist_id=specialist_id)
