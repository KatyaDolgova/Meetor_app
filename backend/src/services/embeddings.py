from math import isfinite

import httpx


class OllamaEmbeddings:
    def __init__(self, base_url: str, model: str) -> None:
        self._url = f"{base_url.rstrip('/')}/api/embed"
        self._model = model

    def __call__(self, texts: list[str]) -> list[list[float]]:
        try:
            response = httpx.post(
                self._url,
                json={"model": self._model, "input": texts, "truncate": False},
                timeout=120.0,
            )
            response.raise_for_status()
            vectors = response.json()["embeddings"]
            if (
                len(vectors) != len(texts)
                or not vectors[0]
                or any(
                    len(vector) != len(vectors[0])
                    or not all(isfinite(value) for value in vector)
                    for vector in vectors
                )
            ):
                raise ValueError("Invalid embeddings")
        except (httpx.HTTPError, IndexError, KeyError, TypeError, ValueError) as exc:
            raise ValueError("Не удалось получить эмбеддинги от Ollama.") from exc
        return vectors
