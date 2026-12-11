from __future__ import annotations

from pydantic import BaseModel, Field


class RepoCreate(BaseModel):
    url: str = Field(..., examples=["https://github.com/maniraj48/knowledge-vault-ai"])
    branch: str | None = None


class RepoOut(BaseModel):
    id: int
    url: str
    owner: str
    name: str
    branch: str | None = None
    head_sha: str | None = None
    status: str
    error: str | None = None
    files_indexed: int = 0
    chunks_indexed: int = 0
    commits_indexed: int = 0
    created_at: str
    updated_at: str


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, examples=["Where is login handled?"])
    top_k: int = Field(default=6, ge=1, le=20)


class Citation(BaseModel):
    path: str
    symbol: str | None = None
    chunk_type: str
    start_line: int | None = None
    end_line: int | None = None
    commit_sha: str | None = None
    url: str
    snippet: str


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    mode: str  # "llm" | "extractive"
