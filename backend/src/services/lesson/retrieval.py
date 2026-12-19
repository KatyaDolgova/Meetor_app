from collections.abc import Callable
from itertools import batched
from math import sumprod

from src.services.lesson.chunking import chunk_passages, encode_passages

_EMBED_BATCH_SIZE = 16
_MATCH_COUNT = 3


def retrieve_passages(
    question: str,
    passages: dict[int, str],
    embed: Callable[[list[str]], list[list[float]]],
    max_chars: int,
) -> dict[int, str]:
    # Split oversized segments while keeping their original citation IDs.
    candidates = [
        (number, piece[number])
        for number, text in passages.items()
        for piece in chunk_passages([(number, text)], max_chars)
    ]
    (query,) = embed([question])
    scores: list[tuple[float, int, str]] = []
    for batch in batched(candidates, _EMBED_BATCH_SIZE):
        vectors = embed([text for _, text in batch])
        # Ollama returns unit-length vectors, so the dot product is cosine similarity.
        scores.extend(
            (sumprod(query, vector), number, text)
            for (number, text), vector in zip(batch, vectors, strict=True)
        )
    ranked = sorted(scores, key=lambda item: item[0], reverse=True)
    selected: dict[int, str] = {}
    for _, number, text in ranked:
        if number not in selected:
            candidate = {**selected, number: text}
            if len(encode_passages(candidate)) <= max_chars:
                selected = candidate
        if len(selected) == _MATCH_COUNT:
            break

    ids = list(passages)
    successors = dict(zip(ids, ids[1:]))
    for number in list(selected):
        neighbor = successors.get(number)
        if neighbor is not None and neighbor not in selected:
            candidate = {**selected, neighbor: passages[neighbor]}
            if len(encode_passages(candidate)) <= max_chars:
                selected = candidate
    return dict(sorted(selected.items()))
