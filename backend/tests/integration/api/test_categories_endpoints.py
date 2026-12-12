import uuid

import pytest_asyncio


def _uniq(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


@pytest_asyncio.fixture
async def seeded_categories(store):
    """Создаёт минимальный набор категорий для теста API (с уникальными slug)."""
    root_slug = _uniq("languages")
    child_slug = _uniq("english")
    root = await store.category.add(
        return_model=True, name="Языки", slug=root_slug, sort_order=10
    )
    await store.category.add(
        return_model=True,
        name="Английский",
        slug=child_slug,
        parent_id=root.id,
        sort_order=10,
    )
    await store.session.commit()
    return {"root_slug": root_slug, "child_slug": child_slug}


class TestCategoriesEndpoints:
    """Интеграционные тесты публичного API справочника категорий (Т-20)."""

    def test_list_categories_without_auth(self, client, seeded_categories):
        """Публичный эндпоинт доступен без токена и возвращает дерево."""
        root_slug = seeded_categories["root_slug"]
        child_slug = seeded_categories["child_slug"]

        response = client.get("/categories/")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

        by_slug = {c["slug"]: c for c in data}
        assert root_slug in by_slug
        assert by_slug[root_slug]["name"] == "Языки"
        assert [ch["slug"] for ch in by_slug[root_slug]["children"]] == [child_slug]
