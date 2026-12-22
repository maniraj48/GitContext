"""Grounded chat: retrieve chunks, answer with citations.

If the signed-in user saved their own LLM API key (or a server
LLM_API_KEY is set), an OpenAI-compatible chat model writes the answer
from the retrieved chunks only, billed to that key. Otherwise an
extractive fallback lists
the most relevant code/commits so the scaffold works with zero keys.
Every answer carries citations linking to exact GitHub lines/commits.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from ..config import settings
from ..schemas import ChatResponse, Citation
from .chunker import Chunk
from .embeddings import get_embedder
from .hybrid_search import ScoredChunk, hybrid_search
from .vector_store import get_store


def citation_url(repo: dict, chunk: Chunk) -> str:
    base = f"https://github.com/{repo['owner']}/{repo['name']}"
    if chunk.chunk_type == "commit" and chunk.commit_sha:
        return f"{base}/commit/{chunk.commit_sha}"
    ref = chunk.commit_sha or repo.get("head_sha") or "HEAD"
    return f"{base}/blob/{ref}/{chunk.path}#L{chunk.start_line}-L{chunk.end_line}"


def _to_citation(repo: dict, chunk: Chunk) -> Citation:
    return Citation(
        path=chunk.path,
        symbol=chunk.symbol,
        chunk_type=chunk.chunk_type,
        start_line=chunk.start_line if chunk.chunk_type != "commit" else None,
        end_line=chunk.end_line if chunk.chunk_type != "commit" else None,
        commit_sha=chunk.commit_sha,
        url=citation_url(repo, chunk),
        snippet=chunk.text[:600],
    )


def _llm_answer(question: str, results: list[ScoredChunk],
                api_key: str, base_url: str, model: str) -> str:
    context = "\n\n".join(
        f"[{i}] {r.chunk.path} :: {r.chunk.symbol or r.chunk.chunk_type} "
        f"(lines {r.chunk.start_line}-{r.chunk.end_line}"
        f"{', commit ' + r.chunk.commit_sha[:10] if r.chunk.commit_sha else ''})\n"
        f"{r.chunk.text}"
        for i, r in enumerate(results, start=1)
    )
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content":
             "You answer questions about a codebase using ONLY the provided "
             "chunks. Cite sources inline as [1], [2]. If the chunks do not "
             "contain the answer, say so plainly. For 'why was this changed' "
             "questions, base the answer on commit chunks and say when the "
             "reason is not recorded in the commit history."},
            {"role": "user", "content": f"Chunks:\n{context}\n\nQuestion: {question}"},
        ],
        # No temperature: Gemini 3.x deprecates sampling parameters, and
        # the other providers are fine without it.
    }
    if stream:
        payload["stream"] = True
    return payload


def _llm_request(payload: dict, api_key: str, base_url: str):
    return urllib.request.Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "Accept": "application/json",
                 # Same Cloudflare/user-agent issue as the key test.
                 "User-Agent": "GitContext/0.1",
                 "Authorization": f"Bearer {api_key}"},
    )
    return request


def _llm_answer(question: str, results: list[ScoredChunk], api_key: str,
                base_url: str, model: str) -> str:
    request = _llm_request(_llm_payload(question, results, model),
                           api_key, base_url)
    with urllib.request.urlopen(request, timeout=60) as response:
        data = json.loads(response.read())
    return data["choices"][0]["message"]["content"]


def _llm_stream(question: str, results: list[ScoredChunk], api_key: str,
                base_url: str, model: str):
    """Yield answer text pieces from the provider's SSE stream."""
    request = _llm_request(
        _llm_payload(question, results, model, stream=True), api_key, base_url)
    with urllib.request.urlopen(request, timeout=120) as response:
        for raw in response:
            line = raw.decode("utf-8", "ignore").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                chunk = json.loads(data)
                piece = chunk["choices"][0]["delta"].get("content") or ""
            except Exception:
                continue
            if piece:
                yield piece


def _extractive_answer(question: str, results: list[ScoredChunk],
                       note: str | None = None) -> str:
    if not results:
        return ("I couldn't find anything relevant in the indexed code or "
                "commit history. Try naming a function, file, or feature.")
    header = note or ("Most relevant places in the codebase (add your own "
                      "LLM API key in Settings for written answers):")
    lines = [header, ""]
    for i, r in enumerate(results, start=1):
        c = r.chunk
        if c.chunk_type == "commit":
            lines.append(f"[{i}] Commit {c.commit_sha[:10]} — {c.symbol} "
                         f"({', '.join(c.metadata.get('files', [])[:3])})")
        else:
            lines.append(f"[{i}] {c.path} :: {c.symbol or c.chunk_type} "
                         f"(lines {c.start_line}-{c.end_line})")
    return "\n".join(lines)


def answer_question(repo: dict, question: str, top_k: int,
                    llm: dict | None = None) -> ChatResponse:
    """llm: optional {api_key, base_url, model} from the user's settings.
    Falls back to the server key, then to extractive answers."""
    embedder = get_embedder()
    store = get_store(embedder.dim)
    results = hybrid_search(store, embedder, repo["id"], question, top_k)
    citations = [_to_citation(repo, r.chunk) for r in results]
    api_key = (llm or {}).get("api_key") or settings.llm_api_key
    if api_key and results:
        try:
            return ChatResponse(
                answer=_llm_answer(
                    question, results, api_key,
                    (llm or {}).get("base_url") or settings.llm_base_url,
                    (llm or {}).get("model") or settings.llm_model,
                ),
                citations=citations, mode="llm")
        except Exception as exc:
            # Fall through to extractive, but say why instead of pretending
            # no key was added.
            provider = (llm or {}).get("provider") or "the LLM provider"
            reason = ""
            if isinstance(exc, urllib.error.HTTPError):
                try:
                    body = json.loads(exc.read() or b"{}")
                    reason = (body.get("error") or {}).get("message", "")
                except Exception:
                    pass
                reason = reason or f"HTTP {exc.code}"
            note = (f"Your saved {provider} key could not generate an answer"
                    + (f" ({reason})" if reason else "")
                    + ". Showing the most relevant places instead. "
                      "Use Test API key in Settings to check the key:")
            return ChatResponse(
                answer=_extractive_answer(question, results, note=note),
                citations=citations, mode="extractive")
    return ChatResponse(answer=_extractive_answer(question, results),
                        citations=citations, mode="extractive")


def stream_answer(repo: dict, question: str, top_k: int,
                  llm: dict | None = None):
    """Yield (kind, data) events: ("meta", {...}) first with citations
    and mode, then ("token", text) pieces, then ("done", full_answer).
    Falls back to a single extractive answer when no key / on error
    before any token arrives."""
    embedder = get_embedder()
    store = get_store(embedder.dim)
    results = hybrid_search(store, embedder, repo["id"], question, top_k)
    citations = [_to_citation(repo, r.chunk) for r in results]
    api_key = (llm or {}).get("api_key") or settings.llm_api_key
    if api_key and results:
        pieces: list[str] = []
        try:
            stream = _llm_stream(
                question, results, api_key,
                (llm or {}).get("base_url") or settings.llm_base_url,
                (llm or {}).get("model") or settings.llm_model)
            first = next(stream, None)
            if first is None:
                raise RuntimeError("empty stream")
            yield "meta", {"citations": citations, "mode": "llm"}
            pieces.append(first)
            yield "token", first
            for piece in stream:
                pieces.append(piece)
                yield "token", piece
            yield "done", "".join(pieces)
            return
        except Exception as exc:
            if pieces:  # partial answer already shown; finish with it
                yield "done", "".join(pieces)
                return
            provider = (llm or {}).get("provider") or "the LLM provider"
            reason = ""
            if isinstance(exc, urllib.error.HTTPError):
                try:
                    body = json.loads(exc.read() or b"{}")
                    reason = (body.get("error") or {}).get("message", "")
                except Exception:
                    pass
                reason = reason or f"HTTP {exc.code}"
            note = (f"Your saved {provider} key could not generate an answer"
                    + (f" ({reason})" if reason else "")
                    + ". Showing the most relevant places instead. "
                      "Use Test API key in Settings to check the key:")
            answer = _extractive_answer(question, results, note=note)
            yield "meta", {"citations": citations, "mode": "extractive"}
            yield "token", answer
            yield "done", answer
            return
    answer = _extractive_answer(question, results)
    yield "meta", {"citations": citations, "mode": "extractive"}
    yield "token", answer
    yield "done", answer
