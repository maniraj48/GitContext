"""Hybrid retrieval: semantic (vector) + keyword (BM25), fused with RRF.

Vector search finds code that *means* the same thing as the question;
BM25 finds exact identifiers and error strings ("get_user_by_id",
"InvalidTokenError"). Reciprocal Rank Fusion merges both rankings
without needing comparable scores.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from .chunker import Chunk
from .embeddings import Embedder, tokenize
from .vector_store import VectorStore, chunk_id


@dataclass
class ScoredChunk:
    chunk: Chunk
    score: float


class BM25:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.doc_tokens = [
            tokenize(f"{c.path} {c.symbol or ''} {c.text}") for c in chunks
        ]
        self.doc_len = [len(t) for t in self.doc_tokens]
        self.avg_len = sum(self.doc_len) / len(self.doc_len) if chunks else 0
        self.term_freqs = [Counter(t) for t in self.doc_tokens]
        doc_freq: Counter = Counter()
        for tokens in self.doc_tokens:
            doc_freq.update(set(tokens))
        n = len(chunks)
        self.idf = {
            term: math.log(1 + (n - df + 0.5) / (df + 0.5))
            for term, df in doc_freq.items()
        }

    def search(self, query: str, limit: int) -> list[tuple[Chunk, float]]:
        query_terms = tokenize(query)
        scored: list[tuple[Chunk, float]] = []
        for i, chunk in enumerate(self.chunks):
            score = 0.0
            for term in query_terms:
                tf = self.term_freqs[i].get(term, 0)
                if not tf:
                    continue
                denom = tf + self.k1 * (
                    1 - self.b + self.b * self.doc_len[i] / (self.avg_len or 1)
                )
                score += self.idf.get(term, 0) * tf * (self.k1 + 1) / denom
            if score > 0:
                scored.append((chunk, score))
        return sorted(scored, key=lambda x: x[1], reverse=True)[:limit]


def rrf_fuse(
    rankings: list[list[tuple[Chunk, float]]], k: int = 60
) -> list[ScoredChunk]:
    """Merge ranked lists: score = sum of 1 / (k + rank) across lists."""
    fused: dict[str, ScoredChunk] = {}
    for ranking in rankings:
        for rank, (chunk, _score) in enumerate(ranking, start=1):
            cid = chunk_id(chunk)
            if cid not in fused:
                fused[cid] = ScoredChunk(chunk=chunk, score=0.0)
            fused[cid].score += 1.0 / (k + rank)
    return sorted(fused.values(), key=lambda s: s.score, reverse=True)


def hybrid_search(
    store: VectorStore,
    embedder: Embedder,
    repo_id: int,
    query: str,
    top_k: int = 6,
) -> list[ScoredChunk]:
    pool = max(top_k * 4, 20)
    query_vector = embedder.embed([query])[0]
    vector_hits = store.search(query_vector, repo_id, pool)
    keyword_hits = BM25(store.all_chunks(repo_id)).search(query, pool)
    return rrf_fuse([vector_hits, keyword_hits])[:top_k]
