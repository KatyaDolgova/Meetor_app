import json
from datetime import timedelta
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.config import settings
from src.crud import Store
from src.models.enums.lesson_materials import LessonMaterialStatus, LessonMaterialType
from src.models.enums.transcripts import TranscriptStatus
from src.schemas.lessons import SegmentSchema
from src.services.lesson import summary
from src.services.lesson.chunking import chunk_passages, encode_passages
from src.services.llm.base import LLMError, LLMResult
from src.tasks import summarize_lesson as task_module
from tests.fake_llm import FakeLLMClient
from tests.utils import get_random_user_email


def test_chunk_budget_preserves_numbers_and_oversized_text():
    source = 'слово "цитата" ' * 15
    chunks = chunk_passages([(3, source), (6, "Конец.")], 60)

    assert all(len(encode_passages(chunk)) <= 60 for chunk in chunks)
    assert "".join(chunk.get(3, "") for chunk in chunks) == source
    assert chunks[-1][6] == "Конец."


@pytest_asyncio.fixture
async def summary_job(store, db_session):
    owner = await store.user.add(email=get_random_user_email())
    lesson = await store.lesson.add(teacher_id=owner.id, title="Длинный урок")
    transcript = await store.lesson_transcript.add(
        lesson_id=lesson.id,
        status=TranscriptStatus.DONE,
        segments=[
            {"start": 1, "end": 10, "text": "Первая часть. " * 180},
            {"start": 10, "end": 20, "text": "Вторая часть. " * 180},
        ],
    )
    material = await store.lesson_material.add(
        lesson_id=lesson.id, creator_id=owner.id, type=LessonMaterialType.SUMMARY
    )
    await db_session.commit()
    return (
        async_sessionmaker(db_session.bind, expire_on_commit=False),
        material.id,
        transcript,
    )


def _result(number: int) -> LLMResult:
    text = json.dumps({"points": [{"text": f"Тезис {number}", "segment": number}]})
    return LLMResult(text, "model")


def test_assembly_reduces_full_batches_before_final_request(monkeypatch):
    budget = 80
    monkeypatch.setattr(
        summary, "MAX_DEMO_REQUEST_CHARS", len(summary.ASSEMBLY_INSTRUCTION) + budget
    )
    segments = {
        1: SegmentSchema(start=1, end=10, text="Первая часть."),
        2: SegmentSchema(start=10, end=20, text="Вторая часть."),
    }
    parts = [
        summary.ShortLessonSummary(
            points=[
                summary.SummaryPoint(text="а" * 55, segment=i, start=s.start, end=s.end)
            ],
            model="model",
            input_tokens=None,
            output_tokens=None,
        )
        for i, s in segments.items()
    ]
    client = FakeLLMClient([_result(1), _result(2), _result(2)])

    result = summary.assemble_summary(parts, segments, client.generate)

    assert [list(json.loads(text)) for _, text in client.calls] == [
        ["1"],
        ["2"],
        ["1", "2"],
    ]
    assert result.points[0].start == 10


@pytest.mark.asyncio
async def test_worker_saves_partial_result_and_resumes(summary_job, monkeypatch):
    session_maker, material_id, _ = summary_job
    quota = LLMError("Лимит", status_code=429)
    primary = FakeLLMClient([_result(1), quota])
    reserve = FakeLLMClient([quota])
    monkeypatch.setattr(settings, "LLM_MODEL", "primary")
    monkeypatch.setattr(settings, "LLM_FALLBACK_MODEL", "reserve")
    monkeypatch.setattr(
        task_module,
        "get_llm_client",
        lambda *, model=None: reserve if model else primary,
    )

    await task_module._process(session_maker, material_id)

    async with session_maker() as session:
        store = Store(session=session)
        paused = await store.lesson_material.find_by_id(material_id)
        assert paused.status is LessonMaterialStatus.FAILED
        assert paused.content is None
        assert paused.generation_progress["pause_reason"] == "rate_limit"
        assert len(paused.generation_progress["completed_parts"]) == 1
        assert (
            paused.generation_progress["completed_parts"][0]["points"][0]["start"] == 1
        )
        await store.lesson_material.update(
            material_id, status=LessonMaterialStatus.PENDING
        )
        await session.commit()

    resumed = FakeLLMClient([_result(2), _result(1)])
    monkeypatch.setattr(task_module, "get_llm_client", lambda: resumed)
    await task_module._process(session_maker, material_id)
    await task_module._process(session_maker, material_id)

    assert len(resumed.calls) == 2
    assert list(json.loads(resumed.calls[0][1])) == ["2"]
    assert list(json.loads(resumed.calls[1][1])) == ["1", "2"]
    async with session_maker() as session:
        finished = await Store(session=session).lesson_material.find_by_id(material_id)
        assert finished.status is LessonMaterialStatus.DONE
        assert len(finished.generation_progress["completed_parts"]) == 2
        assert finished.content["points"][0]["start"] == 1


@pytest.mark.asyncio
async def test_worker_does_not_resume_after_transcript_replacement(
    summary_job, monkeypatch
):
    session_maker, material_id, transcript = summary_job
    async with session_maker() as session:
        await Store(session=session).lesson_material.update(
            material_id,
            generation_progress={
                "transcript_updated_at": (
                    transcript.updated_at - timedelta(days=1)
                ).isoformat(),
                "completed_parts": [],
            },
        )
        await session.commit()
    monkeypatch.setattr(
        task_module, "get_llm_client", lambda: pytest.fail("Unexpected model call")
    )

    await task_module._process(session_maker, material_id)

    async with session_maker() as session:
        material = await Store(session=session).lesson_material.find_by_id(material_id)
        assert material.status is LessonMaterialStatus.FAILED
        assert "Транскрипт изменился" in material.error


@pytest.mark.asyncio
async def test_worker_ignores_missing_material(summary_job, monkeypatch):
    session_maker, _, _ = summary_job
    monkeypatch.setattr(
        task_module, "get_llm_client", lambda: pytest.fail("Unexpected model call")
    )
    await task_module._process(session_maker, uuid4())
