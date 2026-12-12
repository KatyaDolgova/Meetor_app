import uuid

import pytest


def _uniq(prefix: str) -> str:
    """Уникальный slug, чтобы не конфликтовать с seed-данными и другими тестами."""
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


class TestCategoryDAO:
    """Unit-тесты DAO справочника категорий (Т-20)."""

    @pytest.mark.asyncio
    async def test_get_tree_returns_roots_with_children(self, store):
        """get_tree возвращает корневые категории с подгруженными детьми."""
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

        tree = await store.category.get_tree()

        # Находим наш корень среди всех (могут быть seed-данные из других тестов)
        our_root = next(c for c in tree if c.slug == root_slug)
        assert [c.slug for c in our_root.children] == [child_slug]

    @pytest.mark.asyncio
    async def test_get_tree_orders_by_sort_order(self, store):
        """get_tree сортирует корневые категории по sort_order."""
        slug_a = _uniq("a")
        slug_b = _uniq("b")

        await store.category.add(
            return_model=True, name="B", slug=slug_b, sort_order=20
        )
        await store.category.add(
            return_model=True, name="A", slug=slug_a, sort_order=10
        )
        await store.session.commit()

        tree = await store.category.get_tree()

        # Берём только наши два slug'а — проверяем их относительный порядок
        filtered = [c.slug for c in tree if c.slug in {slug_a, slug_b}]
        assert filtered == [slug_a, slug_b]
