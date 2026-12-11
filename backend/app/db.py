"""SQLite storage for repo metadata and indexing status.

Chunk vectors live in the vector store; this DB only tracks repos so the
API can report status and support incremental re-indexing by commit SHA.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS repos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL UNIQUE,
    owner TEXT NOT NULL,
    name TEXT NOT NULL,
    branch TEXT,
    head_sha TEXT,
    status TEXT NOT NULL DEFAULT 'pending',  -- pending|indexing|ready|error
    error TEXT,
    files_indexed INTEGER NOT NULL DEFAULT 0,
    chunks_indexed INTEGER NOT NULL DEFAULT 0,
    commits_indexed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(SCHEMA)


def create_or_get_repo(url: str, owner: str, name: str, branch: str | None) -> dict:
    with _connect() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO repos (url, owner, name, branch, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (url, owner, name, branch, _now(), _now()),
        )
        row = conn.execute("SELECT * FROM repos WHERE url = ?", (url,)).fetchone()
    return dict(row)


def get_repo(repo_id: int) -> dict | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM repos WHERE id = ?", (repo_id,)).fetchone()
    return dict(row) if row else None


def list_repos() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM repos ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def update_repo(repo_id: int, **fields) -> None:
    if not fields:
        return
    fields["updated_at"] = _now()
    assignments = ", ".join(f"{key} = ?" for key in fields)
    with _connect() as conn:
        conn.execute(
            f"UPDATE repos SET {assignments} WHERE id = ?",
            (*fields.values(), repo_id),
        )
