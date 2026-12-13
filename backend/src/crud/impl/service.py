from sqlalchemy import select

from src.crud.impl.base import BaseDAO
from src.models import Service


class ServiceDAO(BaseDAO):
    """DAO для услуг специалистов (Т-21)."""

    model = Service

    async def list_by_specialist(
        self, specialist_id: int, include_hidden: bool = False
    ) -> list[Service]:
        """Все услуги специалиста. include_hidden=True — включая скрытые (для владельца)."""
        stmt = select(Service).where(Service.specialist_id == specialist_id)
        if not include_hidden:
            stmt = stmt.where(Service.is_hidden.is_(False))
        stmt = stmt.order_by(Service.created_at.desc(), Service.id.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_by_id_and_specialist(
        self, service_id: int, specialist_id: int
    ) -> Service | None:
        """Найти услугу по ID, принадлежащую данному специалисту (для проверки прав)."""
        stmt = select(Service).where(
            Service.id == service_id,
            Service.specialist_id == specialist_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_visible_by_specialist(self, specialist_id: int) -> list[Service]:
        """Публичный список: только видимые услуги специалиста."""
        stmt = (
            select(Service)
            .where(
                Service.specialist_id == specialist_id,
                Service.is_hidden.is_(False),
            )
            .order_by(Service.created_at.desc(), Service.id.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
