"""Embedding backends.

- HashingEmbedder: zero-dependency dev fallback so the scaffold runs
  immediately. Deterministic token hashing, L2-normalized.
- SentenceTransformerEmbedder: real semantic embeddings (same stack as
  Knowledge Vault AI). Enable with EMBEDDING_BACKEND=sentence-transformers.
  For code, a code-aware model works even better later.
"""
from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

from ..config import settings

_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for raw in _TOKEN.findall(text):
        tokens.append(raw.lower())
        # Split snake_case / camelCase so "getUserById" also matches "user".
        for part in re.split(r"_|(?<=[a-z])(?=[A-Z])", raw):
            if part:
                tokens.append(part.lower())
    return tokens


class Embedder(Protocol):
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashingEmbedder:
    def __init__(self, dim: int = settings.embedding_dim):
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            vec = [0.0] * self.dim
            for token in tokenize(text):
                digest = hashlib.md5(token.encode()).digest()
                idx = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                vec[idx] += sign
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([v / norm for v in vec])
        return vectors


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str = settings.embedding_model):
        from sentence_transformers import SentenceTransformer  # lazy import

        self._model = SentenceTransformer(model_name)
        self.dim = self._model.get_sentence_embedding_dimension()

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._model.encode(
            texts, normalize_embeddings=True, show_progress_bar=False
        ).tolist()


_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    global _embedder
    if _embedder is None:
        if settings.embedding_backend == "sentence-transformers":
            _embedder = SentenceTransformerEmbedder()
        else:
            _embedder = HashingEmbedder()
    return _embedder
