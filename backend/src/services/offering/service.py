from fastapi import Depends, HTTPException, status

from src.core.dependencies import get_store
from src.crud import Store
from src.schemas.services import ServiceCreate, ServiceRead, ServiceUpdate


class OfferingService:
    """Сервис для управления услугами специалистов (Т-21)."""

    def __init__(self, store: Store = Depends(get_store)):
        self._store = store

    async def create_service(
        self, specialist_id: int, data: ServiceCreate
    ) -> ServiceRead:
        category = await self._store.category.find_by_id(data.category_id)
        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Категория не найдена",
            )

        new_service = await self._store.service.add(
            return_model=True,
            specialist_id=specialist_id,
            **data.model_dump(),
        )
        await self._store.session.commit()
        return ServiceRead.model_validate(new_service)

    async def list_my_services(self, specialist_id: int) -> list[ServiceRead]:
        services = await self._store.service.list_by_specialist(
            specialist_id=specialist_id, include_hidden=True
        )
        return [ServiceRead.model_validate(s) for s in services]

    async def get_public_services(self, specialist_id: int) -> list[ServiceRead]:
        services = await self._store.service.list_visible_by_specialist(
            specialist_id=specialist_id
        )
        return [ServiceRead.model_validate(s) for s in services]

    async def update_service(
        self, service_id: int, specialist_id: int, data: ServiceUpdate
    ) -> ServiceRead:
        service = await self._store.service.find_by_id_and_specialist(
            service_id=service_id, specialist_id=specialist_id
        )
        if not service:
            exists = await self._store.service.check_exist(model_id=service_id)
            if exists:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Нельзя изменить чужую услугу",
                )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Услуга не найдена",
            )

        if data.category_id is not None:
            category = await self._store.category.find_by_id(data.category_id)
            if not category:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Категория не найдена",
                )

        update_data = data.model_dump(exclude_unset=True)
        updated = await self._store.service.update(model_id=service_id, **update_data)
        await self._store.session.commit()
        return ServiceRead.model_validate(updated)

    async def hide_service(self, service_id: int, specialist_id: int) -> None:
        service = await self._store.service.find_by_id_and_specialist(
            service_id=service_id, specialist_id=specialist_id
        )
        if not service:
            exists = await self._store.service.check_exist(model_id=service_id)
            if exists:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Нельзя скрыть чужую услугу",
                )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Услуга не найдена",
            )

        await self._store.service.update(model_id=service_id, is_hidden=True)
        await self._store.session.commit()
