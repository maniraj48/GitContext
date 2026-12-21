from __future__ import annotations

from pydantic import BaseModel, Field


class RepoCreate(BaseModel):
    url: str = Field(..., examples=["https://github.com/owner/example-repo"])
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


class SignupRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=8, max_length=200)


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str


class AuthResponse(BaseModel):
    token: str
    user: UserOut


class SettingsUpdate(BaseModel):
    # The user only picks a provider and pastes their key. Model and
    # base URL are decided by the backend per provider.
    provider: str = "Groq"
    api_key: str | None = None


class SettingsOut(BaseModel):
    provider: str
    model: str
    has_api_key: bool
    providers: list[str]


class SettingsTestOut(BaseModel):
    ok: bool
    message: str
