<div align="center">

# GitContext

**Chat with any GitHub codebase — answers grounded in code and commit history, with citations to the exact files, lines, and commits.**

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-Vite-61DAFB?logo=react&logoColor=black)](https://react.dev)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/maniraj48/GitContext/pulls)

[Live Demo](https://git-context-one.vercel.app/) • [Documentation](#getting-started) • [Report Bug](https://github.com/maniraj48/GitContext/issues) • [Request Feature](https://github.com/maniraj48/GitContext/issues)

</div>

---

## 📖 Table of Contents
- [About the Project](#-about-the-project)
- [Screenshots](#-screenshots)
- [Key Features](#key-features)
- [Tech Stack](#️-tech-stack)
- [Getting Started](#-getting-started)
  - [Prerequisites](#prerequisites)
  - [Installation](#installation)
  - [Configuration](#configuration)
- [Usage](#-usage)
- [Deployment](#-deployment)
- [API Reference](#-api-reference)
- [Project Structure](#-project-structure)
- [Security](#-security)
- [Running Tests](#-running-tests)
- [Contributing](#-contributing)
- [License](#-license)

---

## 🎯 About the Project

Understanding an unfamiliar codebase usually means grepping through files and
reading commit history by hand. GitContext lets you ask questions in plain
language — *"Where is login handled?"*, *"Why was this function changed?"* —
and answers from the repository itself, citing the exact files, lines, and
commits behind every claim.

The core design is retrieval quality: code is chunked by meaning
(functions, classes, sections) rather than fixed size, commit history is
indexed alongside code, and hybrid semantic + keyword search finds both
concepts and exact identifiers. Users bring their own LLM API key, so
written answers are billed to their key, not the server's.

### Key Features
* **Code-aware indexing:** Python split by AST into functions/classes/methods, JavaScript/TypeScript by declaration, Markdown by heading; each commit (message, files, diff excerpt) becomes its own chunk.
* **Hybrid search:** Semantic vector search combined with BM25 keyword search, merged with Reciprocal Rank Fusion — exact function names and error messages are found even when the question is phrased differently.
* **Cited, streaming answers:** Written answers stream word by word with inline citation markers linking to exact GitHub lines or commits; hovering a citation previews the code snippet.
* **Bring your own LLM key:** Accounts with API keys from Groq, Google AI Studio, OpenRouter, or OpenAI — encrypted at rest, testable before saving. Without a key, ranked code/commit locations are returned with the same citations.
* **Chat history per repository:** Repositories panel with chats grouped by repo, search (Ctrl/Cmd + K), delete chats, and remove repositories.
* **Incremental sync:** Re-indexing only re-embeds changed files and new commits, based on the stored head SHA.
* **Safe indexing:** Secrets (`.env`), dependency folders, lockfiles, binaries, and oversized files are never indexed.
* **One-click demo:** "Try the demo" indexes GitContext itself and answers a sample question with citations — no signup, no API key.
* **Indexing controls:** Live progress with cancel (button or Esc), stop-response while an answer streams, and example repositories (Flask, Click, HTTPX) that index in one click.
* **Light and dark mode:** Including a true-black dark theme; your choice is remembered.

---

## 📸 Screenshots

### Home — ask a codebase anything
![GitContext home](docs/screenshots/home.svg)

### Example repositories and guest history panel
![GitContext examples](docs/screenshots/examples.svg)

### Settings — bring your own LLM API key
![GitContext settings](docs/screenshots/settings.svg)

### About — how it works under the hood
![GitContext about](docs/screenshots/about.svg)

---

## 🛠️ Tech Stack

| Category | Technologies |
| :--- | :--- |
| **Language** | Python, JavaScript |
| **Framework** | FastAPI (backend), React + Vite (frontend) |
| **Database** | PostgreSQL (production, e.g. Neon free tier) or SQLite (local) |
| **Vector Store** | In-memory/JSON (development), Qdrant (production) |
| **Embeddings** | Hashing embedder (development), Sentence-Transformers |
| **LLM Providers** | Groq, Google AI Studio, OpenRouter, OpenAI |
| **Infrastructure** | Docker Compose |

---

## 🚀 Getting Started

Follow these steps to set up a local development environment.

### Prerequisites
Ensure you have the following installed on your machine:
* **Python** (`3.11` or higher)
* **Node.js** (`18` or higher)
* **Docker** & **Docker Compose** (optional, for Qdrant)

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/maniraj48/GitContext.git
   cd GitContext
   ```

2. **Start the backend:**
   ```bash
   cd backend
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload    # http://localhost:8000
   ```

3. **Start the frontend** (in a second terminal):
   ```bash
   cd frontend
   npm install
   npm run dev                      # http://localhost:5173
   ```

4. **Set up environment variables** (optional — defaults run with zero external services):
   ```bash
   cp .env.example .env
   ```

API documentation is available at http://localhost:8000/docs.

### Configuration

| Variable | Description | Required | Default |
| :--- | :--- | :---: | :--- |
| `VECTOR_BACKEND` | Vector store: `memory` or `qdrant` | No | `memory` |
| `QDRANT_URL` | Qdrant server URL | No | `http://localhost:6333` |
| `EMBEDDING_BACKEND` | Embeddings: `hashing` or `sentence-transformers` | No | `hashing` |
| `EMBEDDING_MODEL` | Sentence-Transformers model name | No | `sentence-transformers/all-MiniLM-L6-v2` |
| `LLM_API_KEY` | Optional server-side LLM key (users can add their own in Settings) | No | — |
| `LLM_BASE_URL` | OpenAI-compatible API base URL | No | `https://api.openai.com/v1` |
| `LLM_MODEL` | Default LLM model | No | `gpt-4o-mini` |
| `APP_SECRET` | Secret for encrypting users' saved API keys; set a long random value in production | No | Generated into the data directory |
| `DATABASE_URL` | PostgreSQL connection string (Neon/Supabase); unset uses local SQLite | No | — |
| `CORS_ORIGINS` | Comma-separated frontend origins allowed to call the API | No | Localhost dev origin |
| `MAX_FILE_BYTES` | Largest file size indexed | No | `307200` |
| `MAX_COMMITS` | Maximum commits indexed per repository | No | `200` |

For a production-style setup with Qdrant and real embeddings:

```bash
# In backend/requirements.txt, uncomment sentence-transformers and qdrant-client
docker compose up qdrant

VECTOR_BACKEND=qdrant \
EMBEDDING_BACKEND=sentence-transformers \
uvicorn app.main:app --reload
```

---

## 💻 Usage

1. Open http://localhost:5173 and paste a public GitHub repository URL.
2. Wait for indexing to finish (progress is shown while it runs).
3. Create an account and add your LLM API key in **Settings** — test it before saving.
4. Ask questions about the codebase and check the citations under each answer.
5. Use **Sync latest** after new commits are pushed to re-index only what changed.

### API Usage

```bash
# Index a repository
curl -X POST localhost:8000/repos \
  -H 'Content-Type: application/json' \
  -d '{"url": "https://github.com/owner/example-repo"}'

# Ask a question
curl -X POST localhost:8000/repos/1/chat \
  -H 'Content-Type: application/json' \
  -d '{"question": "Where is login handled?"}'
```

---

## 🌐 Deployment

The live demo runs free on Vercel (frontend) + Render (backend, Singapore)
+ Neon PostgreSQL. Indexed clones/vectors reset when the backend restarts
(repositories re-index on next use); accounts, saved keys, and chat
history persist in PostgreSQL.

The full stack (frontend, backend, Qdrant) runs with Docker Compose:

```bash
APP_SECRET=$(openssl rand -hex 32) docker compose up --build -d
# Frontend: http://localhost:8080   Backend API: http://localhost:8000
```

The frontend is served by nginx, which proxies `/api` to the backend
(streaming-safe), so no CORS or API-URL configuration is needed in this
setup. Data persists in Docker volumes (`backend_data`, `qdrant_data`).

Production checklist:

- Set `DATABASE_URL` to a free PostgreSQL database (Neon or Supabase) so
  accounts, saved keys, and chat history survive restarts — essential on
  hosts with ephemeral storage such as Hugging Face Spaces. Without it,
  the app uses a local SQLite file.
- Set a fixed, long random `APP_SECRET` — saved user API keys cannot be
  decrypted if it changes.
- Put HTTPS in front (your host's load balancer, or Caddy/Traefik/Nginx
  with Let's Encrypt) and point your domain at the frontend port.
- For better search quality, enable real embeddings:
  `EMBEDDING_BACKEND=sentence-transformers` (uncomment the dependency in
  `backend/requirements.txt` first; needs more RAM).
- Hosting frontend and backend separately (e.g. Vercel + Render)? Build
  the frontend with `VITE_API_BASE_URL=https://your-backend.example.com`
  and set `CORS_ORIGINS=https://your-frontend.example.com` on the backend.

---

## 📚 API Reference

| Method | Route | Description |
| :--- | :--- | :--- |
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
| `POST` | `/repos/{id}/cancel` | Cancel an in-progress indexing run |
| `POST` | `/repos/{id}/chat` | Ask a question; returns answer and citations |
| `POST` | `/repos/{id}/chat/stream` | Ask a question; streams the answer (SSE) |
| `GET` | `/history` | Your repositories, each with its chats |
| `DELETE` | `/history/repos/{id}` | Remove a repo and its chats from your history |
| `POST` | `/chats` | Create a new chat for a repository |
| `GET` | `/chats/{id}` | Open a chat with its messages |
| `DELETE` | `/chats/{id}` | Delete a chat |

---

## 🗂️ Project Structure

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
docker-compose.yml         Frontend + backend + Qdrant
docs/screenshots/          README screenshots
```

---

## 🔒 Security

* Passwords are hashed with PBKDF2-HMAC-SHA256 and a random salt.
* Session tokens are stored only as SHA-256 hashes.
* User API keys are encrypted at rest (Fernet) and returned only to the signed-in owner.
* Secret files, dependency folders, and oversized files are excluded from indexing.
* Currently, only **public** repositories are supported.

---

## 🧪 Running Tests

Run the automated test suite to verify everything works as expected:

```bash
cd backend
python -m unittest discover tests -v
```

---

## 🤝 Contributing

Contributions make the open-source community an amazing place to learn, inspire, and create. Any contributions you make are **greatly appreciated**.

1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## 📄 License

Distributed under the **MIT License**. See [`LICENSE`](LICENSE) for more information.

---

<div align="center">

Built by [Maniraj Kyatham](https://github.com/maniraj48)

</div>
