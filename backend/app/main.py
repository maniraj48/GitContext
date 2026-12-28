"""GitContext API — chat with any GitHub codebase.

Run:  uvicorn app.main:app --reload   (from backend/)
Docs: http://localhost:8000/docs
"""
from __future__ import annotations

from fastapi.responses import StreamingResponse
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import db
from .schemas import (AuthResponse, ChatCreate, ChatDetailOut, ChatOut,
                      ChatRequest, ChatResponse, HistoryRepoOut, LoginRequest,
                      RepoCreate, RepoOut, SettingsOut, SettingsTestOut,
                      SettingsTestRequest, SettingsUpdate, SignupRequest,
                      UserOut)
from .services import auth, providers, repo_loader
from .services.chat import answer_question, stream_answer
from .services.indexer import has_index, index_repo, request_cancel

app = FastAPI(title="GitContext", version="0.1.0",
              description="Ask questions about a GitHub repo; answers cite "
                          "exact files, lines, and commits.")
import os
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse

# Comma-separated frontend origins allowed to call the API.
# Local dev is always allowed; set CORS_ORIGINS in production,
# e.g. CORS_ORIGINS=https://gitcontext.example.com
_cors_origins = ["http://localhost:5173"] + [
    o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Simple per-IP rate limit on expensive/abusable endpoints
# (repo indexing clones code; auth endpoints invite brute force).
_RATE_LIMITS = {("POST", "/repos"): (10, 3600),
                ("POST", "/auth/login"): (20, 600),
                ("POST", "/auth/signup"): (10, 3600)}
_rate_hits: dict[tuple, deque] = defaultdict(deque)


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    limit = _RATE_LIMITS.get((request.method, request.url.path))
    if limit is not None:
        max_hits, window = limit
        key = (request.client.host if request.client else "unknown",
               request.method, request.url.path)
        now = time.time()
        hits = _rate_hits[key]
        while hits and hits[0] < now - window:
            hits.popleft()
        if len(hits) >= max_hits:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Try again later."})
        hits.append(now)
    return await call_next(request)


@app.on_event("startup")
def startup() -> None:
    db.init_db()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "database": "postgres" if db._is_postgres() else "sqlite"}


# --- Accounts --------------------------------------------------------------

def _bearer_user(authorization: str | None) -> dict | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    return db.get_user_by_session(auth.hash_token(authorization[7:].strip()))


def current_user(authorization: str | None = Header(default=None)) -> dict:
    user = _bearer_user(authorization)
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in to continue")
    return user


def optional_user(authorization: str | None = Header(default=None)) -> dict | None:
    return _bearer_user(authorization)


def _start_session(user: dict) -> AuthResponse:
    token = auth.new_session_token()
    db.create_session(auth.hash_token(token), user["id"], auth.session_expiry())
    return AuthResponse(token=token, user=UserOut(**user))


@app.post("/auth/signup", response_model=AuthResponse, status_code=201)
def signup(payload: SignupRequest) -> AuthResponse:
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=422, detail="Enter a valid email address")
    user = db.create_user(payload.name.strip(), email,
                          auth.hash_password(payload.password))
    if user is None:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists. Sign in instead.")
    return _start_session(user)


@app.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest) -> AuthResponse:
    user = db.get_user_by_email(payload.email.strip().lower())
    if user is None or not auth.verify_password(payload.password,
                                                user["password_hash"]):
        raise HTTPException(status_code=401,
                            detail="Email or password is incorrect")
    return _start_session({k: user[k] for k in ("id", "name", "email", "created_at")})


@app.post("/auth/logout")
def logout(authorization: str | None = Header(default=None)) -> dict:
    if authorization and authorization.lower().startswith("bearer "):
        db.delete_session(auth.hash_token(authorization[7:].strip()))
    return {"status": "signed out"}


@app.get("/auth/me", response_model=UserOut)
def me(user: dict = Depends(current_user)) -> dict:
    return user


# --- Per-user LLM settings (bring your own key) ----------------------------

def _settings_out(row: dict | None) -> SettingsOut:
    provider = row["provider"] if row else providers.DEFAULT_PROVIDER
    config = providers.provider_config(provider) or {}
    key = None
    if row and row["api_key_encrypted"]:
        key = auth.decrypt_api_key(row["api_key_encrypted"])
    return SettingsOut(
        provider=provider,
        model=config.get("model", ""),
        has_api_key=bool(row and row["api_key_encrypted"]),
        providers=list(providers.PROVIDERS),
        api_key=key,
        provider_models={name: cfg["model"]
                         for name, cfg in providers.PROVIDERS.items()},
    )


@app.get("/settings", response_model=SettingsOut)
def get_settings(user: dict = Depends(current_user)) -> SettingsOut:
    return _settings_out(db.get_user_settings(user["id"]))


@app.put("/settings", response_model=SettingsOut)
def update_settings(payload: SettingsUpdate,
                    user: dict = Depends(current_user)) -> SettingsOut:
    config = providers.provider_config(payload.provider)
    if config is None:
        raise HTTPException(
            status_code=422,
            detail="Pick one of: " + ", ".join(providers.PROVIDERS))
    existing = db.get_user_settings(user["id"])
    if (existing and existing["provider"] != payload.provider
            and not (payload.api_key and payload.api_key.strip())):
        raise HTTPException(
            status_code=422,
            detail=f"Paste your {payload.provider} API key. The saved key "
                   f"belongs to {existing['provider']} and will not work here.")
    encrypted = (auth.encrypt_api_key(payload.api_key.strip())
                 if payload.api_key and payload.api_key.strip() else None)
    row = db.save_user_settings(
        user["id"], payload.provider, config["model"], config["base_url"],
        encrypted)
    return _settings_out(row)


@app.post("/settings/test", response_model=SettingsTestOut)
def test_settings(payload: SettingsTestRequest | None = None,
                  user: dict = Depends(current_user)) -> SettingsTestOut:
    """Check an API key with its provider.

    With provider + api_key in the body, the typed key is tested before
    saving and nothing is stored. Without them, the saved key is tested.
    """
    if payload and payload.api_key and payload.api_key.strip():
        provider = payload.provider or providers.DEFAULT_PROVIDER
        if providers.provider_config(provider) is None:
            return SettingsTestOut(
                ok=False,
                message="Pick one of: " + ", ".join(providers.PROVIDERS))
        ok, message = providers.test_api_key(provider, payload.api_key.strip())
        return SettingsTestOut(ok=ok, message=message)
    row = db.get_user_settings(user["id"])
    if not row or not row["api_key_encrypted"]:
        return SettingsTestOut(
            ok=False, message="Enter an API key first, then test it.")
    key = auth.decrypt_api_key(row["api_key_encrypted"])
    if not key:
        return SettingsTestOut(
            ok=False, message="Saved key could not be read. Save it again.")
    ok, message = providers.test_api_key(row["provider"], key)
    return SettingsTestOut(ok=ok, message=message)


@app.delete("/settings/api-key", response_model=SettingsOut)
def delete_api_key(user: dict = Depends(current_user)) -> SettingsOut:
    db.clear_user_api_key(user["id"])
    return _settings_out(db.get_user_settings(user["id"]))


@app.post("/repos", response_model=RepoOut, status_code=202)
def create_repo(payload: RepoCreate, background: BackgroundTasks,
                user: dict | None = Depends(optional_user)) -> dict:
    try:
        owner, name = repo_loader.parse_github_url(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    repo = db.create_or_get_repo(payload.url.rstrip("/"), owner, name,
                                 payload.branch)
    if user is not None:
        db.link_user_repo(user["id"], repo["id"])
    if repo["status"] == "ready" and not payload.force and has_index(repo["id"]):
        return repo
    if repo["status"] != "indexing":
        db.update_repo(repo["id"], status="indexing", error=None)
        background.add_task(index_repo, repo["id"], incremental=False)
        repo = db.get_repo(repo["id"]) or repo
    return repo


@app.get("/repos", response_model=list[RepoOut])
def list_repos() -> list[dict]:
    return db.list_repos()


@app.get("/repos/{repo_id}", response_model=RepoOut)
def get_repo(repo_id: int) -> dict:
    repo = db.get_repo(repo_id)
    if repo is None:
        raise HTTPException(status_code=404, detail="Repo not found")
    return repo


@app.get("/repos/{repo_id}/status", response_model=RepoOut)
def repo_status(repo_id: int) -> dict:
    return get_repo(repo_id)


@app.post("/repos/{repo_id}/cancel", response_model=RepoOut)
def cancel_repo_indexing(repo_id: int) -> dict:
    repo = get_repo(repo_id)
    if repo["status"] in ("indexing", "pending"):
        request_cancel(repo_id)
        db.update_repo(repo_id, status="cancelled", error=None,
                       progress_stage=None, progress_current=0,
                       progress_total=0)
        repo = get_repo(repo_id)
    return repo


@app.post("/repos/{repo_id}/sync", response_model=RepoOut, status_code=202)
def sync_repo(repo_id: int, background: BackgroundTasks) -> dict:
    """Incremental re-index: only files/commits changed since last SHA."""
    repo = get_repo(repo_id)
    if repo["status"] != "indexing":
        background.add_task(index_repo, repo_id, incremental=True)
    return repo


# --- Chat history (per user, per repo) -------------------------------------

@app.get("/history", response_model=list[HistoryRepoOut])
def history(user: dict = Depends(current_user)) -> list[dict]:
    """The user's repositories, each with its chats, newest first."""
    return [{**repo, "chats": db.list_chats(user["id"], repo["id"])}
            for repo in db.list_user_repos(user["id"])]


@app.post("/chats", response_model=ChatOut, status_code=201)
def create_chat(payload: ChatCreate,
                user: dict = Depends(current_user)) -> dict:
    get_repo(payload.repo_id)
    return db.create_chat(user["id"], payload.repo_id)


@app.get("/chats/{chat_id}", response_model=ChatDetailOut)
def get_chat(chat_id: int, user: dict = Depends(current_user)) -> dict:
    chat = db.get_chat(chat_id, user["id"])
    if chat is None:
        raise HTTPException(status_code=404, detail="Chat not found")
    return {**chat, "messages": db.list_messages(chat_id)}


@app.delete("/chats/{chat_id}")
def delete_chat(chat_id: int, user: dict = Depends(current_user)) -> dict:
    if not db.delete_chat(chat_id, user["id"]):
        raise HTTPException(status_code=404, detail="Chat not found")
    return {"status": "deleted"}


@app.delete("/history/repos/{repo_id}")
def remove_repo_from_history(repo_id: int,
                             user: dict = Depends(current_user)) -> dict:
    if not db.remove_user_repo(user["id"], repo_id):
        raise HTTPException(status_code=404,
                            detail="Repo not in your history")
    return {"status": "removed"}


@app.post("/repos/{repo_id}/chat", response_model=ChatResponse)
def chat(repo_id: int, payload: ChatRequest,
         user: dict | None = Depends(optional_user)) -> ChatResponse:
    repo = get_repo(repo_id)
    if repo["status"] == "indexing":
        raise HTTPException(status_code=409,
                            detail="Repo is still indexing; try again shortly")
    if repo["status"] != "ready":
        raise HTTPException(
            status_code=409,
            detail=f"Repo is not indexed yet (status: {repo['status']})")
    llm = None
    if user is not None:
        row = db.get_user_settings(user["id"])
        if row and row["api_key_encrypted"]:
            key = auth.decrypt_api_key(row["api_key_encrypted"])
            config = providers.provider_config(row["provider"]) or {}
            if key:
                llm = {"api_key": key, "provider": row["provider"],
                       "base_url": config.get("base_url", row["base_url"]),
                       "model": config.get("model", row["model"])}
    result = answer_question(repo, payload.question, payload.top_k, llm=llm)
    if user is not None:
        chat_row = None
        if payload.chat_id is not None:
            chat_row = db.get_chat(payload.chat_id, user["id"])
            if chat_row is None or chat_row["repo_id"] != repo_id:
                raise HTTPException(status_code=404, detail="Chat not found")
        else:
            chat_row = db.create_chat(user["id"], repo_id)
        db.add_message(chat_row["id"], "user", payload.question)
        db.add_message(chat_row["id"], "assistant", result.answer,
                       [c.model_dump() for c in result.citations], result.mode)
        result.chat_id = chat_row["id"]
    return result


@app.post("/repos/{repo_id}/chat/stream")
def chat_stream(repo_id: int, payload: ChatRequest,
                user: dict | None = Depends(optional_user)):
    """Same as /chat but streams the answer as server-sent events:
    meta (citations, mode, chat_id), token pieces, then done."""
    import json as _json

    repo = get_repo(repo_id)
    if repo["status"] == "indexing":
        raise HTTPException(status_code=409,
                            detail="Repo is still indexing; try again shortly")
    if repo["status"] != "ready":
        raise HTTPException(
            status_code=409,
            detail=f"Repo is not indexed yet (status: {repo['status']})")
    llm = None
    if user is not None:
        row = db.get_user_settings(user["id"])
        if row and row["api_key_encrypted"]:
            key = auth.decrypt_api_key(row["api_key_encrypted"])
            config = providers.provider_config(row["provider"]) or {}
            if key:
                llm = {"api_key": key, "provider": row["provider"],
                       "base_url": config.get("base_url", row["base_url"]),
                       "model": config.get("model", row["model"])}
    chat_row = None
    if user is not None:
        if payload.chat_id is not None:
            chat_row = db.get_chat(payload.chat_id, user["id"])
            if chat_row is None or chat_row["repo_id"] != repo_id:
                raise HTTPException(status_code=404, detail="Chat not found")
        else:
            chat_row = db.create_chat(user["id"], repo_id)
        db.add_message(chat_row["id"], "user", payload.question)

    def events():
        citations, mode, answer = [], "extractive", ""
        for kind, data in stream_answer(repo, payload.question,
                                        payload.top_k, llm=llm):
            if kind == "meta":
                citations = data["citations"]
                mode = data["mode"]
                yield "data: " + _json.dumps({
                    "type": "meta", "mode": mode,
                    "chat_id": chat_row["id"] if chat_row else None,
                    "citations": [c.model_dump() for c in citations],
                }) + "\n\n"
            elif kind == "token":
                yield "data: " + _json.dumps(
                    {"type": "token", "text": data}) + "\n\n"
            elif kind == "done":
                answer = data
        if chat_row is not None:
            db.add_message(chat_row["id"], "assistant", answer,
                           [c.model_dump() for c in citations], mode)
        yield "data: " + _json.dumps({"type": "done"}) + "\n\n"

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})


# --- Single-container deployment (e.g. Hugging Face Spaces) ---------------
# When SERVE_FRONTEND_DIR points at the built frontend, FastAPI serves it
# on the same origin as the API. API routes above take priority; any other
# path returns index.html so the SPA can handle it.
import os as _os
from pathlib import Path as _Path

_frontend_dir = _os.getenv("SERVE_FRONTEND_DIR", "")
if _frontend_dir and _Path(_frontend_dir).is_dir():
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    app.mount("/assets", StaticFiles(directory=f"{_frontend_dir}/assets"),
              name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str):
        candidate = _Path(_frontend_dir) / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(f"{_frontend_dir}/index.html")
