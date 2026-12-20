import uuid
from datetime import timedelta
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from main import app
from src.api import lessons
from src.config import settings
from src.core.db.redis_cache import RedisCache
from src.core.dependencies import get_any_user_id
from src.models.enums.lesson_materials import LessonMaterialStatus, LessonMaterialType
from src.models.enums.transcripts import TranscriptStatus
from src.services.lesson import lesson_service
from src.services.llm.base import LLMError, LLMResult
from src.tasks.summarize_lesson import summarize_lesson_task
from src.tasks.transcribe_lesson import transcribe_lesson_task
from tests.fake_llm import FakeLLMClient


@pytest.fixture(autouse=True)
def isolated_uploads(tmp_path, monkeypatch):
    """Аудио пишется во временную папку, задача Celery не уходит в брокер."""
    monkeypatch.setattr(settings, "LESSON_AUDIO_DIR", str(tmp_path))
    queued: list[str] = []
    monkeypatch.setattr(transcribe_lesson_task, "delay", queued.append)
    return queued


def _upload(client, name="lesson.mp3", content=b"fake-audio", title="Урок 1", **extra):
    return client.post(
        "/lessons/",
        data={"title": title, **extra},
        files={"file": (name, content, "audio/mpeg")},
    )


@pytest_asyncio.fixture
async def summary_lesson(store, specialist_id):
    lesson = await store.lesson.add(
        teacher_id=specialist_id, title="Урок для конспекта"
    )
    await store.lesson_transcript.add(
        lesson_id=lesson.id,
        status=TranscriptStatus.DONE,
        segments=[{"start": 5, "end": 8, "text": "Тема урока."}],
    )
    await store.session.commit()
    return lesson.id


@pytest.fixture
def question_dependencies(monkeypatch):
    redis = AsyncMock()
    redis.eval.side_effect = [(count, 54) for count in range(1, 7)]
    cache = RedisCache(redis)
    monkeypatch.setitem(app.dependency_overrides, lessons.get_cache, lambda: cache)
    monkeypatch.setattr(
        lesson_service,
        "OllamaEmbeddings",
        lambda *_: lambda texts: [[1.0]] * len(texts),
    )
    return redis


@pytest_asyncio.fixture
async def shared_question_lesson(store, summary_lesson, client_id):
    await store.lesson_participant.add(lesson_id=summary_lesson, user_id=client_id)
    await store.session.commit()
    return summary_lesson


@pytest_asyncio.fixture
async def ready_summary(store, shared_question_lesson, specialist_id):
    transcript = await store.lesson_transcript.find_one_or_none(
        lesson_id=shared_question_lesson
    )
    material = await store.lesson_material.add(
        lesson_id=shared_question_lesson,
        creator_id=specialist_id,
        type=LessonMaterialType.SUMMARY,
        status=LessonMaterialStatus.DONE,
        content={
            "points": [{"text": "Тема урока.", "segment": 1, "start": 5, "end": 8}]
        },
        generation_progress={
            "transcript_updated_at": transcript.updated_at.isoformat()
        },
    )
    await store.session.commit()
    return material.id


def test_summary_creator_can_publish_and_unpublish_for_participants(
    authed_specialist,
    specialist_id,
    client_id,
    summary_lesson,
    ready_summary,
    monkeypatch,
):
    base = f"/lessons/{summary_lesson}/summary"
    publication = f"{base}/{ready_summary}/publication"
    assert authed_specialist.get(f"{base}/job").json()["is_public"] is False

    monkeypatch.setitem(app.dependency_overrides, get_any_user_id, lambda: client_id)
    assert authed_specialist.get(f"{base}/publications").json() == []
    assert (
        authed_specialist.patch(publication, json={"is_public": True}).status_code
        == 404
    )

    monkeypatch.setitem(
        app.dependency_overrides, get_any_user_id, lambda: specialist_id
    )
    for _ in range(2):
        response = authed_specialist.patch(publication, json={"is_public": True})
        assert response.status_code == 200
        assert response.json()["is_public"] is True
    assert authed_specialist.get(f"{base}/job").json()["is_public"] is True
    assert authed_specialist.get(f"{base}/publications").json()[0]["is_own"] is True

    monkeypatch.setitem(app.dependency_overrides, get_any_user_id, lambda: client_id)
    assert authed_specialist.get(f"{base}/job").json() is None
    assert authed_specialist.get(f"{base}/publications").json() == [
        {
            "id": str(ready_summary),
            "creator_name": "T P",
            "is_own": False,
            "points": [{"text": "Тема урока.", "segment": 1, "start": 5.0, "end": 8.0}],
        }
    ]
    assert (
        authed_specialist.patch(publication, json={"is_public": False}).status_code
        == 404
    )

    monkeypatch.setitem(
        app.dependency_overrides, get_any_user_id, lambda: specialist_id
    )
    response = authed_specialist.patch(publication, json={"is_public": False})
    assert response.status_code == 200
    assert response.json()["is_public"] is False
    assert authed_specialist.get(f"{base}/job").json()["id"] == str(ready_summary)
    monkeypatch.setitem(app.dependency_overrides, get_any_user_id, lambda: client_id)
    assert authed_specialist.get(f"{base}/publications").json() == []


def test_summary_publications_hide_lesson_from_outsider(
    authed_specialist, specialist_id, summary_lesson, ready_summary, monkeypatch
):
    base = f"/lessons/{summary_lesson}/summary"
    publication = f"{base}/{ready_summary}/publication"
    assert (
        authed_specialist.patch(publication, json={"is_public": True}).status_code
        == 200
    )
    monkeypatch.setitem(
        app.dependency_overrides, get_any_user_id, lambda: specialist_id + 1000
    )
    assert authed_specialist.get(f"{base}/publications").status_code == 404
    assert (
        authed_specialist.patch(publication, json={"is_public": False}).status_code
        == 404
    )


@pytest.mark.asyncio
async def test_participant_can_publish_their_own_summary(
    authed_client,
    specialist_id,
    client_id,
    summary_lesson,
    ready_summary,
    store,
    monkeypatch,
):
    await store.lesson_material.update(ready_summary, creator_id=client_id)
    await store.session.commit()
    base = f"/lessons/{summary_lesson}/summary"
    publication = f"{base}/{ready_summary}/publication"
    response = authed_client.patch(publication, json={"is_public": True})
    assert response.status_code == 200
    assert response.json()["is_public"] is True
    monkeypatch.setitem(
        app.dependency_overrides, get_any_user_id, lambda: specialist_id
    )
    assert authed_client.get(f"{base}/publications").json()[0]["id"] == str(
        ready_summary
    )
    assert (
        authed_client.patch(publication, json={"is_public": False}).status_code == 404
    )


def test_unfinished_summary_cannot_be_published(
    authed_specialist, summary_lesson, paused_summary
):
    response = authed_specialist.patch(
        f"/lessons/{summary_lesson}/summary/{paused_summary}/publication",
        json={"is_public": True},
    )
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_old_summary_is_not_listed_after_transcript_changes(
    authed_specialist, summary_lesson, ready_summary, store
):
    base = f"/lessons/{summary_lesson}/summary"
    publication = f"{base}/{ready_summary}/publication"
    assert (
        authed_specialist.patch(publication, json={"is_public": True}).status_code
        == 200
    )
    assert len(authed_specialist.get(f"{base}/publications").json()) == 1

    transcript = await store.lesson_transcript.find_one_or_none(
        lesson_id=summary_lesson
    )
    transcript.updated_at += timedelta(seconds=1)
    await store.session.commit()

    assert authed_specialist.get(f"{base}/publications").json() == []
    assert (
        authed_specialist.patch(publication, json={"is_public": True}).status_code
        == 404
    )


def test_owner_can_ask_question(
    authed_specialist, summary_lesson, question_dependencies, monkeypatch
):
    llm = FakeLLMClient(
        [
            LLMResult(
                '{"answer":"Тема урока.","citations":[{"segment":1,"quote":"Тема урока."}]}',
                "fake",
            )
        ]
    )
    monkeypatch.setattr(lesson_service, "get_llm_client", lambda: llm)
    response = authed_specialist.post(
        f"/lessons/{summary_lesson}/questions", json={"question": "Какая тема?"}
    )
    assert response.status_code == 200
    assert response.json() == {
        "answer": "Тема урока.",
        "citations": [{"segment": 1, "quote": "Тема урока.", "start": 5.0, "end": 8.0}],
        "model": "fake",
    }


def test_participant_can_ask_question_and_get_empty_answer(
    authed_client, shared_question_lesson, question_dependencies, monkeypatch
):
    llm = FakeLLMClient([LLMResult('{"answer":null,"citations":[]}', "fake")])
    monkeypatch.setattr(lesson_service, "get_llm_client", lambda: llm)
    response = authed_client.post(
        f"/lessons/{shared_question_lesson}/questions", json={"question": "Какая дата?"}
    )
    assert response.status_code == 200
    assert response.json() == {"answer": None, "citations": [], "model": "fake"}


def test_question_hides_inaccessible_lesson(
    authed_client, summary_lesson, question_dependencies
):
    response = authed_client.post(
        f"/lessons/{summary_lesson}/questions", json={"question": "Какая тема?"}
    )
    assert response.status_code == 404
    question_dependencies.eval.assert_not_awaited()


def test_question_requires_ready_transcript(authed_specialist, question_dependencies):
    lesson_id = _upload(authed_specialist).json()["id"]
    response = authed_specialist.post(
        f"/lessons/{lesson_id}/questions", json={"question": "Какая тема?"}
    )
    assert response.status_code == 409
    question_dependencies.eval.assert_not_awaited()


def test_sixth_question_is_rate_limited(
    authed_specialist, specialist_id, summary_lesson, question_dependencies, monkeypatch
):
    llm = FakeLLMClient([LLMResult('{"answer":null,"citations":[]}', "fake")] * 5)
    monkeypatch.setattr(lesson_service, "get_llm_client", lambda: llm)
    url = f"/lessons/{summary_lesson}/questions"
    for _ in range(5):
        assert (
            authed_specialist.post(url, json={"question": "Какая дата?"}).status_code
            == 200
        )
    response = authed_specialist.post(url, json={"question": "Какая дата?"})
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "54"
    assert len(llm.calls) == 5
    assert question_dependencies.eval.await_args.args[2:] == (
        f"lesson-questions:rate:{specialist_id}",
        60,
    )


@pytest.mark.parametrize("question", [" ", "а" * 3500])
def test_question_requires_usable_input(
    authed_specialist, summary_lesson, question_dependencies, monkeypatch, question
):
    llm = FakeLLMClient([])
    monkeypatch.setattr(lesson_service, "get_llm_client", lambda: llm)
    response = authed_specialist.post(
        f"/lessons/{summary_lesson}/questions", json={"question": question}
    )
    assert response.status_code == 422
    assert llm.calls == []


def test_question_distinguishes_groq_quota(
    authed_specialist, summary_lesson, question_dependencies, monkeypatch
):
    llm = FakeLLMClient([LLMError("HTTP 429", status_code=429)])
    monkeypatch.setattr(lesson_service, "get_llm_client", lambda: llm)
    response = authed_specialist.post(
        f"/lessons/{summary_lesson}/questions", json={"question": "Какая тема?"}
    )
    assert response.status_code == 429
    assert "Квота Groq" in response.json()["detail"]


def test_question_reports_unavailable_ollama(
    authed_specialist, summary_lesson, question_dependencies, monkeypatch
):
    def unavailable_embeddings(texts):
        raise ValueError("Ollama unavailable")

    llm = FakeLLMClient([])
    monkeypatch.setattr(lesson_service, "get_llm_client", lambda: llm)
    monkeypatch.setattr(
        lesson_service, "OllamaEmbeddings", lambda *_: unavailable_embeddings
    )
    response = authed_specialist.post(
        f"/lessons/{summary_lesson}/questions", json={"question": "Какая тема?"}
    )
    assert response.status_code == 503
    assert "Ollama" in response.json()["detail"]
    assert llm.calls == []


def test_question_reports_an_invalid_provider_answer(
    authed_specialist, summary_lesson, question_dependencies, monkeypatch
):
    llm = FakeLLMClient([LLMResult("Не JSON", "fake")])
    monkeypatch.setattr(lesson_service, "get_llm_client", lambda: llm)
    response = authed_specialist.post(
        f"/lessons/{summary_lesson}/questions", json={"question": "Какая тема?"}
    )
    assert response.status_code == 502


def test_start_summary_job_reuses_existing_job(
    authed_specialist, summary_lesson, monkeypatch
):
    queued = []
    monkeypatch.setattr(summarize_lesson_task, "delay", queued.append)
    url = f"/lessons/{summary_lesson}/summary/job"

    assert authed_specialist.get(url).json() is None
    started = authed_specialist.post(url)
    assert started.status_code == 200
    job = started.json()
    assert job["status"] == "PENDING"
    assert authed_specialist.post(url).json() == job
    assert authed_specialist.get(url).json() == job
    assert queued == [job["id"]]


@pytest_asyncio.fixture
async def paused_summary(store, summary_lesson, specialist_id):
    transcript = await store.lesson_transcript.find_one_or_none(
        lesson_id=summary_lesson
    )
    material = await store.lesson_material.add(
        lesson_id=summary_lesson,
        creator_id=specialist_id,
        type=LessonMaterialType.SUMMARY,
        status=LessonMaterialStatus.FAILED,
        error="Лимит Groq исчерпан.",
        generation_progress={
            "transcript_updated_at": transcript.updated_at.isoformat(),
            "total_parts": 2,
            "completed_parts": [
                {
                    "index": 0,
                    "model": "primary",
                    "points": [
                        {"text": "Тема урока.", "segment": 1, "start": 5, "end": 8}
                    ],
                }
            ],
        },
    )
    await store.session.commit()
    return material.id


def test_resume_summary_job_keeps_completed_parts(
    authed_specialist, summary_lesson, paused_summary, monkeypatch
):
    queued = []
    monkeypatch.setattr(summarize_lesson_task, "delay", queued.append)
    url = f"/lessons/{summary_lesson}/summary/job"

    paused = authed_specialist.get(url).json()
    assert paused["can_resume"] is True
    assert paused["completed_parts"] == 1
    assert paused["total_parts"] == 2
    assert paused["points"][0]["start"] == 5

    resumed = authed_specialist.post(url).json()
    assert resumed["id"] == str(paused_summary)
    assert resumed["status"] == "PENDING"
    assert resumed["error"] is None
    assert resumed["points"] == paused["points"]
    assert queued == [str(paused_summary)]


def test_summary_job_hides_inaccessible_lesson(
    authed_client, summary_lesson, paused_summary
):
    url = f"/lessons/{summary_lesson}/summary/job"
    assert authed_client.get(url).status_code == 404
    assert authed_client.post(url).status_code == 404


def test_create_summary_returns_original_timestamps(
    authed_specialist, summary_lesson, monkeypatch
):
    llm = FakeLLMClient(
        [LLMResult('{"points":[{"text":"Тема урока.","segment":1}]}', "fake")]
    )
    monkeypatch.setattr(lessons, "get_llm_client", lambda: llm)

    response = authed_specialist.post(f"/lessons/{summary_lesson}/summary")

    assert response.status_code == 200
    assert response.json()["fallback_used"] is False
    assert response.json()["points"] == [
        {"text": "Тема урока.", "segment": 1, "start": 5.0, "end": 8.0}
    ]
    assert len(llm.calls) == 1


@pytest.mark.parametrize("backup_limited", [False, True])
def test_create_summary_tries_backup_on_rate_limit(
    authed_specialist, summary_lesson, monkeypatch, backup_limited
):
    monkeypatch.setattr(settings, "LLM_MODEL", "primary")
    monkeypatch.setattr(settings, "LLM_FALLBACK_MODEL", "backup")
    limited = LLMError("Лимит исчерпан.", status_code=429)
    primary = FakeLLMClient([limited])
    backup = FakeLLMClient(
        [
            limited
            if backup_limited
            else LLMResult('{"points":[{"text":"Тема урока.","segment":1}]}', "backup")
        ]
    )

    def get_client(*, model=None):
        assert model in (None, "backup")
        return backup if model else primary

    monkeypatch.setattr(lessons, "get_llm_client", get_client)

    response = authed_specialist.post(f"/lessons/{summary_lesson}/summary")

    assert len(primary.calls) == 1
    assert backup.calls == primary.calls
    if backup_limited:
        assert response.status_code == 429
        assert "Основная и запасная" in response.json()["detail"]
    else:
        assert response.status_code == 200
        assert response.json()["fallback_used"] is True
        assert response.json()["model"] == "backup"


def test_create_summary_requires_ready_transcript(authed_specialist):
    lesson_id = _upload(authed_specialist).json()["id"]
    assert authed_specialist.post(f"/lessons/{lesson_id}/summary").status_code == 409


def test_create_summary_hides_inaccessible_lesson(authed_client, summary_lesson):
    assert authed_client.post(f"/lessons/{summary_lesson}/summary").status_code == 404


def test_upload_creates_lesson_and_queues_transcription(
    authed_specialist, isolated_uploads, tmp_path
):
    resp = _upload(authed_specialist)

    assert resp.status_code == 201
    body = resp.json()
    assert body["title"] == "Урок 1"
    assert body["transcript_status"] == "PENDING"
    assert len(isolated_uploads) == 1
    saved = list(Path(tmp_path).iterdir())
    assert len(saved) == 1
    assert saved[0].read_bytes() == b"fake-audio"


def test_upload_saves_topic(authed_specialist):
    body = _upload(authed_specialist, topic="  унитарное и федеративное  ").json()

    assert body["topic"] == "унитарное и федеративное"
    assert authed_specialist.get(f"/lessons/{body['id']}").json()["topic"] == (
        "унитарное и федеративное"
    )


def test_upload_without_topic_leaves_it_empty(authed_specialist):
    assert _upload(authed_specialist).json()["topic"] is None
    assert _upload(authed_specialist, topic="   ").json()["topic"] is None


def test_model_options_are_listed(authed_specialist):
    resp = authed_specialist.get("/lessons/models")

    assert resp.status_code == 200
    options = resp.json()
    assert [o["id"] for o in options] == ["fast", "quality"]
    assert all(o["title"] and o["description"] for o in options)


@pytest.mark.parametrize("chosen", ["fast", "quality"])
def test_upload_uses_chosen_model(authed_specialist, chosen):
    body = _upload(authed_specialist, model=chosen).json()

    assert body["transcription_model"] == chosen
    assert authed_specialist.get(f"/lessons/{body['id']}").json()[
        "transcription_model"
    ] == (chosen)


def test_upload_without_model_uses_configured_default(authed_specialist, monkeypatch):
    assert _upload(authed_specialist).json()["transcription_model"] == "fast"

    monkeypatch.setattr(settings, "DEFAULT_TRANSCRIPTION_MODEL", "quality")

    assert _upload(authed_specialist).json()["transcription_model"] == "quality"


def test_upload_rejects_unknown_model(authed_specialist, isolated_uploads, tmp_path):
    resp = _upload(authed_specialist, model="huge")

    assert resp.status_code == 422
    assert isolated_uploads == []
    assert list(Path(tmp_path).iterdir()) == []


def test_upload_rejects_unsupported_format(
    authed_specialist, isolated_uploads, tmp_path
):
    resp = _upload(authed_specialist, name="notes.pdf")

    assert resp.status_code == 415
    assert isolated_uploads == []
    assert list(Path(tmp_path).iterdir()) == []


def test_upload_rejects_empty_file(authed_specialist, isolated_uploads, tmp_path):
    resp = _upload(authed_specialist, content=b"")

    assert resp.status_code == 422
    assert isolated_uploads == []
    assert list(Path(tmp_path).iterdir()) == []


def test_upload_rejects_too_large_file(
    authed_specialist, isolated_uploads, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "MAX_LESSON_UPLOAD_MB", 0)

    resp = _upload(authed_specialist)

    assert resp.status_code == 413
    assert isolated_uploads == []
    assert list(Path(tmp_path).iterdir()) == []


def test_get_lesson_returns_status(authed_specialist):
    lesson_id = _upload(authed_specialist).json()["id"]

    resp = authed_specialist.get(f"/lessons/{lesson_id}")

    assert resp.status_code == 200
    assert resp.json()["transcript_status"] == "PENDING"


def test_get_transcript_before_processing_has_no_segments(authed_specialist):
    lesson_id = _upload(authed_specialist).json()["id"]

    resp = authed_specialist.get(f"/lessons/{lesson_id}/transcript")

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "PENDING"
    assert body["segments"] == []


def test_unknown_lesson_returns_404(authed_specialist):
    assert authed_specialist.get(f"/lessons/{uuid.uuid4()}").status_code == 404


def test_other_users_lesson_is_hidden(authed_specialist, specialist_id):
    lesson_id = _upload(authed_specialist).json()["id"]

    # Дальше запросы идут от имени другого пользователя; override снимает authed_specialist.
    app.dependency_overrides[get_any_user_id] = lambda: specialist_id + 1000

    assert authed_specialist.get(f"/lessons/{lesson_id}").status_code == 404
    assert authed_specialist.get(f"/lessons/{lesson_id}/transcript").status_code == 404


def test_list_returns_own_lessons_with_status(authed_specialist):
    first = _upload(authed_specialist, title="Урок A").json()["id"]
    second = _upload(authed_specialist, title="Урок B").json()["id"]

    resp = authed_specialist.get("/lessons/")

    assert resp.status_code == 200
    by_id = {lesson["id"]: lesson for lesson in resp.json()}
    assert set(by_id) == {first, second}
    assert by_id[first]["title"] == "Урок A"
    assert by_id[first]["transcript_status"] == "PENDING"


def test_list_hides_other_users_lessons(authed_specialist, specialist_id):
    lesson_id = _upload(authed_specialist).json()["id"]

    app.dependency_overrides[get_any_user_id] = lambda: specialist_id + 1000

    ids = [lesson["id"] for lesson in authed_specialist.get("/lessons/").json()]
    assert lesson_id not in ids


def test_list_is_paginated(authed_specialist):
    for n in range(3):
        _upload(authed_specialist, title=f"Урок {n}")

    first_page = authed_specialist.get("/lessons/?limit=2").json()
    second_page = authed_specialist.get("/lessons/?limit=2&offset=2").json()

    assert len(first_page) == 2
    assert len(second_page) == 1
    assert not {lesson["id"] for lesson in first_page} & {
        lesson["id"] for lesson in second_page
    }


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1"])
def test_list_rejects_bad_pagination(authed_specialist, query):
    assert authed_specialist.get(f"/lessons/?{query}").status_code == 422


def test_retry_requeues_the_transcription(authed_specialist, isolated_uploads):
    lesson_id = _upload(authed_specialist).json()["id"]
    assert len(isolated_uploads) == 1

    resp = authed_specialist.post(f"/lessons/{lesson_id}/retry")

    assert resp.status_code == 200
    assert resp.json()["transcript_status"] == "PENDING"
    assert len(isolated_uploads) == 2


def test_retry_can_choose_another_variant(authed_specialist):
    lesson_id = _upload(authed_specialist, model="fast").json()["id"]

    resp = authed_specialist.post(
        f"/lessons/{lesson_id}/retry", json={"model": "quality"}
    )

    assert resp.status_code == 200
    assert resp.json()["transcription_model"] == "quality"
    got = authed_specialist.get(f"/lessons/{lesson_id}").json()
    assert got["transcription_model"] == "quality"


def test_retry_rejects_unknown_variant(authed_specialist, isolated_uploads):
    lesson_id = _upload(authed_specialist).json()["id"]

    resp = authed_specialist.post(f"/lessons/{lesson_id}/retry", json={"model": "huge"})

    assert resp.status_code == 422
    assert len(isolated_uploads) == 1


def test_retry_of_unknown_lesson_returns_404(authed_specialist):
    assert authed_specialist.post(f"/lessons/{uuid.uuid4()}/retry").status_code == 404


def test_retry_of_other_users_lesson_returns_404(authed_specialist, specialist_id):
    lesson_id = _upload(authed_specialist).json()["id"]
    app.dependency_overrides[get_any_user_id] = lambda: specialist_id + 1000

    assert authed_specialist.post(f"/lessons/{lesson_id}/retry").status_code == 404
