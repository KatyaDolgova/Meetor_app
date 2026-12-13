import uuid

import pytest
import pytest_asyncio

from src.models.enums import UserRole
from src.services.auth import AuthService


def _uniq(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


@pytest_asyncio.fixture
async def category(store):
    """Создаёт тестовую категорию (из Т-20) для привязки услуг."""
    cat = await store.category.add(
        return_model=True,
        name="Тестовая категория",
        slug=_uniq("test-cat"),
        sort_order=0,
    )
    await store.session.commit()
    return cat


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
async def another_specialist_token(store):
    """Создаёт второго специалиста и его токен (для проверки 403)."""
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

    auth_service = AuthService()
    tokens = auth_service.create_tokens({"sub": str(user.id), "type": "SPECIALIST"})
    return tokens.token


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
        self, client, specialist_token, another_specialist_token, category
    ):
        """Попытка изменить чужую услугу возвращает 403."""
        # Создаём услугу от имени ВТОРОГО специалиста через API
        create_resp = client.post(
            "/specialists/services/me",
            json={
                "category_id": category.id,
                "title": "Чужая услуга",
                "price": "1000.00",
            },
            headers={"Authorization": f"Bearer {another_specialist_token}"},
        )
        service_id = create_resp.json()["id"]

        # Пытаемся изменить от имени ПЕРВОГО специалиста
        response = client.patch(
            f"/specialists/services/me/{service_id}",
            json={"title": "Взлом"},
            headers={"Authorization": f"Bearer {specialist_token}"},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_hide_service_keeps_record(self, client, specialist_token, category):
        """Скрытие услуги оставляет запись в БД (is_hidden=True)."""
        # Создаём через API
        create_resp = client.post(
            "/specialists/services/me",
            json={
                "category_id": category.id,
                "title": "Скрываемая",
                "price": "500.00",
            },
            headers={"Authorization": f"Bearer {specialist_token}"},
        )
        service_id = create_resp.json()["id"]

        # Скрываем через API
        response = client.patch(
            f"/specialists/services/me/{service_id}/hide",
            headers={"Authorization": f"Bearer {specialist_token}"},
        )
        assert response.status_code == 204

        # Проверяем через публичный API (там не должно быть скрытых)
        # А чтобы проверить, что в БД запись осталась, мы дергаем список "мои услуги"
        my_services = client.get(
            "/specialists/services/me",
            headers={"Authorization": f"Bearer {specialist_token}"},
        ).json()

        hidden_service = next(s for s in my_services if s["id"] == service_id)
        assert hidden_service["is_hidden"] is True

    @pytest.mark.asyncio
    async def test_public_list_hides_hidden(
        self, client, specialist, specialist_token, category, store
    ):
        """Публичный список не отдает скрытые услуги."""
        # Создаём две услуги через API
        client.post(
            "/specialists/services/me",
            json={"category_id": category.id, "title": "Видимая", "price": "1000.00"},
            headers={"Authorization": f"Bearer {specialist_token}"},
        )
        create_resp = client.post(
            "/specialists/services/me",
            json={"category_id": category.id, "title": "Скрытая", "price": "2000.00"},
            headers={"Authorization": f"Bearer {specialist_token}"},
        )
        hidden_id = create_resp.json()["id"]

        # Скрываем вторую
        client.patch(
            f"/specialists/services/me/{hidden_id}/hide",
            headers={"Authorization": f"Bearer {specialist_token}"},
        )

        # Проверяем публичный список
        response = client.get(f"/specialists/services/public/{specialist.id}")
        assert response.status_code == 200
        data = response.json()

        titles = [s["title"] for s in data]
        assert "Видимая" in titles
        assert "Скрытая" not in titles

    @pytest.mark.asyncio
    async def test_update_service_partial(self, client, specialist_token, category):
        """Если поля не передали — они остаются прежними."""
        create_resp = client.post(
            "/specialists/services/me",
            json={"category_id": category.id, "title": "Старое", "price": "1000.00"},
            headers={"Authorization": f"Bearer {specialist_token}"},
        )
        service_id = create_resp.json()["id"]

        resp = client.patch(
            f"/specialists/services/me/{service_id}",
            json={"price": "2000.00"},  # передаем только цену
            headers={"Authorization": f"Bearer {specialist_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["title"] == "Старое"  # не изменилось
        assert float(resp.json()["price"]) == 2000.0

    @pytest.mark.asyncio
    async def test_update_service_null_validation(
        self, client, specialist_token, category
    ):
        """Явная передача null в title/category_id/price возвращает 422."""
        create_resp = client.post(
            "/specialists/services/me",
            json={"category_id": category.id, "title": "Услуга", "price": "1000.00"},
            headers={"Authorization": f"Bearer {specialist_token}"},
        )
        service_id = create_resp.json()["id"]

        resp = client.patch(
            f"/specialists/services/me/{service_id}",
            json={"title": None},  # явный null
            headers={"Authorization": f"Bearer {specialist_token}"},
        )
        assert resp.status_code == 422
