"""Runtime settings, read from environment variables (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path = Path(os.getenv("GITCONTEXT_DATA_DIR", "data"))
    # PostgreSQL connection string (e.g. Neon/Supabase free tier).
    # When set, accounts/chats/repos live in Postgres and survive
    # restarts on ephemeral hosts. Unset = local SQLite file.
    database_url: str = os.getenv("DATABASE_URL", "")
    # "memory" runs with zero setup (persisted to a JSON file in data_dir).
    # Switch to "qdrant" for the real vector database.
    vector_backend: str = os.getenv("VECTOR_BACKEND", "memory")
    qdrant_url: str = os.getenv("QDRANT_URL", "http://localhost:6333")
    qdrant_collection: str = os.getenv("QDRANT_COLLECTION", "gitcontext_chunks")
    # "hashing" is a dependency-free dev embedder. Switch to
    # "sentence-transformers" for real semantic embeddings.
    embedding_backend: str = os.getenv("EMBEDDING_BACKEND", "hashing")
    embedding_model: str = os.getenv(
        "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )
    embedding_dim: int = int(os.getenv("EMBEDDING_DIM", "384"))
    max_file_bytes: int = int(os.getenv("MAX_FILE_BYTES", str(300 * 1024)))
    max_commits: int = int(os.getenv("MAX_COMMITS", "200"))
    # 0 = full clone (needed for commit-history questions).
    clone_depth: int = int(os.getenv("GIT_CLONE_DEPTH", "0"))
    # Optional OpenAI-compatible LLM. Without a key, chat falls back to an
    # extractive answer built from the retrieved chunks + citations.
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    llm_model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
    # Secret used to encrypt users' own LLM API keys at rest. If unset, a
    # random secret is generated into the data directory on first use.
    app_secret: str = os.getenv("APP_SECRET", "")

    @property
    def db_path(self) -> Path:
        return self.data_dir / "gitcontext.db"

    @property
    def repos_dir(self) -> Path:
        return self.data_dir / "repos"

    @property
    def memory_store_path(self) -> Path:
        return self.data_dir / "memory_store.json"


settings = Settings()
settings.data_dir.mkdir(parents=True, exist_ok=True)
settings.repos_dir.mkdir(parents=True, exist_ok=True)
