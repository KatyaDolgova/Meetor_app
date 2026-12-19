from src.config import settings
from src.services.llm.base import LLMClient
from src.services.llm.groq import GroqLLMClient
from src.services.llm.ollama import OllamaLLMClient


def get_llm_client(
    *,
    model: str | None = None,
    ollama_url: str | None = None,
    response_schema: dict[str, object] | None = None,
) -> LLMClient:
    if ollama_url is not None:
        return OllamaLLMClient(
            base_url=ollama_url,
            model=model if model is not None else "qwen3:4b",
            timeout=120.0,
            response_schema=response_schema,
        )

    if settings.LLM_BACKEND != "groq":
        raise ValueError(f"Неизвестный LLM_BACKEND: {settings.LLM_BACKEND}")

    api_key = settings.GROQ_API_KEY
    if api_key is None or not api_key.get_secret_value().strip():
        raise ValueError("Для клиента Groq задайте GROQ_API_KEY.")

    return GroqLLMClient(
        base_url=settings.LLM_BASE_URL,
        model=model if model is not None else settings.LLM_MODEL,
        api_key=api_key.get_secret_value(),
        timeout=settings.LLM_TIMEOUT_SECONDS,
    )
