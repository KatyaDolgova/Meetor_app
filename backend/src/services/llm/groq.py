from httpx import HTTPStatusError, RequestError, TimeoutException, post

from src.services.llm.base import LLMError, LLMResult


class GroqLLMClient:
    def __init__(
        self, *, base_url: str, model: str, api_key: str, timeout: float
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self._model = model
        self._api_key = api_key
        self._timeout = timeout

    def generate(self, instruction: str, text: str) -> LLMResult:
        try:
            response = post(
                self._url,
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={
                    "model": self._model,
                    "messages": [
                        {"role": "system", "content": instruction},
                        {"role": "user", "content": text},
                    ],
                },
                timeout=self._timeout,
            )
            response.raise_for_status()
        except TimeoutException:
            raise LLMError("Истекло время ожидания ответа Groq.") from None
        except HTTPStatusError as exc:
            status_code = exc.response.status_code
            raise LLMError(
                f"Groq вернул HTTP {status_code}.", status_code=status_code
            ) from None
        except RequestError:
            raise LLMError("Не удалось выполнить запрос к Groq.") from None

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            model = data["model"]
            usage = data.get("usage") or {}
        except (ValueError, KeyError, IndexError, TypeError):
            raise LLMError("Groq вернул ответ в неожиданном формате.") from None

        if not (
            isinstance(content, str) and content.strip() and isinstance(model, str)
        ):
            raise LLMError("Groq вернул ответ в неожиданном формате.")
        if not isinstance(usage, dict):
            raise LLMError("Groq вернул статистику токенов в неожиданном формате.")

        return LLMResult(
            text=content,
            model=model,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
        )
