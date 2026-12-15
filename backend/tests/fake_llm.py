from collections.abc import Iterable

from src.services.llm.base import LLMClient, LLMError, LLMResult


class FakeLLMClient(LLMClient):
    """Возвращает заданные результаты или ошибки по порядку, без сети."""

    def __init__(self, outcomes: Iterable[LLMResult | LLMError]) -> None:
        self._outcomes = iter(outcomes)
        self.calls: list[tuple[str, str]] = []

    def generate(self, instruction: str, text: str) -> LLMResult:
        self.calls.append((instruction, text))
        try:
            outcome = next(self._outcomes)
        except StopIteration:
            raise AssertionError("Неожиданный вызов языковой модели.") from None
        if isinstance(outcome, LLMError):
            raise outcome
        return outcome
