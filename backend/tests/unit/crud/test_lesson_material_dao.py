import pytest
import pytest_asyncio
from sqlalchemy.exc import IntegrityError

from src.models import LessonMaterialHide, LessonMaterialStatus, LessonMaterialType
from tests.utils import get_random_user_email, requires_postgres

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def material_lesson(store):
    owner = await store.user.add(email=get_random_user_email())
    lesson = await store.lesson.add(teacher_id=owner.id, title="Урок")
    return lesson


async def test_lesson_has_multiple_materials_and_pending_private_defaults(
    store, material_lesson
):
    first = await store.lesson_material.add(
        lesson_id=material_lesson.id,
        creator_id=material_lesson.teacher_id,
        type=LessonMaterialType.SUMMARY,
    )
    second = await store.lesson_material.add(
        lesson_id=material_lesson.id,
        creator_id=material_lesson.teacher_id,
        type=LessonMaterialType.SUMMARY,
    )
    content = {"question": "Что обсуждали?", "answer": "Материалы урока."}
    qa = await store.lesson_material.add(
        lesson_id=material_lesson.id,
        creator_id=material_lesson.teacher_id,
        type=LessonMaterialType.QA,
        status=LessonMaterialStatus.DONE,
        content=content,
        is_public=True,
    )
    qa = await store.lesson_material.update(qa.id, is_unpublished_by_owner=True)

    materials = await store.lesson_material.find_all(lesson_id=material_lesson.id)
    assert {material.id for material in materials} == {first.id, second.id, qa.id}
    assert first.status is LessonMaterialStatus.PENDING
    assert first.content is None
    assert first.is_public is False
    assert first.is_unpublished_by_owner is False
    assert qa.type is LessonMaterialType.QA
    assert qa.content == content
    assert qa.is_public is True
    assert qa.is_unpublished_by_owner is True


async def test_hide_is_unique_per_user_and_material(store, db_session, material_lesson):
    viewer = await store.user.add(email=get_random_user_email())
    material = await store.lesson_material.add(
        lesson_id=material_lesson.id,
        creator_id=material_lesson.teacher_id,
        type=LessonMaterialType.SUMMARY,
    )
    hide = await store.lesson_material_hide.add(
        user_id=material_lesson.teacher_id, material_id=material.id
    )
    other_hide = await store.lesson_material_hide.add(
        user_id=viewer.id, material_id=material.id
    )
    assert hide.id != other_hide.id

    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                LessonMaterialHide(
                    user_id=material_lesson.teacher_id, material_id=material.id
                )
            )
            await db_session.flush()

    await store.lesson_material_hide.delete(hide.id)
    remaining = await store.lesson_material_hide.find_all(material_id=material.id)
    assert [item.user_id for item in remaining] == [viewer.id]


@requires_postgres
async def test_lesson_deletion_cascades_to_materials_and_hides(store, material_lesson):
    material = await store.lesson_material.add(
        lesson_id=material_lesson.id,
        creator_id=material_lesson.teacher_id,
        type=LessonMaterialType.SUMMARY,
    )
    await store.lesson_material_hide.add(
        user_id=material_lesson.teacher_id, material_id=material.id
    )

    await store.lesson.delete(material_lesson.id)

    assert await store.lesson_material.find_all(lesson_id=material_lesson.id) == []
    assert await store.lesson_material_hide.find_all(material_id=material.id) == []


@requires_postgres
async def test_deleting_users_removes_their_materials_or_hides(store, material_lesson):
    creator = await store.user.add(email=get_random_user_email())
    viewer = await store.user.add(email=get_random_user_email())
    material = await store.lesson_material.add(
        lesson_id=material_lesson.id,
        creator_id=creator.id,
        type=LessonMaterialType.QA,
    )
    await store.lesson_material_hide.add(user_id=viewer.id, material_id=material.id)
    await store.lesson_material_hide.add(
        user_id=material_lesson.teacher_id, material_id=material.id
    )

    await store.user.delete(viewer.id)
    remaining = await store.lesson_material_hide.find_all(material_id=material.id)
    assert [item.user_id for item in remaining] == [material_lesson.teacher_id]

    await store.user.delete(creator.id)
    assert await store.lesson.check_exist(material_lesson.id)
    assert not await store.lesson_material.check_exist(material.id)
    assert await store.lesson_material_hide.find_all(material_id=material.id) == []
