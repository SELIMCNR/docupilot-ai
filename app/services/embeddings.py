"""Optional OpenAI-compatible embeddings and vector utilities."""
from __future__ import annotations

import math
from typing import Any

import httpx


class EmbeddingProviderError(RuntimeError):
    """Raised when the configured embedding provider cannot return valid vectors."""


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


def embed_texts(texts: list[str], settings: Any, batch_size: int = 64) -> list[list[float]]:
    """Embed texts in deterministic batches using an OpenAI-compatible endpoint."""
    if not settings.embedding_api_key:
        raise EmbeddingProviderError("No embedding API key is configured.")
    if not texts:
        return []
    if batch_size < 1 or batch_size > 128:
        raise ValueError("Embedding batch size must be between 1 and 128.")
    endpoint = settings.embedding_base_url.rstrip("/") + "/embeddings"
    all_vectors: list[list[float]] = []
    expected_dimensions: int | None = None
    try:
        with httpx.Client(timeout=settings.embedding_timeout_seconds) as client:
            for start in range(0, len(texts), batch_size):
                batch = texts[start:start + batch_size]
                response = client.post(
                    endpoint,
                    headers={"Authorization": f"Bearer {settings.embedding_api_key}"},
                    json={"model": settings.embedding_model, "input": batch},
                )
                response.raise_for_status()
                data = response.json().get("data")
                if not isinstance(data, list) or len(data) != len(batch):
                    raise EmbeddingProviderError("The embedding provider returned an unexpected vector count.")
                ordered = sorted(data, key=lambda item: item.get("index", 0))
                vectors = []
                for item in ordered:
                    vector = item.get("embedding")
                    if not isinstance(vector, list) or not vector:
                        raise EmbeddingProviderError("The embedding provider returned an empty vector.")
                    values = [float(value) for value in vector]
                    if not all(math.isfinite(value) for value in values):
                        raise EmbeddingProviderError("The embedding provider returned a non-finite vector value.")
                    vectors.append(values)
                dimensions = len(vectors[0])
                if any(len(vector) != dimensions for vector in vectors):
                    raise EmbeddingProviderError("The embedding provider returned inconsistent vector dimensions.")
                if expected_dimensions is None:
                    expected_dimensions = dimensions
                elif dimensions != expected_dimensions:
                    raise EmbeddingProviderError("Embedding dimensions changed between request batches.")
                all_vectors.extend(vectors)
    except EmbeddingProviderError:
        raise
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        raise EmbeddingProviderError(
            "The embedding provider request failed. Check its endpoint, model, timeout and API key."
        ) from exc
    return all_vectors
