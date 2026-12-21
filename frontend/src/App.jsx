import { useEffect, useRef, useState } from "react";
import {
  chat, createRepo, deleteApiKey, getRepoStatus, getSettings, getToken,
  login, logout, me, saveSettings, setToken, signup, syncRepo,
  testSettings,
} from "./api.js";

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

function AboutPage() {
  return (
    <section className="page">
      <h1>About GitContext</h1>
      <p>
        GitContext lets you chat with any public GitHub codebase. Paste a repo
        URL, ask questions in plain English, and every answer cites the exact
        files, line ranges, and commits behind it, so you can verify instead
        of trusting the model.
      </p>
      <h2>How it works under the hood</h2>
      <ul>
        <li>
          <strong>Chunking by meaning.</strong> Code is split by function,
          class, and declaration rather than by fixed size. Commits are
          indexed as their own chunks, which is what makes "why was this
          changed?" answerable.
        </li>
        <li>
          <strong>Hybrid search.</strong> Semantic search finds code by
          meaning, keyword search finds exact function names and error
          messages, and the two rankings are fused together.
        </li>
        <li>
          <strong>Citations everywhere.</strong> Each claim links to the exact
          lines or commit on GitHub.
        </li>
        <li>
          <strong>Safe indexing.</strong> Secret files like <code>.env</code>,
          dependencies, and lockfiles are never indexed.
        </li>
        <li>
          <strong>Your key, your cost.</strong> Add your own LLM API key in
          Settings and written answers are billed to your account. Without a
          key, GitContext still returns the most relevant code and commits
          with citations.
        </li>
      </ul>
      <p>
        GitContext is open source:{" "}
        <a href="https://github.com/maniraj48/GitContext" target="_blank" rel="noreferrer">
          github.com/maniraj48/GitContext
        </a>
      </p>
    </section>
  );
}

function HowToUsePage({ goChat }) {
  return (
    <section className="page">
      <h1>How to use GitContext</h1>
      <ol className="steps">
        <li>
          <strong>Create an account.</strong> Sign up with your name, email,
          and a password. Your account keeps your settings and your API key.
        </li>
        <li>
          <strong>Add your LLM API key (optional).</strong> Open Settings and
          paste a key from any OpenAI-compatible provider. Written answers
          then use your key. Skip this and you still get cited code locations.
        </li>
        <li>
          <strong>Index a repo.</strong> Paste a public GitHub repo URL and
          click "Index repo". Wait for the status to say Ready.
        </li>
        <li>
          <strong>Ask questions.</strong> Try "Where is login handled?", "How
          does this project work overall?", or "Why was this function changed
          recently?"
        </li>
        <li>
          <strong>Check the citations.</strong> Click any citation chip under
          an answer to open the exact lines or commit on GitHub.
        </li>
        <li>
          <strong>Stay current.</strong> Click "Sync latest" to re-index only
          the files and commits that changed since last time.
        </li>
      </ol>
      <button className="primary" onClick={goChat}>
        Start chatting
      </button>
    </section>
  );
}

function AuthView({ mode, setMode, onAuthed }) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res =
        mode === "signup"
          ? await signup(name.trim(), email.trim(), password)
          : await login(email.trim(), password);
      setToken(res.token);
      onAuthed(res.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="page auth-page">
      <h1>{mode === "signup" ? "Create your account" : "Welcome back"}</h1>
      <p>
        {mode === "signup"
          ? "Your account stores your settings and your own LLM API key, so answers are billed to you, not to us."
          : "Sign in to use your saved settings and API key."}
      </p>
      <form className="auth-form" onSubmit={submit}>
        {mode === "signup" && (
          <>
            <label htmlFor="auth-name">Name</label>
            <input
              id="auth-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              autoComplete="name"
              required
            />
          </>
        )}
        <label htmlFor="auth-email">Email</label>
        <input
          id="auth-email"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          autoComplete="email"
          required
        />
        <label htmlFor="auth-password">Password</label>
        <input
          id="auth-password"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={mode === "signup" ? "new-password" : "current-password"}
          minLength={mode === "signup" ? 8 : undefined}
          required
        />
        {mode === "signup" && <p className="hint">At least 8 characters.</p>}
        {error && <p className="error">{error}</p>}
        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Please wait…" : mode === "signup" ? "Create account" : "Sign in"}
        </button>
      </form>
      <p className="auth-switch">
        {mode === "signup" ? (
          <>
            Already have an account?{" "}
            <button className="text-link" onClick={() => setMode("login")}>
              Sign in
            </button>
          </>
        ) : (
          <>
            New to GitContext?{" "}
            <button className="text-link" onClick={() => setMode("signup")}>
              Create an account
            </button>
          </>
        )}
      </p>
    </section>
  );
}

function SettingsDrawer({ user, onClose, onSignOut, openAuth }) {
  const [settings, setSettings] = useState(null);
  const [apiKey, setApiKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);

  useEffect(() => {
    if (user) {
      getSettings().then(setSettings).catch((e) => setError(e.message));
    }
  }, [user]);

  async function save(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const saved = await saveSettings({
        provider: settings.provider,
        api_key: apiKey.trim() || null,
      });
      setSettings(saved);
      setApiKey("");
      setMessage("Saved. Written answers will now use your key.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function testKey() {
    setTesting(true);
    setTestResult(null);
    try {
      setTestResult(await testSettings());
    } catch (err) {
      setTestResult({ ok: false, message: err.message });
    } finally {
      setTesting(false);
    }
  }

  async function removeKey() {
    setBusy(true);
    setError("");
    try {
      setSettings(await deleteApiKey());
      setMessage("API key removed. Answers will list cited code locations.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside
        className="drawer"
        aria-label="Settings"
        onClick={(e) => e.stopPropagation()}
      >
        <header>
          <h2>Settings</h2>
          <button className="drawer-close" onClick={onClose} aria-label="Close settings">
            ×
          </button>
        </header>

        {!user && (
          <div className="drawer-section">
            <h3>Account</h3>
            <p>
              Create an account to save your own LLM API key, so written
              answers are billed to you instead of us.
            </p>
            <button className="primary" onClick={openAuth}>
              Create account or sign in
            </button>
          </div>
        )}

        {user && (
          <>
            <div className="drawer-section">
              <h3>Account</h3>
              <div className="account-row">
                <span className="avatar" aria-hidden="true">
                  {user.name.charAt(0).toLowerCase()}
                </span>
                <span className="account-meta">
                  <strong>{user.name}</strong>
                  <span>{user.email}</span>
                </span>
                <button className="text-link" onClick={onSignOut}>
                  Sign out
                </button>
              </div>
            </div>

            <form className="drawer-section" onSubmit={save}>
              <h3>Your LLM API key</h3>
              <p>
                Add your own key so answers use your account, not ours.
                {settings?.has_api_key &&
                  " A key is saved; paste a new one to replace it."}
              </p>
              <label htmlFor="provider">API provider</label>
              <select
                id="provider"
                value={settings?.provider ?? "Groq"}
                onChange={(e) =>
                  setSettings({ ...settings, provider: e.target.value })
                }
              >
                {(settings?.providers ?? ["Groq", "Google AI Studio", "OpenRouter", "OpenAI"]).map(
                  (name) => (
                    <option key={name}>{name}</option>
                  )
                )}
              </select>
              {settings?.model && (
                <p className="hint">
                  Answers will use {settings.model}. No other setup needed.
                </p>
              )}
              <label htmlFor="api-key">API key</label>
              <div className="key-row">
                <input
                  id="api-key"
                  type={showKey ? "text" : "password"}
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder={
                    settings?.has_api_key ? "Saved key (hidden)" : "sk-…"
                  }
                  autoComplete="off"
                />
                <button
                  type="button"
                  className="secondary"
                  onClick={() => setShowKey((v) => !v)}
                >
                  {showKey ? "Hide" : "Show"}
                </button>
              </div>
              {error && <p className="error">{error}</p>}
              {message && <p className="success">{message}</p>}
              <button className="primary wide" type="submit" disabled={busy || !settings}>
                Save key
              </button>
              {settings?.has_api_key && (
                <>
                  <button
                    type="button"
                    className="secondary wide"
                    onClick={testKey}
                    disabled={testing}
                  >
                    {testing ? "Testing…" : "Test API key"}
                  </button>
                  {testResult && (
                    <p className={testResult.ok ? "success" : "error"}>
                      {testResult.message}
                    </p>
                  )}
                </>
              )}
              {settings?.has_api_key && (
                <button
                  type="button"
                  className="text-link danger"
                  onClick={removeKey}
                  disabled={busy}
                >
                  Remove saved key
                </button>
              )}
              <p className="hint">
                Your key is stored encrypted and used only for your questions.
                It is never shown again after saving.
              </p>
            </form>
          </>
        )}
      </aside>
    </div>
  );
}

export default function App() {
  const [page, setPage] = useState("chat"); // chat | about | how | auth
  const [authMode, setAuthMode] = useState("signup");
  const [user, setUser] = useState(null);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const [url, setUrl] = useState("");
  const [repo, setRepo] = useState(null);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const chatScrollRef = useRef(null);

  useEffect(() => {
    if (getToken()) {
      me()
        .then(setUser)
        .catch(() => setToken(null));
    }
  }, []);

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
    const el = chatScrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, page]);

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
        { role: "assistant", text: res.answer, citations: res.citations, mode: res.mode },
      ]);
    } catch (err) {
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          text: `That question failed: ${err.message}. Check the backend is running, then ask again.`,
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  async function handleSignOut() {
    try {
      await logout();
    } catch {
      /* token is dropped locally either way */
    }
    setToken(null);
    setUser(null);
    setSettingsOpen(false);
  }

  const ready = repo?.status === "ready";

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <LogoMark />
          <span className="wordmark">GitContext</span>
        </div>
        <nav className="main-nav" aria-label="Main">
          {[
            ["chat", "Chat"],
            ["about", "About"],
            ["how", "How to use"],
          ].map(([key, label]) => (
            <button
              key={key}
              className={page === key ? "nav-link active" : "nav-link"}
              onClick={() => setPage(key)}
            >
              {label}
            </button>
          ))}
        </nav>
        <div className="top-actions">
          <button className="secondary" onClick={() => setSettingsOpen(true)}>
            Settings
          </button>
          {user ? (
            <span className="account-chip">
              <span className="avatar" aria-hidden="true">
                {user.name.charAt(0).toLowerCase()}
              </span>
              {user.name}
            </span>
          ) : (
            <button
              className="primary"
              onClick={() => {
                setAuthMode("login");
                setPage("auth");
              }}
            >
              Sign in
            </button>
          )}
        </div>
      </header>

      {page === "about" && (
        <main className="page-scroll">
          <AboutPage />
        </main>
      )}
      {page === "how" && (
        <main className="page-scroll">
          <HowToUsePage goChat={() => setPage("chat")} />
        </main>
      )}
      {page === "auth" && (
        <main className="page-scroll">
          <AuthView
            mode={authMode}
            setMode={setAuthMode}
            onAuthed={(u) => {
              setUser(u);
              setPage("chat");
              setSettingsOpen(true);
            }}
          />
        </main>
      )}

      {page === "chat" && (
        <main className="chat-page">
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
                    Ready, {repo.files_indexed} files, {repo.chunks_indexed}{" "}
                    chunks and {repo.commits_indexed} commits indexed from{" "}
                    <strong>
                      {repo.owner}/{repo.name}
                    </strong>
                    <button
                      className="sync"
                      onClick={() =>
                        syncRepo(repo.id).then(setRepo).catch((e) => setError(e.message))
                      }
                    >
                      Sync latest
                    </button>
                  </>
                )}
                {repo.status === "indexing" && (
                  <>Indexing {repo.owner}/{repo.name}, reading code and commit history…</>
                )}
                {repo.status === "pending" && (
                  <>Queued {repo.owner}/{repo.name} for indexing…</>
                )}
                {repo.status === "error" && (
                  <span className="error">
                    Indexing failed: {repo.error}. Check the URL is a public
                    repo, then try again.
                  </span>
                )}
              </p>
            )}
            {error && <p className="error">{error}</p>}
          </div>

          <section className="chat-box" aria-label="Chat">
            <div className="chat-scroll" ref={chatScrollRef}>
              {messages.length === 0 && (
                <div className="chat-empty">
                  <h1>Ask a codebase anything. Check every answer.</h1>
                  <p>
                    {ready
                      ? "The repo is indexed. Ask a question below, or start with one of these:"
                      : "Paste a public GitHub repo above and index it. Then ask questions in plain English; answers cite the exact files, lines, and commits."}
                  </p>
                  {ready && (
                    <div className="sample-row">
                      {SAMPLE_QUESTIONS.map((q) => (
                        <button key={q} className="sample" onClick={() => handleAsk(q)}>
                          {q}
                        </button>
                      ))}
                    </div>
                  )}
                  {!user && (
                    <p className="hint">
                      Tip: create an account and add your own LLM API key in
                      Settings for written answers.
                    </p>
                  )}
                </div>
              )}

              {messages.map((msg, i) =>
                msg.role === "user" ? (
                  <div key={i} className="msg-row user">
                    <div className="bubble user-bubble">{msg.text}</div>
                  </div>
                ) : (
                  <div key={i} className="msg-row assistant">
                    <span className="assistant-mark" aria-hidden="true">
                      <LogoMark />
                    </span>
                    <div className="assistant-body">
                      <p className="assistant-name">
                        GitContext
                        {msg.mode === "extractive" && (
                          <span> cited locations, add your API key for written answers</span>
                        )}
                      </p>
                      <AnswerText text={msg.text} />
                      {msg.citations?.length > 0 && (
                        <ul className="cite-chips">
                          {msg.citations.map((c, j) => (
                            <li key={j}>
                              <a href={c.url} target="_blank" rel="noreferrer">
                                <span className="chip-num">{j + 1}</span>
                                {citationLabel(c)}
                              </a>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </div>
                )
              )}
              {busy && (
                <div className="msg-row assistant">
                  <span className="assistant-mark" aria-hidden="true">
                    <LogoMark />
                  </span>
                  <p className="searching">Searching the codebase…</p>
                </div>
              )}
            </div>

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
          </section>
          <p className="foot-note">
            Answers are grounded in the indexed repository. Citations link to
            the exact file or commit.
          </p>
        </main>
      )}

      {settingsOpen && (
        <SettingsDrawer
          user={user}
          onClose={() => setSettingsOpen(false)}
          onSignOut={handleSignOut}
          openAuth={() => {
            setSettingsOpen(false);
            setAuthMode("signup");
            setPage("auth");
          }}
        />
      )}
    </div>
  );
}
