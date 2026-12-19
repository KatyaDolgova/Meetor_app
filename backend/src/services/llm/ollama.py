from httpx import HTTPStatusError, RequestError, TimeoutException, post

from src.services.llm.base import LLMError, LLMResult


class OllamaLLMClient:
    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout: float,
        response_schema: dict[str, object] | None = None,
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/api/chat"
        self._model = model
        self._timeout = timeout
        self._response_schema = response_schema

    def generate(self, instruction: str, text: str) -> LLMResult:
        try:
            response = post(
                self._url,
                json={
                    "model": self._model,
                    "messages": [
                        {"role": "system", "content": instruction},
                        {"role": "user", "content": text},
                    ],
                    "stream": False,
                    "format": self._response_schema
                    if self._response_schema is not None
                    else "json",
                    "think": False,
                },
                timeout=self._timeout,
            )
            response.raise_for_status()
        except TimeoutException:
            raise LLMError("Истекло время ожидания ответа Ollama.") from None
        except HTTPStatusError as exc:
            status_code = exc.response.status_code
            raise LLMError(
                f"Ollama вернула HTTP {status_code}.", status_code=status_code
            ) from None
        except RequestError:
            raise LLMError("Не удалось выполнить запрос к Ollama.") from None

        try:
            data = response.json()
            content = data["message"]["content"]
            model = data["model"]
        except (ValueError, KeyError, TypeError):
            raise LLMError("Ollama вернула ответ в неожиданном формате.") from None
        if not (
            isinstance(content, str) and content.strip() and isinstance(model, str)
        ):
            raise LLMError("Ollama вернула ответ в неожиданном формате.")

        return LLMResult(
            text=content,
            model=model,
            input_tokens=data.get("prompt_eval_count"),
            output_tokens=data.get("eval_count"),
        )
