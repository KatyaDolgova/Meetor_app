from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ServiceCreate(BaseModel):
    """Создание услуги (Т-21)."""

    category_id: int
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    price: Decimal = Field(gt=0, description="Цена больше нуля")


class ServiceUpdate(BaseModel):
    """Редактирование услуги. Все поля опциональны (PATCH-семантика)."""

    category_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    price: Decimal | None = Field(default=None, gt=0)


class ServiceRead(BaseModel):
    """Услуга (ответ API)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    specialist_id: int
    category_id: int
    title: str
    description: str | None = None
    price: Decimal
    is_hidden: bool
    created_at: datetime
    updated_at: datetime
