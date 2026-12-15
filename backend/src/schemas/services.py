from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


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

    @model_validator(mode="before")
    @classmethod
    def prevent_null_for_required_fields(cls, data: dict):
        """
        Запрещает явную передачу null для category_id, title, price.
        Поле description может быть null (чтобы очистить описание).
        """
        if isinstance(data, dict):
            for field in ["category_id", "title", "price"]:
                # Проверяем, что ключ есть в запросе и его значение равно None
                if field in data and data[field] is None:
                    raise ValueError(f"Поле '{field}' не может быть null")
        return data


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
