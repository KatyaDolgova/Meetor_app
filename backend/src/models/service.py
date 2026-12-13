from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import BaseWithTimestamps


class Service(BaseWithTimestamps):
    """Услуга специалиста (Т-21).

    Связывает специалиста, категорию (предмет) и цену.
    Скрытые услуги (is_hidden=True) остаются в БД, чтобы на них
    могли ссылаться прошлые записи.
    """

    __tablename__ = "services"
    __table_args__ = (CheckConstraint("price > 0", name="ck_services_price_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    specialist_id: Mapped[int] = mapped_column(
        ForeignKey("specialist_profiles.id", ondelete="CASCADE"), index=True
    )
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), index=True
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    is_hidden: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    category = relationship("Category")
    specialist = relationship("SpecialistProfile")
