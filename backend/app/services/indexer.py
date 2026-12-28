"""Indexing pipeline: clone -> chunk -> embed -> store.

Two chunk families go into the same store, told apart by chunk_type:
code chunks (function/class/section/...) and commit chunks. That is what
lets one chat answer both "where is login handled?" and "why was this
function changed?".

Incremental sync compares the stored head SHA with the new HEAD and only
re-embeds changed files + new commits.
"""
from __future__ import annotations

from pathlib import Path

from .. import db
from . import repo_loader
from .chunker import Chunk, chunk_file
from .embeddings import get_embedder
from .vector_store import get_store

BATCH_SIZE = 64

import threading

_cancel_events: dict[int, threading.Event] = {}


class IndexingCancelled(Exception):
    pass


def has_index(repo_id: int) -> bool:
    """True if chunks for this repo are actually in the vector store.
    Status can say ready in the database while vectors were lost on a
    host restart; those repos must be re-indexed before chatting."""
    try:
        return len(get_store(get_embedder().dim).all_chunks(repo_id)) > 0
    except Exception:
        return False


def request_cancel(repo_id: int) -> bool:
    event = _cancel_events.get(repo_id)
    if event is None:
        return False
    event.set()
    return True


def _check(event) -> None:
    if event is not None and event.is_set():
        raise IndexingCancelled()


def _embed_and_store(store, embedder, chunks: list[Chunk],
                     repo_id: int | None = None, cancel_event=None) -> None:
    for start in range(0, len(chunks), BATCH_SIZE):
        _check(cancel_event)
        if repo_id is not None:
            db.update_repo(repo_id, progress_stage="embedding chunks",
                           progress_current=start,
                           progress_total=len(chunks))
        batch = chunks[start:start + BATCH_SIZE]
        # Prefix path + symbol so embeddings carry location context.
        texts = [f"{c.path} {c.symbol or ''}\n{c.text}" for c in batch]
        store.upsert(batch, embedder.embed(texts))


def _chunk_files(root: Path, rel_paths: list[str], repo_id: int,
                 head: str, cancel_event=None) -> list[Chunk]:
    chunks: list[Chunk] = []
    for rel in rel_paths:
        _check(cancel_event)
        source = repo_loader.read_file(root, Path(rel))
        if source is None:
            continue
        for chunk in chunk_file(rel, source):
            chunk.repo_id = repo_id
            chunk.commit_sha = head
            chunks.append(chunk)
    return chunks


def index_repo(repo_id: int, incremental: bool = False) -> None:
    """Run as a FastAPI background task; progress lands in the repos table."""
    repo = db.get_repo(repo_id)
    if repo is None:
        return
    cancel_event = threading.Event()
    _cancel_events[repo_id] = cancel_event
    db.update_repo(repo_id, status="indexing", error=None,
                   progress_stage="cloning repository",
                   progress_current=0, progress_total=0)
    try:
        embedder = get_embedder()
        store = get_store(embedder.dim)
        root = repo_loader.clone_or_update(repo["owner"], repo["name"],
                                           repo["branch"], cancel_event=cancel_event)
        head = repo_loader.head_sha(root)
        branch = repo_loader.current_branch(root)
        old_sha = repo["head_sha"] if incremental else None

        if old_sha and old_sha != head:
            changed, deleted = repo_loader.changed_files(root, old_sha, head)
            changed = [p for p in changed
                       if repo_loader.is_indexable(Path(p), 0)
                       and (root / p).exists()
                       and (root / p).stat().st_size <= 300 * 1024]
            store.delete_paths(repo_id, changed + deleted)
            code_chunks = _chunk_files(root, changed, repo_id, head, cancel_event)
            files_indexed = repo["files_indexed"]
            commits = repo_loader.read_commits(root, since_sha=old_sha)
        elif old_sha == head:
            db.update_repo(repo_id, status="ready", branch=branch)
            return  # already up to date
        else:
            store.delete_repo(repo_id)
            db.update_repo(repo_id, progress_stage="chunking files")
            rel_files = repo_loader.iter_indexable_files(root)
            code_chunks = _chunk_files(
                root, [str(p) for p in rel_files], repo_id, head, cancel_event)
            files_indexed = len(rel_files)
            commits = repo_loader.read_commits(root)

        commit_chunks = []
        for commit in commits:
            chunk = commit.to_chunk()
            chunk.repo_id = repo_id
            commit_chunks.append(chunk)

        _check(cancel_event)
        _embed_and_store(store, embedder, code_chunks + commit_chunks,
                         repo_id=repo_id, cancel_event=cancel_event)
        _check(cancel_event)
        _check(cancel_event)
        total_chunks = len(store.all_chunks(repo_id))
        db.update_repo(
            repo_id, status="ready", branch=branch, head_sha=head,
            files_indexed=files_indexed, chunks_indexed=total_chunks,
            commits_indexed=repo["commits_indexed"] + len(commits)
            if incremental else len(commits),
            progress_stage=None,
            progress_current=total_chunks, progress_total=total_chunks,
        )
    except (IndexingCancelled, repo_loader.GitCancelled):
        db.update_repo(repo_id, status="cancelled", error=None,
                       progress_stage=None, progress_current=0,
                       progress_total=0)
    except Exception as exc:  # surfaced via status endpoint, never swallowed
        db.update_repo(repo_id, status="error", error=str(exc)[:1000])
    finally:
        _cancel_events.pop(repo_id, None)
