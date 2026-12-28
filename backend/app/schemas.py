from __future__ import annotations

from pydantic import BaseModel, Field


class RepoCreate(BaseModel):
    url: str = Field(..., examples=["https://github.com/owner/example-repo"])
    branch: str | None = None
    force: bool = False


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
    progress_stage: str | None = None
    progress_current: int = 0
    progress_total: int = 0
    created_at: str
    updated_at: str


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, examples=["Where is login handled?"])
    top_k: int = Field(default=6, ge=1, le=20)
    chat_id: int | None = None  # history chat this question belongs to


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
    chat_id: int | None = None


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
    provider_models: dict[str, str] = {}


class SettingsOut(BaseModel):
    provider: str
    model: str
    has_api_key: bool
    providers: list[str]
    # The owner's own saved key, so it stays visible (masked) in Settings
    # instead of disappearing: providers show a key only once. Only ever
    # returned to the signed-in owner; stored encrypted at rest.
    api_key: str | None = None
    provider_models: dict[str, str] = {}


class SettingsTestRequest(BaseModel):
    # Test a key before saving: send provider + api_key. Both optional;
    # without them the saved key is tested instead.
    provider: str | None = None
    api_key: str | None = None
    provider_models: dict[str, str] = {}


class SettingsTestOut(BaseModel):
    ok: bool
    message: str


# --- Chat history (per user, per repo) -------------------------------------

class ChatCreate(BaseModel):
    repo_id: int


class ChatOut(BaseModel):
    id: int
    repo_id: int
    title: str
    created_at: str
    updated_at: str


class MessageOut(BaseModel):
    id: int
    role: str  # "user" | "assistant"
    content: str
    citations: list[Citation] = []
    mode: str | None = None
    created_at: str


class ChatDetailOut(ChatOut):
    messages: list[MessageOut] = []


class HistoryRepoOut(RepoOut):
    chats: list[ChatOut] = []
