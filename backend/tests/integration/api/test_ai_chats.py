from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from main import app
from src.core.db.redis_cache import RedisCache, get_cache
from src.core.dependencies import get_any_user_id
from src.models.enums.transcripts import TranscriptStatus
from src.services.lesson import lesson_service
from src.services.llm.base import LLMResult
from tests.fake_llm import FakeLLMClient


@pytest_asyncio.fixture
async def lesson_for_chat(store, specialist_id, client_id):
    lesson = await store.lesson.add(
        teacher_id=specialist_id, title="Теория государства"
    )
    await store.lesson_transcript.add(
        lesson_id=lesson.id,
        status=TranscriptStatus.DONE,
        segments=[{"start": 31.6, "end": 59, "text": "Унитарное и федеративное."}],
    )
    await store.lesson_participant.add(lesson_id=lesson.id, user_id=client_id)
    await store.session.commit()
    return lesson.id


@pytest.fixture
def chat_provider(monkeypatch):
    llm = FakeLLMClient(
        [
            LLMResult(
                '{"answer":"Унитарное и федеративное.",'
                '"citations":[{"segment":1,"quote":"Унитарное и федеративное."}]}',
                "test-model",
            ),
            LLMResult('{"answer":null,"citations":[]}', "test-model"),
        ]
    )
    cache = RedisCache(AsyncMock())
    cache.redis.eval.return_value = (1, 60)
    monkeypatch.setitem(app.dependency_overrides, get_cache, lambda: cache)
    monkeypatch.setattr(lesson_service, "get_llm_client", lambda: llm)
    monkeypatch.setattr(
        lesson_service,
        "OllamaEmbeddings",
        lambda *_: lambda texts: [[1.0]] * len(texts),
    )
    return llm


def create_chat(client, lesson_id):
    response = client.post("/ai-chats", json={"lesson_id": str(lesson_id)})
    assert response.status_code == 201
    return response.json()


def test_chat_history_persists_without_regeneration(
    authed_client, lesson_for_chat, chat_provider
):
    chat = create_chat(authed_client, lesson_for_chat)
    assert chat["title"] == "Теория государства"
    assert chat["history"] == []
    assert chat["sources"][0]["lesson_id"] == str(lesson_for_chat)
    assert chat["sources"][0]["is_available"] is True
    url = f"/ai-chats/{chat['id']}"
    first = authed_client.post(f"{url}/questions", json={"question": " Какие формы? "})
    assert first.status_code == 201
    answer = first.json()
    assert answer["question"] == "Какие формы?"
    assert answer["answer"] == "Унитарное и федеративное."
    assert answer["citations"][0]["start"] == 31.6
    assert answer["lesson_id"] == str(lesson_for_chat)
    second = authed_client.post(f"{url}/questions", json={"question": "Какая дата?"})
    assert second.status_code == 201
    assert second.json()["answer"] is None
    assert authed_client.get(url).json()["history"] == [answer, second.json()]
    assert [row["id"] for row in authed_client.get("/ai-chats").json()] == [chat["id"]]
    assert len(chat_provider.calls) == 2


def test_other_lesson_participants_cannot_open_private_chat(
    authed_client, lesson_for_chat, specialist_id, monkeypatch, chat_provider
):
    chat = create_chat(authed_client, lesson_for_chat)
    url = f"/ai-chats/{chat['id']}"
    monkeypatch.setitem(
        app.dependency_overrides, get_any_user_id, lambda: specialist_id
    )
    assert authed_client.get("/ai-chats").json() == []
    assert authed_client.get(url).status_code == 404
    assert (
        authed_client.post(f"{url}/questions", json={"question": "Тема?"}).status_code
        == 404
    )
    assert not chat_provider.calls


@pytest.mark.asyncio
async def test_revoked_source_keeps_history_and_blocks_new_questions(
    authed_client, client_id, store, lesson_for_chat, chat_provider
):
    chat = create_chat(authed_client, lesson_for_chat)
    url = f"/ai-chats/{chat['id']}"
    answer = authed_client.post(f"{url}/questions", json={"question": "Какие формы?"})
    assert answer.status_code == 201
    await store.lesson_participant.remove(lesson_for_chat, client_id)
    await store.session.commit()

    response = authed_client.get(url)
    assert response.status_code == 200
    detail = response.json()
    assert detail["sources"][0]["is_available"] is False
    assert detail["sources"][0]["lesson_id"] is None
    assert detail["history"][0]["answer"] == answer.json()["answer"]
    assert detail["history"][0]["citations"] == answer.json()["citations"]
    assert detail["history"][0]["lesson_id"] is None
    assert (
        authed_client.post(
            f"{url}/questions", json={"question": "Ещё вопрос?"}
        ).status_code
        == 409
    )
    assert len(chat_provider.calls) == 1


@pytest.mark.asyncio
async def test_changed_transcript_disables_old_citation_links(
    authed_client, store, lesson_for_chat, chat_provider
):
    chat = create_chat(authed_client, lesson_for_chat)
    url = f"/ai-chats/{chat['id']}"
    assert (
        authed_client.post(
            f"{url}/questions", json={"question": "Какие формы?"}
        ).status_code
        == 201
    )
    transcript = await store.lesson_transcript.find_one_or_none(
        lesson_id=lesson_for_chat
    )
    transcript.updated_at += timedelta(seconds=1)
    await store.session.commit()
    detail = authed_client.get(url).json()
    assert detail["sources"][0]["is_available"] is True
    assert detail["history"][0]["lesson_id"] is None


def test_chat_creation_needs_lesson_access(
    authed_client, lesson_for_chat, specialist_id, monkeypatch
):
    monkeypatch.setitem(
        app.dependency_overrides, get_any_user_id, lambda: specialist_id + 1000
    )
    assert (
        authed_client.post(
            "/ai-chats", json={"lesson_id": str(lesson_for_chat)}
        ).status_code
        == 404
    )
