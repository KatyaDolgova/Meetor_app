import json

import httpx
import pytest
from pydantic import SecretStr

from src.config import settings
from src.services.lesson.question_answering import ModelLessonAnswer
from src.services.llm import groq, ollama
from src.services.llm.base import LLMError, LLMResult
from src.services.llm.factory import get_llm_client
from tests.fake_llm import FakeLLMClient


def test_ollama_client_uses_local_json_chat_without_groq_key(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_API_KEY", None)
    schema = ModelLessonAnswer.model_json_schema()
    llm = get_llm_client(ollama_url="http://ollama.test:11434/", response_schema=schema)

    def handle_request(request):
        assert str(request.url) == "http://ollama.test:11434/api/chat"
        assert "Authorization" not in request.headers
        assert json.loads(request.content) == {
            "model": "qwen3:4b",
            "messages": [
                {"role": "system", "content": "Ответь по тексту."},
                {"role": "user", "content": "Текст урока."},
            ],
            "stream": False,
            "format": schema,
            "think": False,
        }
        return httpx.Response(
            200,
            json={
                "model": "qwen3:4b",
                "message": {"content": '{"answer": null}'},
                "prompt_eval_count": 15,
                "eval_count": 7,
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle_request)) as http_client:
        monkeypatch.setattr(ollama, "post", http_client.post)
        assert llm.generate("Ответь по тексту.", "Текст урока.") == LLMResult(
            '{"answer": null}', "qwen3:4b", 15, 7
        )


def test_ollama_client_reports_http_failure(monkeypatch):
    llm = get_llm_client(ollama_url="http://ollama.test:11434")
    with httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(503))
    ) as http_client:
        monkeypatch.setattr(ollama, "post", http_client.post)
        with pytest.raises(LLMError, match="Ollama.*503") as exc:
            llm.generate("Ответь по тексту.", "Текст урока.")

    assert exc.value.status_code == 503


@pytest.fixture
def llm(monkeypatch):
    monkeypatch.setattr(settings, "LLM_BACKEND", "groq")
    monkeypatch.setattr(settings, "LLM_BASE_URL", "https://llm.example.test/v1/")
    monkeypatch.setattr(settings, "LLM_MODEL", "configured-model")
    monkeypatch.setattr(settings, "LLM_TIMEOUT_SECONDS", 12.0)
    monkeypatch.setattr(settings, "GROQ_API_KEY", SecretStr("test-key"))
    return get_llm_client()


def test_client_sends_instruction_and_text_and_reads_usage(llm, monkeypatch):
    def handle_request(request):
        assert request.method == "POST"
        assert str(request.url) == "https://llm.example.test/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-key"
        assert request.extensions["timeout"]["read"] == 12.0
        assert json.loads(request.content) == {
            "model": "configured-model",
            "messages": [
                {"role": "system", "content": "Сделай конспект."},
                {"role": "user", "content": "Текст урока."},
            ],
        }
        return httpx.Response(
            200,
            json={
                "model": "resolved-model",
                "choices": [{"message": {"content": "Конспект урока."}}],
                "usage": {"prompt_tokens": 20, "completion_tokens": 5},
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle_request)) as http_client:
        monkeypatch.setattr(groq, "post", http_client.post)
        assert llm.generate("Сделай конспект.", "Текст урока.") == LLMResult(
            text="Конспект урока.",
            model="resolved-model",
            input_tokens=20,
            output_tokens=5,
        )


def test_client_accepts_response_without_usage(llm, monkeypatch):
    def handle_request(request):
        return httpx.Response(
            200,
            json={
                "model": "resolved-model",
                "choices": [{"message": {"content": "Конспект урока."}}],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle_request)) as http_client:
        monkeypatch.setattr(groq, "post", http_client.post)
        assert llm.generate("Сделай конспект.", "Текст урока.") == LLMResult(
            text="Конспект урока.", model="resolved-model"
        )


@pytest.mark.parametrize("status_code", [401, 429, 503])
def test_client_reports_status_without_provider_body(llm, monkeypatch, status_code):
    def handle_request(request):
        return httpx.Response(status_code, text="provider response")

    with httpx.Client(transport=httpx.MockTransport(handle_request)) as http_client:
        monkeypatch.setattr(groq, "post", http_client.post)
        with pytest.raises(LLMError, match=f"HTTP {status_code}") as error:
            llm.generate("Сделай конспект.", "Текст урока.")

    assert error.value.status_code == status_code
    assert "provider response" not in str(error.value)


def test_client_reports_timeout(llm, monkeypatch):
    def handle_request(request):
        raise httpx.ReadTimeout("timed out", request=request)

    with httpx.Client(transport=httpx.MockTransport(handle_request)) as http_client:
        monkeypatch.setattr(groq, "post", http_client.post)
        with pytest.raises(LLMError, match="Истекло время ожидания"):
            llm.generate("Сделай конспект.", "Текст урока.")


def test_client_rejects_response_without_a_choice(llm, monkeypatch):
    def handle_request(request):
        return httpx.Response(200, json={"model": "resolved-model", "choices": []})

    with httpx.Client(transport=httpx.MockTransport(handle_request)) as http_client:
        monkeypatch.setattr(groq, "post", http_client.post)
        with pytest.raises(LLMError, match="неожиданном формате"):
            llm.generate("Сделай конспект.", "Текст урока.")


def test_factory_reports_missing_key(monkeypatch):
    monkeypatch.setattr(settings, "LLM_BACKEND", "groq")
    monkeypatch.setattr(settings, "GROQ_API_KEY", None)

    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        get_llm_client()


def test_factory_rejects_unknown_backend(monkeypatch):
    monkeypatch.setattr(settings, "LLM_BACKEND", "unknown")

    with pytest.raises(ValueError, match="LLM_BACKEND"):
        get_llm_client()


def test_groq_model_can_be_switched_in_settings(llm, monkeypatch):
    main_model = "qwen/qwen3.8-27b"
    backup_model = "openai/gpt-oss-120b"
    requested_models = []

    def handle_request(request):
        model = json.loads(request.content)["model"]
        requested_models.append(model)
        if model == main_model:
            return httpx.Response(429)
        return httpx.Response(
            200,
            json={"model": model, "choices": [{"message": {"content": "Конспект."}}]},
        )

    with httpx.Client(transport=httpx.MockTransport(handle_request)) as http_client:
        monkeypatch.setattr(groq, "post", http_client.post)
        monkeypatch.setattr(settings, "LLM_MODEL", main_model)
        with pytest.raises(LLMError, match="HTTP 429"):
            get_llm_client().generate("Сделай конспект.", "Текст урока.")

        monkeypatch.setattr(settings, "LLM_MODEL", backup_model)
        result = get_llm_client().generate("Сделай конспект.", "Текст урока.")

    assert requested_models == [main_model, backup_model]
    assert result.model == backup_model


def test_fake_llm_returns_scripted_outcomes_and_records_calls():
    result = LLMResult(text="Конспект.", model="fake")
    error = LLMError("Лимит исчерпан.", status_code=429)
    client = FakeLLMClient([result, error])

    assert client.generate("Сделай конспект.", "Первая часть.") == result
    with pytest.raises(LLMError, match="Лимит исчерпан") as caught:
        client.generate("Сделай конспект.", "Вторая часть.")

    assert caught.value.status_code == 429
    assert client.calls == [
        ("Сделай конспект.", "Первая часть."),
        ("Сделай конспект.", "Вторая часть."),
    ]
