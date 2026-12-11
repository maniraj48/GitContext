"""Vector storage: in-memory (zero setup) or Qdrant (real deployment).

Both expose the same interface so the indexer/search code never changes:
upsert / search / all_chunks / delete_repo / delete_paths.
"""
from __future__ import annotations

import json
import math
import uuid
from typing import Protocol

from ..config import settings
from .chunker import Chunk


def chunk_id(chunk: Chunk) -> str:
    key = "|".join([
        str(chunk.repo_id), chunk.path, chunk.chunk_type,
        chunk.symbol or "", str(chunk.start_line), str(chunk.end_line),
        chunk.commit_sha or "",
    ])
    return str(uuid.uuid5(uuid.NAMESPACE_URL, key))


class VectorStore(Protocol):
    def upsert(self, chunks: list[Chunk], vectors: list[list[float]]) -> None: ...
    def search(self, vector: list[float], repo_id: int,
               limit: int) -> list[tuple[Chunk, float]]: ...
    def all_chunks(self, repo_id: int) -> list[Chunk]: ...
    def delete_repo(self, repo_id: int) -> None: ...
    def delete_paths(self, repo_id: int, paths: list[str]) -> None: ...


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


class MemoryVectorStore:
    """Dev store persisted to a JSON file so restarts keep the index."""

    def __init__(self):
        self._items: dict[str, tuple[Chunk, list[float]]] = {}
        self._load()

    def _load(self) -> None:
        path = settings.memory_store_path
        if path.exists():
            try:
                for item in json.loads(path.read_text()):
                    chunk = Chunk.from_dict(item["chunk"])
                    self._items[chunk_id(chunk)] = (chunk, item["vector"])
            except (json.JSONDecodeError, KeyError, TypeError):
                self._items = {}

    def _save(self) -> None:
        data = [{"chunk": c.to_dict(), "vector": v}
                for c, v in self._items.values()]
        settings.memory_store_path.write_text(json.dumps(data))

    def upsert(self, chunks, vectors):
        for chunk, vector in zip(chunks, vectors):
            self._items[chunk_id(chunk)] = (chunk, vector)
        self._save()

    def search(self, vector, repo_id, limit):
        scored = [
            (chunk, _cosine(vector, vec))
            for chunk, vec in self._items.values()
            if chunk.repo_id == repo_id
        ]
        return sorted(scored, key=lambda x: x[1], reverse=True)[:limit]

    def all_chunks(self, repo_id):
        return [c for c, _ in self._items.values() if c.repo_id == repo_id]

    def delete_repo(self, repo_id):
        self._items = {k: v for k, v in self._items.items()
                       if v[0].repo_id != repo_id}
        self._save()

    def delete_paths(self, repo_id, paths):
        path_set = set(paths)
        self._items = {
            k: v for k, v in self._items.items()
            if not (v[0].repo_id == repo_id and v[0].path in path_set
                    and v[0].chunk_type != "commit")
        }
        self._save()


class QdrantVectorStore:
    """Qdrant-backed store. Enable with VECTOR_BACKEND=qdrant and run
    `docker compose up qdrant` (see docker-compose.yml)."""

    def __init__(self, dim: int):
        from qdrant_client import QdrantClient  # lazy import
        from qdrant_client.models import Distance, VectorParams

        self._client = QdrantClient(url=settings.qdrant_url)
        self._collection = settings.qdrant_collection
        if not self._client.collection_exists(self._collection):
            self._client.create_collection(
                collection_name=self._collection,
                vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
            )

    def _repo_filter(self, repo_id: int):
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        return Filter(must=[FieldCondition(
            key="repo_id", match=MatchValue(value=repo_id))])

    def upsert(self, chunks, vectors):
        from qdrant_client.models import PointStruct

        points = [
            PointStruct(id=chunk_id(c), vector=v, payload=c.to_dict())
            for c, v in zip(chunks, vectors)
        ]
        if points:
            self._client.upsert(collection_name=self._collection, points=points)

    def search(self, vector, repo_id, limit):
        hits = self._client.search(
            collection_name=self._collection, query_vector=vector,
            query_filter=self._repo_filter(repo_id), limit=limit,
        )
        return [(Chunk.from_dict(h.payload), h.score) for h in hits]

    def all_chunks(self, repo_id):
        chunks, offset = [], None
        while True:
            points, offset = self._client.scroll(
                collection_name=self._collection,
                scroll_filter=self._repo_filter(repo_id),
                limit=256, offset=offset, with_payload=True,
            )
            chunks.extend(Chunk.from_dict(p.payload) for p in points)
            if offset is None:
                return chunks

    def delete_repo(self, repo_id):
        self._client.delete(
            collection_name=self._collection,
            points_selector=self._repo_filter(repo_id),
        )

    def delete_paths(self, repo_id, paths):
        from qdrant_client.models import (
            FieldCondition, Filter, MatchAny, MatchValue,
        )

        self._client.delete(
            collection_name=self._collection,
            points_selector=Filter(must=[
                FieldCondition(key="repo_id", match=MatchValue(value=repo_id)),
                FieldCondition(key="path", match=MatchAny(any=paths)),
            ], must_not=[
                FieldCondition(key="chunk_type",
                               match=MatchValue(value="commit")),
            ]),
        )


_store: VectorStore | None = None


def get_store(dim: int) -> VectorStore:
    global _store
    if _store is None:
        if settings.vector_backend == "qdrant":
            _store = QdrantVectorStore(dim)
        else:
            _store = MemoryVectorStore()
    return _store
