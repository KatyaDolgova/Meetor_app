from src.config import settings
from src.services.llm.base import LLMClient
from src.services.llm.groq import GroqLLMClient


def get_llm_client(*, model: str | None = None) -> LLMClient:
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
