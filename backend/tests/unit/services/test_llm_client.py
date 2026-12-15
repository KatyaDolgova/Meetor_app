import json

import httpx
import pytest
from pydantic import SecretStr

from src.config import settings
from src.services.llm import groq
from src.services.llm.base import LLMError, LLMResult
from src.services.llm.factory import get_llm_client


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
