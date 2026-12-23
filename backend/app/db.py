"""Database storage: PostgreSQL in production, SQLite locally.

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
    progress_stage TEXT,
    progress_current INTEGER NOT NULL DEFAULT 0,
    progress_total INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS user_settings (
    user_id INTEGER PRIMARY KEY REFERENCES users(id),
    provider TEXT NOT NULL DEFAULT 'OpenAI-compatible',
    model TEXT NOT NULL DEFAULT 'gpt-4o-mini',
    base_url TEXT NOT NULL DEFAULT 'https://api.openai.com/v1',
    api_key_encrypted TEXT,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS user_repos (
    user_id INTEGER NOT NULL REFERENCES users(id),
    repo_id INTEGER NOT NULL REFERENCES repos(id),
    added_at TEXT NOT NULL,
    PRIMARY KEY (user_id, repo_id)
);
CREATE TABLE IF NOT EXISTS chats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    repo_id INTEGER NOT NULL REFERENCES repos(id),
    title TEXT NOT NULL DEFAULT 'New chat',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL REFERENCES chats(id),
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    citations_json TEXT NOT NULL DEFAULT '[]',
    mode TEXT,
    created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_postgres() -> bool:
    return settings.database_url.startswith(("postgres://", "postgresql://"))


class _Cursor:
    def __init__(self, cur):
        self._cur = cur

    @property
    def rowcount(self):
        return self._cur.rowcount

    @property
    def lastrowid(self):
        row = self._cur.fetchone()
        return row["id"] if row else None

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def __iter__(self):
        return iter(self._cur.fetchall())


class _Conn:
    """Thin wrapper so the same queries run on SQLite and PostgreSQL.
    Translates ? placeholders and INSERT OR IGNORE for Postgres."""

    def __init__(self, raw, postgres: bool):
        self._raw = raw
        self._pg = postgres

    def execute(self, sql: str, params: tuple = ()) -> _Cursor:
        if self._pg:
            if "INSERT OR IGNORE" in sql:
                sql = sql.replace("INSERT OR IGNORE", "INSERT")
                sql = sql.rstrip() + " ON CONFLICT DO NOTHING"
            sql = sql.replace("?", "%s")
            cur = self._raw.cursor()
            cur.execute(sql, params)
            return _Cursor(cur)
        return _Cursor(self._raw.execute(sql, params))

    def executescript(self, script: str) -> None:
        if self._pg:
            script = script.replace(
                "INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
            with self._raw.cursor() as cur:
                cur.execute(script)
        else:
            self._raw.executescript(script)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is None:
                self._raw.commit()
            else:
                self._raw.rollback()
        finally:
            if self._pg and _pool is not None:
                _pool.putconn(self._raw)
            else:
                self._raw.close()
        return False


_pool = None


def _connect() -> _Conn:
    if _is_postgres():
        # Reuse pooled connections: opening a fresh TLS connection to
        # Neon on every request makes every click feel slow.
        global _pool
        if _pool is None:
            from psycopg.rows import dict_row
            from psycopg_pool import ConnectionPool

            _pool = ConnectionPool(
                settings.database_url, min_size=1, max_size=5,
                kwargs={"row_factory": dict_row}, open=True)
        return _Conn(_pool.getconn(), postgres=True)
    conn = sqlite3.connect(settings.db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA foreign_keys=ON")
    return _Conn(conn, postgres=False)


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(SCHEMA)
        if _is_postgres():
            return
        # Lightweight migration for progress columns on older databases.
        cols = {r[1] for r in conn.execute("PRAGMA table_info(repos)")}
        for name, ddl in (
            ("progress_stage", "TEXT"),
            ("progress_current", "INTEGER NOT NULL DEFAULT 0"),
            ("progress_total", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if name not in cols:
                conn.execute(f"ALTER TABLE repos ADD COLUMN {name} {ddl}")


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


# --- Users, sessions, settings -------------------------------------------

def create_user(name: str, email: str, password_hash: str) -> dict | None:
    """Returns the new user, or None if the email is already registered."""
    with _connect() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users (name, email, password_hash, created_at)"
                " VALUES (?, ?, ?, ?) RETURNING id",
                (name, email, password_hash, _now()),
            )
        except Exception:
            return None
        row = conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (cur.lastrowid,),
        ).fetchone()
    return dict(row)


def get_user_by_email(email: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
    return dict(row) if row else None


def create_session(token_hash: str, user_id: int, expires_at: str) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at, created_at)"
            " VALUES (?, ?, ?, ?)",
            (token_hash, user_id, expires_at, _now()),
        )


def get_user_by_session(token_hash: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT u.id, u.name, u.email, u.created_at FROM sessions s"
            " JOIN users u ON u.id = s.user_id"
            " WHERE s.token_hash = ? AND s.expires_at > ?",
            (token_hash, _now()),
        ).fetchone()
    return dict(row) if row else None


def delete_session(token_hash: str) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))


def get_user_settings(user_id: int) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM user_settings WHERE user_id = ?", (user_id,)
        ).fetchone()
    return dict(row) if row else None


def save_user_settings(user_id: int, provider: str, model: str,
                       base_url: str, api_key_encrypted: str | None) -> dict:
    with _connect() as conn:
        conn.execute(
            "INSERT INTO user_settings"
            " (user_id, provider, model, base_url, api_key_encrypted, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(user_id) DO UPDATE SET"
            " provider = excluded.provider, model = excluded.model,"
            " base_url = excluded.base_url,"
            " api_key_encrypted = COALESCE(excluded.api_key_encrypted,"
            "                              user_settings.api_key_encrypted),"
            " updated_at = excluded.updated_at",
            (user_id, provider, model, base_url, api_key_encrypted, _now()),
        )
    return get_user_settings(user_id)


def clear_user_api_key(user_id: int) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE user_settings SET api_key_encrypted = NULL, updated_at = ?"
            " WHERE user_id = ?",
            (_now(), user_id),
        )


# --- Chat history ----------------------------------------------------------

def link_user_repo(user_id: int, repo_id: int) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO user_repos (user_id, repo_id, added_at)"
            " VALUES (?, ?, ?)", (user_id, repo_id, _now()))


def list_user_repos(user_id: int) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT r.* FROM user_repos ur JOIN repos r ON r.id = ur.repo_id"
            " WHERE ur.user_id = ? ORDER BY ur.added_at DESC",
            (user_id,)).fetchall()
    return [dict(r) for r in rows]


def create_chat(user_id: int, repo_id: int) -> dict:
    link_user_repo(user_id, repo_id)
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO chats (user_id, repo_id, created_at, updated_at)"
            " VALUES (?, ?, ?, ?) RETURNING id",
            (user_id, repo_id, _now(), _now()))
        row = conn.execute("SELECT * FROM chats WHERE id = ?",
                           (cur.lastrowid,)).fetchone()
    return dict(row)


def get_chat(chat_id: int, user_id: int) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM chats WHERE id = ? AND user_id = ?",
            (chat_id, user_id)).fetchone()
    return dict(row) if row else None


def list_chats(user_id: int, repo_id: int) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM chats WHERE user_id = ? AND repo_id = ?"
            " ORDER BY updated_at DESC", (user_id, repo_id)).fetchall()
    return [dict(r) for r in rows]


def delete_chat(chat_id: int, user_id: int) -> bool:
    with _connect() as conn:
        conn.execute("DELETE FROM messages WHERE chat_id IN"
                     " (SELECT id FROM chats WHERE id = ? AND user_id = ?)",
                     (chat_id, user_id))
        cur = conn.execute("DELETE FROM chats WHERE id = ? AND user_id = ?",
                           (chat_id, user_id))
    return cur.rowcount > 0


def list_messages(chat_id: int) -> list[dict]:
    import json as _json
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM messages WHERE chat_id = ? ORDER BY id",
            (chat_id,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["citations"] = _json.loads(d.pop("citations_json") or "[]")
        out.append(d)
    return out


def add_message(chat_id: int, role: str, content: str,
                citations: list | None = None, mode: str | None = None) -> None:
    import json as _json
    with _connect() as conn:
        conn.execute(
            "INSERT INTO messages (chat_id, role, content, citations_json,"
            " mode, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (chat_id, role, content, _json.dumps(citations or []), mode, _now()))
        # First question becomes the chat title.
        if role == "user":
            conn.execute(
                "UPDATE chats SET title = CASE WHEN title = 'New chat'"
                " THEN ? ELSE title END, updated_at = ? WHERE id = ?",
                (content.strip()[:80], _now(), chat_id))
        else:
            conn.execute("UPDATE chats SET updated_at = ? WHERE id = ?",
                         (_now(), chat_id))


def remove_user_repo(user_id: int, repo_id: int) -> bool:
    """Remove a repo from the user's history panel, with their chats
    for it. The indexed repo itself stays for other users/guests."""
    with _connect() as conn:
        cur = conn.execute(
            "DELETE FROM user_repos WHERE user_id = ? AND repo_id = ?",
            (user_id, repo_id))
        if cur.rowcount == 0:
            return False
        conn.execute(
            "DELETE FROM messages WHERE chat_id IN "
            "(SELECT id FROM chats WHERE user_id = ? AND repo_id = ?)",
            (user_id, repo_id))
        conn.execute("DELETE FROM chats WHERE user_id = ? AND repo_id = ?",
                     (user_id, repo_id))
        return True
