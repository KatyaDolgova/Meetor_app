import uuid
from decimal import Decimal

import pytest
import pytest_asyncio

from src.models.enums import UserRole
from src.services.auth import AuthService


def _uniq(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


@pytest_asyncio.fixture
async def category(store):
    """Создаёт тестовую категорию (из Т-20) для привязки услуг."""
    return await store.category.add(
        return_model=True,
        name="Тестовая категория",
        slug=_uniq("test-cat"),
        sort_order=0,
    )


@pytest_asyncio.fixture
async def specialist(store):
    """Создаёт специалиста."""
    user = await store.user.add(
        return_model=True,
        email=f"spec-{uuid.uuid4()}@example.com",
        roles=[UserRole.SPECIALIST.value],
    )
    await store.specialist.add(
        return_model=False,
        id=user.id,
        first_name="Test",
        last_name="Specialist",
        timezone="Europe/Moscow",
        session_duration_minutes=60,
    )
    await store.session.commit()
    return user


@pytest_asyncio.fixture
async def specialist_token(specialist):
    """Создаёт реальный JWT-токен для специалиста."""
    auth_service = AuthService()
    tokens = auth_service.create_tokens(
        {"sub": str(specialist.id), "type": "SPECIALIST"}
    )
    return tokens.token


@pytest_asyncio.fixture
async def another_specialist(store):
    """Второй специалист (для проверки 403 на чужую)."""
    user = await store.user.add(
        return_model=True,
        email=f"spec2-{uuid.uuid4()}@example.com",
        roles=[UserRole.SPECIALIST.value],
    )
    await store.specialist.add(
        return_model=False,
        id=user.id,
        first_name="Another",
        last_name="Specialist",
        timezone="Europe/Moscow",
        session_duration_minutes=60,
    )
    await store.session.commit()
    return user


class TestServicesEndpoints:
    """Интеграционные тесты для услуг специалистов (Т-21)."""

    @pytest.mark.asyncio
    async def test_create_service_success(self, client, specialist_token, category):
        """Успешное создание услуги (цена > 0)."""
        response = client.post(
            "/specialists/services/me",
            json={
                "category_id": category.id,
                "title": "Математика",
                "description": "Подготовка к ЕГЭ",
                "price": "1500.00",
            },
            headers={"Authorization": f"Bearer {specialist_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Математика"
        assert float(data["price"]) == 1500.0
        assert data["is_hidden"] is False

    @pytest.mark.asyncio
    async def test_create_service_invalid_price(
        self, client, specialist_token, category
    ):
        """Цена <= 0 отклоняется Pydantic-валидацией (422)."""
        response = client.post(
            "/specialists/services/me",
            json={
                "category_id": category.id,
                "title": "Бесплатно",
                "price": "0",
            },
            headers={"Authorization": f"Bearer {specialist_token}"},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_update_foreign_service_returns_403(
        self, client, specialist_token, another_specialist, category, store
    ):
        """Попытка изменить чужую услугу возвращает 403."""
        service = await store.service.add(
            return_model=True,
            specialist_id=another_specialist.id,
            category_id=category.id,
            title="Чужая услуга",
            price=Decimal("1000.00"),
        )
        await store.session.commit()

        response = client.patch(
            f"/specialists/services/me/{service.id}",
            json={"title": "Взлом"},
            headers={"Authorization": f"Bearer {specialist_token}"},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_hide_service_keeps_record(
        self, client, specialist, specialist_token, category, store
    ):
        """Скрытие услуги оставляет запись в БД (is_hidden=True)."""
        service = await store.service.add(
            return_model=True,
            specialist_id=specialist.id,
            category_id=category.id,
            title="Скрываемая",
            price=Decimal("500.00"),
        )
        await store.session.commit()

        response = client.patch(
            f"/specialists/services/me/{service.id}/hide",
            headers={"Authorization": f"Bearer {specialist_token}"},
        )
        assert response.status_code == 204

        await store.session.refresh(service)
        db_service = await store.service.find_by_id(service.id)
        assert db_service is not None
        assert db_service.is_hidden is True

    @pytest.mark.asyncio
    async def test_public_list_hides_hidden(self, client, specialist, category, store):
        """Публичный список не отдает скрытые услуги."""
        await store.service.add(
            return_model=False,
            specialist_id=specialist.id,
            category_id=category.id,
            title="Видимая",
            price=Decimal("1000.00"),
            is_hidden=False,
        )
        await store.service.add(
            return_model=False,
            specialist_id=specialist.id,
            category_id=category.id,
            title="Скрытая",
            price=Decimal("2000.00"),
            is_hidden=True,
        )
        await store.session.commit()

        response = client.get(f"/specialists/services/public/{specialist.id}")
        assert response.status_code == 200
        data = response.json()

        titles = [s["title"] for s in data]
        assert "Видимая" in titles
        assert "Скрытая" not in titles
