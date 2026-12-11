"""GitContext API — chat with any GitHub codebase.

Run:  uvicorn app.main:app --reload   (from backend/)
Docs: http://localhost:8000/docs
"""
from __future__ import annotations

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import db
from .schemas import ChatRequest, ChatResponse, RepoCreate, RepoOut
from .services import repo_loader
from .services.chat import answer_question
from .services.indexer import index_repo

app = FastAPI(title="GitContext", version="0.1.0",
              description="Ask questions about a GitHub repo; answers cite "
                          "exact files, lines, and commits.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    db.init_db()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/repos", response_model=RepoOut, status_code=202)
def create_repo(payload: RepoCreate, background: BackgroundTasks) -> dict:
    try:
        owner, name = repo_loader.parse_github_url(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    repo = db.create_or_get_repo(payload.url.rstrip("/"), owner, name,
                                 payload.branch)
    if repo["status"] != "indexing":
        background.add_task(index_repo, repo["id"], incremental=False)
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


@app.post("/repos/{repo_id}/sync", response_model=RepoOut, status_code=202)
def sync_repo(repo_id: int, background: BackgroundTasks) -> dict:
    """Incremental re-index: only files/commits changed since last SHA."""
    repo = get_repo(repo_id)
    if repo["status"] != "indexing":
        background.add_task(index_repo, repo_id, incremental=True)
    return repo


@app.post("/repos/{repo_id}/chat", response_model=ChatResponse)
def chat(repo_id: int, payload: ChatRequest) -> ChatResponse:
    repo = get_repo(repo_id)
    if repo["status"] == "indexing":
        raise HTTPException(status_code=409,
                            detail="Repo is still indexing; try again shortly")
    if repo["status"] != "ready":
        raise HTTPException(
            status_code=409,
            detail=f"Repo is not indexed yet (status: {repo['status']})")
    return answer_question(repo, payload.question, payload.top_k)
