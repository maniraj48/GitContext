import { useEffect, useRef, useState } from "react";
import { chat, createRepo, getRepoStatus, syncRepo } from "./api.js";

const SAMPLE_QUESTIONS = [
  "Where is login handled?",
  "How does this project work overall?",
  "Why was this function changed recently?",
];

export default function App() {
  const [url, setUrl] = useState("");
  const [repo, setRepo] = useState(null);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);

  // Poll indexing status until the repo is ready (or errors).
  useEffect(() => {
    if (!repo || repo.status === "ready" || repo.status === "error") return;
    const timer = setInterval(async () => {
      try {
        setRepo(await getRepoStatus(repo.id));
      } catch {
        /* keep polling */
      }
    }, 2000);
    return () => clearInterval(timer);
  }, [repo]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function handleIndex(e) {
    e.preventDefault();
    setError("");
    setMessages([]);
    try {
      setRepo(await createRepo(url.trim()));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAsk(text) {
    const q = (text ?? question).trim();
    if (!q || !repo || repo.status !== "ready" || busy) return;
    setQuestion("");
    setBusy(true);
    setMessages((m) => [...m, { role: "user", text: q }]);
    try {
      const res = await chat(repo.id, q);
      setMessages((m) => [
        ...m,
        { role: "assistant", text: res.answer, citations: res.citations },
      ]);
    } catch (err) {
      setMessages((m) => [...m, { role: "assistant", text: `Error: ${err.message}` }]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app">
      <header>
        <h1>GitContext</h1>
        <p>Chat with any GitHub codebase — answers cite exact files, lines, and commits.</p>
      </header>

      <form className="repo-form" onSubmit={handleIndex}>
        <input
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://github.com/owner/repo"
          required
        />
        <button type="submit">Index repo</button>
      </form>
      {error && <p className="error">{error}</p>}

      {repo && (
        <div className="status">
          <strong>{repo.owner}/{repo.name}</strong>
          <span className={`badge ${repo.status}`}>{repo.status}</span>
          {repo.status === "ready" && (
            <span>
              {repo.files_indexed} files · {repo.chunks_indexed} chunks ·{" "}
              {repo.commits_indexed} commits
              <button className="link" onClick={() => syncRepo(repo.id).then(setRepo)}>
                Sync latest
              </button>
            </span>
          )}
          {repo.status === "error" && <span className="error">{repo.error}</span>}
        </div>
      )}

      {repo?.status === "ready" && messages.length === 0 && (
        <div className="samples">
          {SAMPLE_QUESTIONS.map((q) => (
            <button key={q} onClick={() => handleAsk(q)}>{q}</button>
          ))}
        </div>
      )}

      <main className="chat">
        {messages.map((msg, i) => (
          <div key={i} className={`msg ${msg.role}`}>
            <pre>{msg.text}</pre>
            {msg.citations?.length > 0 && (
              <ul className="citations">
                {msg.citations.map((c, j) => (
                  <li key={j}>
                    <a href={c.url} target="_blank" rel="noreferrer">
                      [{j + 1}] {c.chunk_type === "commit"
                        ? `commit ${c.commit_sha?.slice(0, 10)} — ${c.symbol}`
                        : `${c.path}${c.symbol ? ` :: ${c.symbol}` : ""} (L${c.start_line}–L${c.end_line})`}
                    </a>
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
        {busy && <div className="msg assistant"><pre>Searching the codebase…</pre></div>}
        <div ref={bottomRef} />
      </main>

      <form
        className="ask-form"
        onSubmit={(e) => {
          e.preventDefault();
          handleAsk();
        }}
      >
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={
            repo?.status === "ready"
              ? "Ask about this codebase…"
              : "Index a repo first"
          }
          disabled={repo?.status !== "ready"}
        />
        <button type="submit" disabled={repo?.status !== "ready" || busy}>
          Ask
        </button>
      </form>
    </div>
  );
}
