import json
from collections.abc import Iterable


def encode_passages(passages: dict[int, str]) -> str:
    return json.dumps(passages, ensure_ascii=False)


def chunk_passages(
    passages: Iterable[tuple[int, str]], max_chars: int
) -> list[dict[int, str]]:
    """Group ordered passages while preserving original segment numbers."""
    chunks: list[dict[int, str]] = []
    current: dict[int, str] = {}
    size = 2  # Outer JSON braces.

    for number, text in passages:
        entry_size = len(encode_passages({number: text})) - 2
        if current and (number in current or size + 2 + entry_size > max_chars):
            chunks.append(current)
            current, size = {}, 2

        # An oversized segment can span requests. Each slice keeps its source ID.
        while entry_size + 2 > max_chars:
            low, high = 1, min(len(text), max_chars)
            while low <= high:
                middle = (low + high) // 2
                if len(encode_passages({number: text[:middle]})) <= max_chars:
                    low = middle + 1
                else:
                    high = middle - 1
            if high == 0:
                raise ValueError("Лимит запроса слишком мал для фрагмента.")
            boundary = text.rfind(" ", high // 2, high) + 1 or high
            chunks.append({number: text[:boundary]})
            text = text[boundary:]
            entry_size = len(encode_passages({number: text})) - 2

        current[number] = text
        size += entry_size + (2 if len(current) > 1 else 0)

    if current:
        chunks.append(current)
    return chunks
