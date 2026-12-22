# GitContext

**Chat with any GitHub codebase.** Ask questions such as *"Where is login
handled?"* or *"Why was this function changed?"* and get answers grounded in
the repository's code and commit history, with citations that link to the
exact files, lines, and commits.

## Features

- **Code-aware indexing** — Python files are split by AST into functions,
  classes, and methods; JavaScript/TypeScript by declaration; Markdown by
  heading. Commit messages, changed files, and diff excerpts are indexed as
  their own chunks, so questions about *why* code changed are answerable.
- **Hybrid search** — semantic vector search combined with BM25 keyword
  search, merged with Reciprocal Rank Fusion. Exact function names and error
  messages are found even when the question is phrased differently.
- **Cited, streaming answers** — every answer references its sources with
  links to the exact GitHub lines or commit. Written answers stream word by
  word; hovering a citation previews the code snippet.
- **Bring your own LLM key** — create an account and save your own API key
  from Groq, Google AI Studio, OpenRouter, or OpenAI. Keys are encrypted at
  rest, can be tested before saving, and answers are billed to your key.
  Without a key, GitContext returns ranked code/commit locations with the
  same citations.
- **Chat history per repository** — signed-in users get a repositories
  panel with chats grouped by repo, search (Ctrl/Cmd + K), and the ability
  to delete chats or remove repositories.
- **Incremental sync** — re-indexing compares the stored head SHA with the
  new HEAD and only re-embeds changed files and new commits.
- **Safe indexing** — secrets (`.env`), dependency folders
  (`node_modules`), lockfiles, binaries, and oversized files are never
  indexed.
- **Light and dark mode** — including a true-black dark theme; your choice
  is remembered.

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite |
| Backend | Python, FastAPI |
| Database | SQLite |
| Vector store | In-memory/JSON (development) or Qdrant |
| Embeddings | Hashing embedder (development) or Sentence-Transformers |
| LLM providers | Groq, Google AI Studio, OpenRouter, OpenAI (OpenAI-compatible APIs) |

## How It Works

1. **Load** — the public repository is cloned, including its commit history.
2. **Chunk** — files are split by meaning (function/class/section), and each
   commit becomes a chunk.
3. **Embed and store** — chunks are embedded into the vector store.
4. **Retrieve** — hybrid search ranks the most relevant code and commit
   chunks for the question.
5. **Answer** — the selected LLM writes an answer using only the retrieved
   chunks, citing sources inline as `[1]`, `[2]`, and so on. Without a key,
   the ranked locations are returned directly.

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js 18+

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload    # http://localhost:8000
```

API documentation is available at http://localhost:8000/docs.

### Frontend

```bash
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

Open the frontend, paste a public GitHub repository URL, wait for indexing
to finish, and start asking questions. Create an account and add your LLM
API key in **Settings** for written answers.

### Production-style setup (Qdrant + real embeddings)

```bash
# In backend/requirements.txt, uncomment sentence-transformers and qdrant-client
docker compose up qdrant

VECTOR_BACKEND=qdrant \
EMBEDDING_BACKEND=sentence-transformers \
uvicorn app.main:app --reload
```

See [`.env.example`](.env.example) for all configuration options, including
`APP_SECRET` (used to encrypt saved API keys) and an optional server-side
`LLM_API_KEY`.

## API Reference

| Method | Route | Description |
|---|---|---|
| `GET` | `/health` | Service health check |
| `POST` | `/auth/signup` | Create an account, returns a session token |
| `POST` | `/auth/login` | Sign in, returns a session token |
| `POST` | `/auth/logout` | Invalidate the session token |
| `GET` | `/auth/me` | Current user (Bearer token) |
| `GET` | `/settings` | Your LLM provider, model, and saved key (owner only) |
| `PUT` | `/settings` | Save provider and API key (encrypted at rest) |
| `POST` | `/settings/test` | Test a typed key before saving, or the saved key |
| `DELETE` | `/settings/api-key` | Remove your saved API key |
| `POST` | `/repos` | Submit a GitHub URL and start indexing (202) |
| `GET` | `/repos` | List indexed repositories |
| `GET` | `/repos/{id}` | Repository details |
| `GET` | `/repos/{id}/status` | Indexing status, progress, and counts |
| `POST` | `/repos/{id}/sync` | Incremental re-index since the last SHA |
| `POST` | `/repos/{id}/chat` | Ask a question; returns answer and citations |
| `POST` | `/repos/{id}/chat/stream` | Ask a question; streams the answer (SSE) |
| `GET` | `/history` | Your repositories, each with its chats |
| `DELETE` | `/history/repos/{id}` | Remove a repo and its chats from your history |
| `POST` | `/chats` | Create a new chat for a repository |
| `GET` | `/chats/{id}` | Open a chat with its messages |
| `DELETE` | `/chats/{id}` | Delete a chat |

Example:

```bash
curl -X POST localhost:8000/repos \
  -H 'Content-Type: application/json' \
  -d '{"url": "https://github.com/owner/example-repo"}'

curl -X POST localhost:8000/repos/1/chat \
  -H 'Content-Type: application/json' \
  -d '{"question": "Where is login handled?"}'
```

## Project Structure

```
frontend/                  React (Vite) chat UI, About and How to use pages,
                           accounts, Settings, history panel, dark mode
backend/
  app/
    main.py                API routes
    config.py              Environment-based settings
    db.py                  SQLite schema and queries
    schemas.py             Request/response models
    services/
      repo_loader.py       Clone, file filtering, git log/diff
      chunker.py           AST / declaration / heading chunking
      embeddings.py        Hashing (dev) or Sentence-Transformers
      vector_store.py      In-memory (dev) or Qdrant
      hybrid_search.py     BM25 + vector search with RRF fusion
      indexer.py           Indexing pipeline and incremental sync
      chat.py              Grounded answers, citations, streaming
      auth.py              Password hashing, sessions, key encryption
      providers.py         LLM provider config and API-key testing
  tests/                   Unit tests
docker-compose.yml         Backend + Qdrant
```

## Security

- Passwords are hashed with PBKDF2-HMAC-SHA256 and a random salt.
- Session tokens are stored only as SHA-256 hashes.
- User API keys are encrypted at rest (Fernet) and returned only to the
  signed-in owner.
- Secret files, dependency folders, and oversized files are excluded from
  indexing.
- Currently, only **public** repositories are supported.

## Tests

```bash
cd backend
python -m unittest discover tests -v
```

## Roadmap

- [ ] Tree-sitter chunking for JavaScript/TypeScript/Java/Go
- [ ] Code-aware embedding model and reranker after RRF fusion
- [ ] Private repository support via GitHub token
- [ ] Branch picker in the UI
- [ ] Follow-up questions using chat context
- [ ] Repository map view based on citation references
- [ ] Public deployment with a live demo

## Author

Built by [Maniraj Kyatham](https://github.com/maniraj48).
