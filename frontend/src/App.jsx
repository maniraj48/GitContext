import { useEffect, useRef, useState } from "react";
import { chat, createRepo, getRepoStatus, syncRepo } from "./api.js";

const SAMPLE_QUESTIONS = [
  "Where is login handled?",
  "How does this project work overall?",
  "Why was this function changed recently?",
];

function LogoMark() {
  return (
    <svg className="logo-mark" viewBox="0 0 32 32" aria-hidden="true">
      <path d="M11 4 H6 a2 2 0 0 0-2 2 v7 l-3 3 3 3 v7 a2 2 0 0 0 2 2 h5" />
      <path d="M21 4 h5 a2 2 0 0 1 2 2 v7 l3 3 -3 3 v7 a2 2 0 0 1-2 2 h-5" />
      <circle cx="16" cy="16" r="2.6" className="logo-node" />
      <path d="M16 8 v5.4 M16 18.6 V24" className="logo-thread" />
    </svg>
  );
}

// Render answer text with `code` spans and [n] citation markers.
function AnswerText({ text }) {
  const parts = text.split(/(\[\d+\]|`[^`]+`)/g);
  return (
    <div className="answer">
      {parts.map((part, i) => {
        if (/^\[\d+\]$/.test(part)) {
          return (
            <sup key={i} className="cite-marker">
              {part.slice(1, -1)}
            </sup>
          );
        }
        if (part.startsWith("`") && part.endsWith("`")) {
          return <code key={i}>{part.slice(1, -1)}</code>;
        }
        return <span key={i}>{part}</span>;
      })}
    </div>
  );
}

function citationLabel(c) {
  if (c.chunk_type === "commit") {
    return `commit ${c.commit_sha?.slice(0, 7) ?? ""}${c.symbol ? `, ${c.symbol}` : ""}`;
  }
  const lines =
    c.start_line != null ? `, lines ${c.start_line} to ${c.end_line}` : "";
  return `${c.path}${c.symbol ? `, ${c.symbol}` : ""}${lines}`;
}

function EvidenceCard({ citation, index, active, onSelect }) {
  const snippetLines = (citation.snippet || "").split("\n").slice(0, 14);
  return (
    <article
      className={`evidence-card${active ? " active" : ""}`}
      onMouseEnter={() => onSelect(index)}
    >
      <span className="evidence-thread" aria-hidden="true" />
      <header>
        <span className="evidence-num">{index + 1}</span>
        <span className="evidence-title">{citationLabel(citation)}</span>
        <a href={citation.url} target="_blank" rel="noreferrer">
          {citation.chunk_type === "commit" ? "View commit" : "View file"}
        </a>
      </header>
      {snippetLines.length > 0 && (
        <pre className="evidence-code">
          {snippetLines.map((line, i) => (
            <span key={i} className="code-line">
              {citation.start_line != null && (
                <span className="line-no">{citation.start_line + i}</span>
              )}
              <span>{line || " "}</span>
            </span>
          ))}
        </pre>
      )}
    </article>
  );
}

function Exchange({ question, answer, citations, mode }) {
  const [active, setActive] = useState(0);
  return (
    <section className="exchange">
      <div className="exchange-main">
        <h2>{question}</h2>
        <AnswerText text={answer} />
        {citations?.length > 0 && (
          <>
            <ul className="cite-chips">
              {citations.map((c, j) => (
                <li key={j}>
                  <a
                    href={c.url}
                    target="_blank"
                    rel="noreferrer"
                    className={active === j ? "active" : ""}
                    onMouseEnter={() => setActive(j)}
                    onFocus={() => setActive(j)}
                  >
                    <span className="chip-num">{j + 1}</span>
                    {citationLabel(c)}
                  </a>
                </li>
              ))}
            </ul>
            <p className="checked-note">
              Answers link to the exact file, lines, and commit where the
              behaviour was found.
              {mode === "extractive" &&
                " No language model is configured, so this lists the most relevant code directly."}
            </p>
          </>
        )}
      </div>
      {citations?.length > 0 && (
        <aside className="evidence" aria-label="Evidence">
          <h3>Evidence</h3>
          {citations.map((c, j) => (
            <EvidenceCard
              key={j}
              citation={c}
              index={j}
              active={active === j}
              onSelect={setActive}
            />
          ))}
        </aside>
      )}
    </section>
  );
}

export default function App() {
  const [url, setUrl] = useState("");
  const [repo, setRepo] = useState(null);
  const [question, setQuestion] = useState("");
  const [exchanges, setExchanges] = useState([]);
  const [pending, setPending] = useState("");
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
  }, [exchanges, pending]);

  async function handleIndex(e) {
    e.preventDefault();
    setError("");
    setExchanges([]);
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
    setPending(q);
    try {
      const res = await chat(repo.id, q);
      setExchanges((m) => [
        ...m,
        { question: q, answer: res.answer, citations: res.citations, mode: res.mode },
      ]);
    } catch (err) {
      setExchanges((m) => [
        ...m,
        { question: q, answer: `That question failed: ${err.message}. Check the backend is running, then ask again.`, citations: [] },
      ]);
    } finally {
      setPending("");
      setBusy(false);
    }
  }

  const ready = repo?.status === "ready";

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <LogoMark />
          <span className="wordmark">GitContext</span>
          <span className="tagline">Chat with any GitHub codebase</span>
        </div>
        <a
          className="github-link"
          href="https://github.com/maniraj48/GitContext"
          target="_blank"
          rel="noreferrer"
        >
          GitHub
        </a>
      </header>

      <div className="repo-bar">
        <form className="repo-form" onSubmit={handleIndex}>
          <label className="sr-only" htmlFor="repo-url">
            GitHub repository URL
          </label>
          <input
            id="repo-url"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://github.com/owner/repo"
            required
          />
          <button type="submit">Index repo</button>
        </form>
        {repo && (
          <p className="status-line" role="status">
            <span className={`status-dot ${repo.status}`} aria-hidden="true" />
            {repo.status === "ready" && (
              <>
                Ready, {repo.files_indexed} files, {repo.chunks_indexed} chunks
                and {repo.commits_indexed} commits indexed from{" "}
                <strong>
                  {repo.owner}/{repo.name}
                </strong>
                <button
                  className="sync"
                  onClick={() => syncRepo(repo.id).then(setRepo).catch((e) => setError(e.message))}
                >
                  Sync latest
                </button>
              </>
            )}
            {repo.status === "indexing" && (
              <>Indexing {repo.owner}/{repo.name}, reading code and commit history…</>
            )}
            {repo.status === "pending" && <>Queued {repo.owner}/{repo.name} for indexing…</>}
            {repo.status === "error" && (
              <span className="error">
                Indexing failed: {repo.error}. Check the URL is a public repo, then try again.
              </span>
            )}
          </p>
        )}
        {error && !repo && <p className="error">{error}</p>}
      </div>

      <main>
        {exchanges.length === 0 && !pending && (
          <section className="intro">
            <h1>Ask a codebase anything. Check every answer.</h1>
            <p>
              Paste a public GitHub repo above. GitContext reads its code by
              function and class, indexes its commit history, and answers with
              citations to the exact files, lines, and commits, so you never
              have to take the answer on trust.
            </p>
            <ol className="steps">
              <li>
                <strong>Index</strong> a public repo. Secret files and
                dependencies are never read.
              </li>
              <li>
                <strong>Ask</strong> in plain English, by meaning or by exact
                function name.
              </li>
              <li>
                <strong>Verify</strong> each claim against the cited lines and
                commits in the margin.
              </li>
            </ol>
            {ready && (
              <p className="try-row">
                Try{" "}
                {SAMPLE_QUESTIONS.map((q) => (
                  <button key={q} className="try-link" onClick={() => handleAsk(q)}>
                    {q}
                  </button>
                ))}
              </p>
            )}
          </section>
        )}

        {exchanges.map((ex, i) => (
          <Exchange key={i} {...ex} />
        ))}

        {pending && (
          <section className="exchange">
            <div className="exchange-main">
              <h2>{pending}</h2>
              <p className="searching">Searching the codebase…</p>
            </div>
          </section>
        )}
        <div ref={bottomRef} />
      </main>

      <footer className="ask-bar">
        <form
          className="ask-form"
          onSubmit={(e) => {
            e.preventDefault();
            handleAsk();
          }}
        >
          <label className="sr-only" htmlFor="question">
            Ask about this codebase
          </label>
          <input
            id="question"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={ready ? "Ask about this codebase" : "Index a repo first"}
            disabled={!ready}
          />
          <button type="submit" disabled={!ready || busy}>
            Ask
          </button>
        </form>
        {ready && exchanges.length > 0 && (
          <p className="try-row">
            Try{" "}
            {SAMPLE_QUESTIONS.map((q) => (
              <button key={q} className="try-link" onClick={() => handleAsk(q)}>
                {q}
              </button>
            ))}
          </p>
        )}
        <p className="foot-note">
          Answers include file, line, and commit citations.
        </p>
      </footer>
    </div>
  );
}
