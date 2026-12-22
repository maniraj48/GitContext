# GitContext — Chat with Any Codebase

Ask questions about a GitHub repo — *"Where is login handled?"*, *"Why was
this function changed?"* — and get answers that point to the exact files,
lines, and commits.

## How it works

1. **Load** — clone the repo (code + README + commit history). Secrets
   (`.env`), dependencies (`node_modules`, lockfiles), and oversized files
   are never indexed.
2. **Chunk by meaning, not size** — Python files are split by AST into
   functions/classes/methods; JS/TS by declaration; Markdown by heading;
   everything else by overlapping line windows. Each commit (message +
   files + diff excerpt) becomes its own chunk, which is what makes
   "why was this changed?" answerable from evidence instead of guesses.
3. **Store** — chunks are embedded and kept in a vector store: in-memory
   for zero-setup dev, **Qdrant** for the real deployment.
4. **Hybrid search** — semantic vector search + BM25 keyword search,
   merged with Reciprocal Rank Fusion, so exact function names and error
   strings are found even when the question is phrased differently.
5. **Answer with citations** — every answer links to the exact GitHub
   lines (`blob/<sha>/<path>#L10-L42`) or the commit itself. Users create
   an account and add their own LLM API key in Settings, so written
   answers are billed to their key, not the server's. Without a key, you
   get a ranked extractive answer with the same citations.
6. **Incremental sync** — re-indexing compares the stored head SHA with
   the new HEAD and only re-embeds changed files + new commits.

## Architecture

```
frontend/  React (Vite): chat box UI, About + How to use pages,
           account sign-up/login, Settings for your own LLM API key
backend/   FastAPI
  app/main.py               API routes
  app/db.py                 SQLite: repos, users, sessions, settings
  app/services/
    repo_loader.py          clone, file filtering, git log/diff
    chunker.py              AST / declaration / heading chunking
    embeddings.py           hashing (dev) | sentence-transformers
    vector_store.py         memory (dev) | Qdrant
    hybrid_search.py        BM25 + vector + RRF fusion
    indexer.py              pipeline + incremental sync
    chat.py                 grounded answers + citations
    auth.py                 password hashing, sessions, key encryption
    providers.py            Groq / Google AI Studio / OpenRouter / OpenAI config + key test
```

## Run it (zero setup)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload          # http://localhost:8000/docs

cd ../frontend
npm install && npm run dev             # http://localhost:5173
```

Then paste a public GitHub URL, wait for `ready`, and ask away.

## Run it with Qdrant + real embeddings + an LLM

```bash
# backend/requirements.txt: uncomment sentence-transformers + qdrant-client
docker compose up qdrant               # or: docker compose up (backend too)

VECTOR_BACKEND=qdrant \
EMBEDDING_BACKEND=sentence-transformers \
LLM_API_KEY=sk-... \
uvicorn app.main:app --reload
```

See `.env.example` for all settings.

## API

| Method | Route | What it does |
|---|---|---|
| `POST` | `/repos` | Submit a GitHub URL, start indexing (202) |
| `GET` | `/repos` | List indexed repos |
| `GET` | `/repos/{id}/status` | Indexing status + counts |
| `POST` | `/repos/{id}/sync` | Incremental re-index since last SHA |
| `POST` | `/repos/{id}/chat` | `{question, top_k, chat_id?}` → answer + citations; saved to history when signed in |
| `POST` | `/auth/signup` | Create account → session token |
| `POST` | `/auth/login` | Sign in → session token |
| `POST` | `/auth/logout` | Invalidate the session token |
| `GET` | `/auth/me` | Current user (Bearer token) |
| `GET` | `/settings` | Your LLM provider/model and saved key (owner only, encrypted at rest) |
| `PUT` | `/settings` | Save provider (Groq, Google AI Studio, OpenRouter, OpenAI) and your API key (encrypted at rest); model is picked per provider |
| `POST` | `/settings/test` | Test a typed key before saving (`{provider, api_key}`), or the saved key |
| `GET` | `/history` | Your repositories, each with its chats |
| `POST` | `/chats` | New chat for a repo (`{repo_id}`) |
| `GET` | `/chats/{id}` | Open a chat with its messages |
| `DELETE` | `/chats/{id}` | Delete a chat |
| `DELETE` | `/settings/api-key` | Remove your saved API key |

```bash
curl -X POST localhost:8000/repos -H 'Content-Type: application/json' \
  -d '{"url": "https://github.com/owner/example-repo"}'
curl -X POST localhost:8000/repos/1/chat -H 'Content-Type: application/json' \
  -d '{"question": "Where is login handled?"}'
```

## Tests

```bash
cd backend && python -m unittest discover tests -v
```

## Roadmap

- [ ] Tree-sitter chunking for JS/TS/Java/Go (replace regex + windows)
- [ ] Code-aware embedding model; reranker after RRF fusion
- [ ] Private repos via GitHub token; branch picker in the UI
- [ ] Streaming answers; follow-up questions using chat context
- [ ] Repo map view: most-referenced files/functions from citations
- [ ] Deploy: backend + Qdrant on a small VM, frontend on Vercel
