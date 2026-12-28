import { useEffect, useRef, useState } from "react";
import {
  cancelIndexing, chatStream, createChat, createRepo, deleteApiKey, deleteChat, deleteHistoryRepo, getChat,
  getHistory, getRepoStatus, healthCheck, getSettings, getToken, login, logout, me,
  saveSettings, setToken, signup, syncRepo, testSettings,
} from "./api.js";
import { LOGO_SRC } from "./assets.js";

const EXAMPLE_REPOS = [
  { label: "pallets/flask", url: "https://github.com/pallets/flask" },
  { label: "pallets/click", url: "https://github.com/pallets/click" },
  { label: "encode/httpx", url: "https://github.com/encode/httpx" },
];

const DEMO_REPO = {
  label: "maniraj48/GitContext",
  url: "https://github.com/maniraj48/GitContext",
};
const DEMO_QUESTION = "How does hybrid search work?";

const SAMPLE_QUESTIONS = [
  "Where is login handled?",
  "How does this project work overall?",
  "Why was this function changed recently?",
];

function LogoMark() {
  return <img className="logo-mark" src={LOGO_SRC} alt="" aria-hidden="true" />;
}

function HistoryIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" {...props}>
      <path fill="currentColor" d="M17 3.3C13.1 1.1 8.3 1.8 5.1 4.8V3c0-.6-.4-1-1-1s-1 .4-1 1v4.5c0 .6.4 1 1 1h4.5c.6 0 1-.4 1-1s-.4-1-1-1H6.2C7.7 4.9 9.8 4 12 4c4.4 0 8 3.6 8 8s-3.6 8-8 8s-8-3.6-8-8c0-.6-.4-1-1-1s-1 .4-1 1c0 5.5 4.5 10 10 10c3.6 0 6.9-1.9 8.7-5c2.7-4.8 1.1-10.9-3.7-13.7M12 8c-.6 0-1 .4-1 1v3c0 .6.4 1 1 1h2c.6 0 1-.4 1-1s-.4-1-1-1h-1V9c0-.6-.4-1-1-1"/>
    </svg>
  );
}

function ThemeToggle({ theme, onToggle }) {
  const dark = theme === "dark";
  return (
    <button
      className="theme-toggle"
      onClick={onToggle}
      aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
      title={dark ? "Light mode" : "Dark mode"}
    >
      {dark ? (
        <svg viewBox="0 0 24 24" width="19" height="19" aria-hidden="true">
          <circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" strokeWidth="2" />
          <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
      ) : (
        <svg viewBox="0 0 24 24" width="19" height="19" aria-hidden="true">
          <path d="M20 13.5A8.5 8.5 0 1 1 10.5 4a7 7 0 0 0 9.5 9.5Z" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
        </svg>
      )}
    </button>
  );
}

// Render answer text with `code` spans and [n] citation markers.
// Some models write footnote daggers (†, ‡) instead of [1], [2];
// convert those to the same numbered markers.
const DAGGERS = { "†": "1", "‡": "2", "§": "3", "¶": "4" };
function AnswerText({ text }) {
  const parts = text.split(/(\[\d+\]|`[^`]+`|[†‡§¶])/g);
  return (
    <div className="answer">
      {parts.map((part, i) => {
        if (/^\[\d+\]$/.test(part) || DAGGERS[part]) {
          return (
            <sup key={i} className="cite-marker">
              {DAGGERS[part] ?? part.slice(1, -1)}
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


const iconProps = {
  width: 18, height: 18, viewBox: "0 0 24 24", fill: "none",
  stroke: "currentColor", strokeWidth: 1.8,
  strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true,
};
function RepoIcon() {
  return (<svg {...iconProps}><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V4a2 2 0 0 0-2-2H6.5A2.5 2.5 0 0 0 4 4.5v15Z" /><path d="M4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5" /></svg>);
}
function ChatIcon() {
  return (<svg {...iconProps}><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2Z" /></svg>);
}
function SearchIcon() {
  return (<svg {...iconProps}><circle cx="11" cy="11" r="7" /><path d="m21 21-4.3-4.3" /></svg>);
}
function TrashIcon() {
  return (<svg {...iconProps} width="16" height="16"><path d="M3 6h18M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2m3 0-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" /></svg>);
}
function EyeIcon({ off }) {
  return (
    <svg viewBox="0 0 24 24" width="19" height="19" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z" />
      <circle cx="12" cy="12" r="3" />
      {off && <path d="M4 4l16 16" />}
    </svg>
  );
}

function CopyIcon() {
  return (<svg {...iconProps} width="16" height="16"><rect x="9" y="9" width="12" height="12" rx="2" /><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" /></svg>);
}
function formatTime(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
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
          <strong>Add your LLM API key (optional).</strong> Open Settings,
          pick your provider, paste your key, and test it before saving.
          Written answers then use your key. Skip this and you still get
          cited code locations.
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
        <li>
          <strong>Find old chats.</strong> Your repositories and chats live
          in the left panel, grouped per repo. Start a new chat for a repo
          anytime; each chat stays with its own repository.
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
  const [showPassword, setShowPassword] = useState(false);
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
        <div className="eye-field">
        <input
          id="auth-password"
          type={showPassword ? "text" : "password"}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={mode === "signup" ? "new-password" : "current-password"}
          minLength={mode === "signup" ? 8 : undefined}
          required
        />
        <button
          type="button"
          className="eye-toggle"
          onClick={() => setShowPassword((v) => !v)}
          aria-label={showPassword ? "Hide password" : "Show password"}
          title={showPassword ? "Hide password" : "Show password"}
        >
          <EyeIcon off={showPassword} />
        </button>
        </div>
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

function SettingsDrawer({ user, onClose, onSignOut, openAuth, showToast }) {
  const [settings, setSettings] = useState(null);
  const [apiKey, setApiKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [confirmSave, setConfirmSave] = useState(false);

  useEffect(() => {
    if (user) {
      getSettings()
        .then((saved) => {
          setSettings(saved);
          // The saved key loads back into the field (masked) instead of
          // disappearing: providers show a key only once.
          setApiKey(saved.api_key ?? "");
        })
        .catch((e) => setError(e.message));
    }
  }, [user]);

  async function save(e) {
    e.preventDefault();
    if (testResult && !testResult.ok && !confirmSave) {
      setConfirmSave(true);
      return;
    }
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const saved = await saveSettings({
        provider: settings.provider,
        api_key: apiKey.trim() || null,
      });
      setSettings(saved);
      // Keep the key in the field after saving; it must not disappear.
      setApiKey(saved.api_key ?? apiKey);
      setTestResult(null);
      setConfirmSave(false);
      setMessage("Saved. Written answers will now use your key.");
      showToast?.("API key saved");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function testKey() {
    setTesting(true);
    setTestResult(null);
    setMessage("");
    setError("");
    try {
      // Tests the key currently typed in the field, before saving.
      setTestResult(
        await testSettings(settings?.provider, apiKey.trim() || null)
      );
    } catch (err) {
      setTestResult({ ok: false, message: err.message });
    } finally {
      setTesting(false);
    }
  }

  async function copyKey() {
    if (!apiKey) return;
    try {
      await navigator.clipboard.writeText(apiKey);
      showToast?.("API key copied");
    } catch {
      setError("Could not copy. Use Show and copy it manually.");
    }
  }

  async function removeKey() {
    setBusy(true);
    setError("");
    try {
      setSettings(await deleteApiKey());
      setApiKey("");
      setTestResult(null);
      setMessage("API key removed. Answers will list cited code locations.");
      showToast?.("API key removed");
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
                Test it before saving; it stays visible here after saving.
              </p>
              <label htmlFor="provider">API provider</label>
              <select
                id="provider"
                value={settings?.provider ?? "Groq"}
                onChange={(e) => {
                  setSettings({ ...settings, provider: e.target.value });
                  setTestResult(null);
                }}
              >
                {(settings?.providers ?? ["Groq", "Google AI Studio", "OpenRouter", "OpenAI"]).map(
                  (name) => (
                    <option key={name}>{name}</option>
                  )
                )}
              </select>
              {settings && (
                <p className="hint">
                  Answers will use{" "}
                  {settings.provider_models?.[settings.provider] ??
                    settings.model}
                  . No other setup needed.
                </p>
              )}
              <label htmlFor="api-key">API key</label>
              <div className="key-row">
                <div className="eye-field">
                <input
                  id="api-key"
                  type={showKey ? "text" : "password"}
                  value={apiKey}
                  onChange={(e) => {
                    setApiKey(e.target.value);
                    setTestResult(null);
                    setConfirmSave(false);
                  }}
                  placeholder="Paste your API key"
                  autoComplete="off"
                />
                <button
                  type="button"
                  className="eye-toggle"
                  onClick={() => setShowKey((v) => !v)}
                  aria-label={showKey ? "Hide API key" : "Show API key"}
                  title={showKey ? "Hide API key" : "Show API key"}
                >
                  <EyeIcon off={showKey} />
                </button>
                </div>
                <button
                  type="button"
                  className="secondary"
                  onClick={copyKey}
                  disabled={!apiKey}
                >
                  Copy
                </button>
              </div>
              {testResult && (
                <p className={testResult.ok ? "success" : "error"} role="status">
                  {testResult.ok ? "✓ " : "✕ "}
                  {testResult.message}
                </p>
              )}
              {confirmSave && (
                <p className="error">
                  This key failed the test. Click "Save anyway" to save it.
                </p>
              )}
              {error && <p className="error">{error}</p>}
              {message && <p className="success">{message}</p>}
              <div className="key-actions">
                <button className="primary" type="submit" disabled={busy || !settings}>
                  {confirmSave ? "Save anyway" : "Save key"}
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={testKey}
                  disabled={testing || !apiKey.trim()}
                >
                  {testing ? "Testing…" : "Test API key"}
                </button>
              </div>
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
                Your key is stored encrypted and only visible to you here, so
                you can view or copy it anytime.
              </p>
            </form>
          </>
        )}
      </aside>
    </div>
  );
}

function relativeTime(iso) {
  const mins = Math.max(0, Math.floor((Date.now() - new Date(iso)) / 60000));
  if (mins < 1) return "now";
  if (mins < 60) return `${mins}m`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h`;
  return `${Math.floor(hours / 24)}d`;
}

function HistoryPanel({
  user, history, activeRepoId, activeChatId, expandedRepoId,
  onToggleRepo, onNewChat, onSelectChat, onDeleteChat, onDeleteRepo,
  onAddRepository, onClose, openAuth, onExampleRepo,
}) {
  const [query, setQuery] = useState("");
  const searchRef = useRef(null);

  useEffect(() => {
    function onKey(e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchRef.current?.focus();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const q = query.trim().toLowerCase();
  const repos = (history ?? [])
    .map((repo) => ({
      ...repo,
      chats: repo.chats.filter(
        (c) => !q || c.title.toLowerCase().includes(q)
      ),
    }))
    .filter(
      (repo) =>
        !q ||
        `${repo.owner}/${repo.name}`.toLowerCase().includes(q) ||
        repo.chats.length > 0
    );

  return (
    <aside className="history-panel" aria-label="Repositories and chat history">
      <div className="panel-top-row">
      <div className="panel-search">
        <SearchIcon />
        <input
          ref={searchRef}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search repos..."
          aria-label="Search repos and chats"
        />
        <kbd>Ctrl K</kbd>
      </div>
      </div>

      {!user && (
        <div className="panel-guest">
          <div className="panel-heading"><span>Try an example</span></div>
          {EXAMPLE_REPOS.map((example) => (
            <button
              key={example.label}
              className="guest-example"
              onClick={() => onExampleRepo(example)}
            >
              <RepoIcon /> {example.label}
            </button>
          ))}
          <div className="guest-card">
            <strong>Save your history</strong>
            <p>Create an account to keep repositories, chats and your API key.</p>
            <button className="secondary" onClick={openAuth}>
              Create account or sign in
            </button>
          </div>
        </div>
      )}

      {user && (
        <>
          <div className="panel-heading">
            <span>Repositories</span>
            <span>{history?.length ?? 0}</span>
          </div>
          <div className="panel-list">
            {repos.length === 0 && (
              <p className="hint panel-empty">
                {q
                  ? "No repos or chats match your search."
                  : "No repositories yet. Add one below."}
              </p>
            )}
            {repos.map((repo) => {
              const expanded = expandedRepoId === repo.id || Boolean(q);
              return (
                <div key={repo.id} className="panel-repo">
                  <div className="repo-row-wrap">
                  <button
                    className={
                      repo.id === activeRepoId
                        ? "repo-row active"
                        : "repo-row"
                    }
                    onClick={() => onToggleRepo(repo)}
                  >
                    <span className="repo-icon"><RepoIcon /></span>
                    <span className="repo-meta">
                      <strong>{repo.name}</strong>
                      <span>
                        {repo.owner} ·{" "}
                        {repo.status === "ready"
                          ? `${repo.chunks_indexed} chunks`
                          : repo.status === "error"
                            ? "indexing failed"
                            : "not indexed"}
                      </span>
                    </span>
                    <span
                      className={
                        repo.status === "ready"
                          ? "status-dot ready"
                          : repo.status === "error"
                            ? "status-dot error"
                            : "status-dot"
                      }
                      aria-hidden="true"
                    />
                  </button>
                  <button
                    className="repo-delete"
                    onClick={() => onDeleteRepo(repo)}
                    aria-label={`Remove ${repo.name} from history`}
                    title="Remove repo and its chats"
                  >
                    <TrashIcon />
                  </button>
                  </div>
                  {expanded && (
                    <div className="repo-chats">
                      <button
                        className="new-chat"
                        onClick={() => onNewChat(repo)}
                      >
                        + New chat
                      </button>
                      {repo.chats.map((c) => (
                        <div
                          key={c.id}
                          className={
                            c.id === activeChatId
                              ? "chat-row active"
                              : "chat-row"
                          }
                        >
                          <button
                            className="chat-open"
                            onClick={() => onSelectChat(repo, c)}
                            title={c.title}
                          >
                            <ChatIcon />
                            <span className="chat-title">{c.title}</span>
                            <span className="chat-time">
                              {relativeTime(c.updated_at)}
                            </span>
                          </button>
                          <button
                            className="chat-delete"
                            onClick={() => onDeleteChat(c)}
                            aria-label={`Delete chat ${c.title}`}
                            title="Delete chat"
                          >
                            <TrashIcon />
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </>
      )}

      <button className="add-repo" onClick={onAddRepository}>
        + Add repo URL
      </button>
    </aside>
  );
}

export default function App() {
  const [page, setPage] = useState("chat"); // chat | about | how | auth
  const [authMode, setAuthMode] = useState("signup");
  const [user, setUser] = useState(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [theme, setTheme] = useState(
    () =>
      localStorage.getItem("gitcontext_theme") ||
      (window.matchMedia?.("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light")
  );

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("gitcontext_theme", theme);
  }, [theme]);

  const [url, setUrl] = useState("");
  const [repo, setRepo] = useState(null);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [history, setHistory] = useState([]);
  const [panelOpen, setPanelOpen] = useState(true);
  const [activeChatId, setActiveChatId] = useState(null);
  const [expandedRepoId, setExpandedRepoId] = useState(null);
  const [toast, setToast] = useState(null);

  function showToast(text) {
    setToast(text);
    window.setTimeout(() => setToast(null), 3200);
  }
  const chatScrollRef = useRef(null);
  const repoUrlRef = useRef(null);
  const [urlHighlight, setUrlHighlight] = useState(false);
  const prevRepoRef = useRef(null);
  const askAbortRef = useRef(null);
  const demoPendingRef = useRef(false);
  const [serverWaking, setServerWaking] = useState(false);
  const [editingRepo, setEditingRepo] = useState(false);

  async function refreshHistory() {
    if (!getToken()) return;
    try {
      setHistory(await getHistory());
    } catch {
      /* panel simply stays as it is */
    }
  }

  useEffect(() => {
    if (user) refreshHistory();
    else setHistory([]);
  }, [user]);

  useEffect(() => {
    if (getToken()) {
      // Backend may be waking from sleep: retry before giving up,
      // and only clear the token if it is truly invalid (401).
      const tryMe = (attempt) =>
        me()
          .then(setUser)
          .catch((err) => {
            if (String(err.message).includes("401") || attempt >= 3) {
              if (String(err.message).includes("401")) setToken(null);
            } else {
              setTimeout(() => tryMe(attempt + 1), 4000);
            }
          });
      tryMe(0);
    }
  }, []);

  // Ping the backend on load so free-tier wake-up starts early;
  // show a waking state if it takes more than a few seconds.
  useEffect(() => {
    let done = false;
    const timer = window.setTimeout(() => { if (!done) setServerWaking(true); }, 3000);
    healthCheck()
      .catch(() => {})
      .finally(() => { done = true; window.clearTimeout(timer); setServerWaking(false); });
    return () => { done = true; window.clearTimeout(timer); };
  }, []);

  // Poll indexing status until the repo is ready (or errors).
  useEffect(() => {
    if (!repo || ["ready", "error", "cancelled"].includes(repo.status)) return;
    const timer = setInterval(async () => {
      try {
        const updated = await getRepoStatus(repo.id);
        setRepo(updated);
        if (updated.status === "ready") {
          setEditingRepo(false);
          if (demoPendingRef.current) {
            demoPendingRef.current = false;
            handleAsk(DEMO_QUESTION, updated);
          }
        }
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

  async function indexUrl(value, force = false) {
    prevRepoRef.current =
      repo?.status === "ready" ? { repo, url: repo.url } : null;
    setError("");
    setMessages([]);
    setActiveChatId(null);
    try {
      const created = await createRepo(value.trim(), force);
      setRepo(created);
      setExpandedRepoId(created.id);
      refreshHistory();
      if (created.status === "ready" && demoPendingRef.current) {
        demoPendingRef.current = false;
        handleAsk(DEMO_QUESTION, created);
      }
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCancelIndexing() {
    if (!repo || !["indexing", "pending"].includes(repo.status)) return;
    const cancellingId = repo.id;
    const prev = prevRepoRef.current;
    try { await cancelIndexing(cancellingId); } catch { /* still restore UI */ }
    if (prev) {
      setRepo(prev.repo);
      setUrl(prev.url);
      setExpandedRepoId(prev.repo.id);
    } else {
      setRepo(null);
      setUrl("");
      setExpandedRepoId(null);
    }
    setMessages([]);
    setActiveChatId(null);
    showToast("Indexing cancelled");
    refreshHistory();
    repoUrlRef.current?.focus();
  }

  useEffect(() => {
    if (!repo || !["indexing", "pending"].includes(repo.status)) return;
    const onKey = (e) => { if (e.key === "Escape") handleCancelIndexing(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [repo]);

  function handleIndex(e) {
    e.preventDefault();
    const force = repo?.status === "ready" && url.trim() === repo.url;
    indexUrl(url, force);
  }

  function handleTryDemo() {
    demoPendingRef.current = true;
    setUrl(DEMO_REPO.url);
    indexUrl(DEMO_REPO.url);
  }

  function handleExampleRepo(example) {
    setUrl(example.url);
    indexUrl(example.url);
  }

  function selectRepo(repoRow) {
    setEditingRepo(false);
    setRepo(repoRow);
    setUrl(repoRow.url);
    setExpandedRepoId(repoRow.id);
    setActiveChatId(null);
    setMessages([]);
    setError("");
  }

  function toggleRepo(repoRow) {
    if (expandedRepoId === repoRow.id && repo?.id === repoRow.id) {
      setExpandedRepoId(null);
    } else {
      selectRepo(repoRow);
    }
  }

  async function handleNewChat(repoRow) {
    selectRepo(repoRow);
    if (!user) return;
    try {
      const created = await createChat(repoRow.id);
      setActiveChatId(created.id);
      refreshHistory();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSelectChat(repoRow, chatRow) {
    setError("");
    try {
      const detail = await getChat(chatRow.id);
      setEditingRepo(false);
      setRepo(repoRow);
      setUrl(repoRow.url);
      setExpandedRepoId(repoRow.id);
      setActiveChatId(detail.id);
      setMessages(
        detail.messages.map((m) => ({
          role: m.role,
          text: m.content,
          citations: m.citations,
          mode: m.mode,
          at: m.created_at,
        }))
      );
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteRepo(repoRow) {
    try {
      await deleteHistoryRepo(repoRow.id);
      if (repo?.id === repoRow.id) {
        setRepo(null);
        setUrl("");
        setMessages([]);
        setActiveChatId(null);
      }
      if (expandedRepoId === repoRow.id) setExpandedRepoId(null);
      showToast("Repository removed");
      refreshHistory();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteChat(chatRow) {
    try {
      await deleteChat(chatRow.id);
      if (activeChatId === chatRow.id) {
        setActiveChatId(null);
        setMessages([]);
      }
      showToast("Chat deleted");
      refreshHistory();
    } catch (err) {
      setError(err.message);
    }
  }

  function handleAddRepository() {
    setEditingRepo(true);
    setUrl("");
    repoUrlRef.current?.focus();
    setUrlHighlight(true);
    window.setTimeout(() => setUrlHighlight(false), 1600);
  }

  async function handleAsk(text, repoOverride) {
    const q = (text ?? question).trim();
    const targetRepo = repoOverride ?? repo;
    if (!q || !targetRepo || targetRepo.status !== "ready" || busy) return;
    setQuestion("");
    setBusy(true);
    setMessages((m) => [...m, { role: "user", text: q, at: new Date().toISOString() }]);
    // Placeholder assistant message that fills in as tokens stream.
    setMessages((m) => [
      ...m,
      { role: "assistant", text: "", citations: [], mode: "llm",
        at: new Date().toISOString(), streaming: true },
    ]);
    const patchLast = (patch) =>
      setMessages((m) => {
        const next = [...m];
        const last = next[next.length - 1];
        if (last?.role === "assistant") {
          next[next.length - 1] = {
            ...last,
            ...(typeof patch === "function" ? patch(last) : patch),
          };
        }
        return next;
      });
    const controller = new AbortController();
    askAbortRef.current = controller;
    try {
      await chatStream(targetRepo.id, q, activeChatId, (event) => {
        if (event.type === "meta") {
          if (event.chat_id) setActiveChatId(event.chat_id);
          patchLast({ citations: event.citations, mode: event.mode });
        } else if (event.type === "token") {
          patchLast((last) => ({ text: last.text + event.text }));
        } else if (event.type === "done") {
          patchLast({ streaming: false });
        }
      }, controller.signal);
      patchLast({ streaming: false });
      refreshHistory();
    } catch (err) {
      if (err.name === "AbortError") {
        patchLast((last) => ({
          streaming: false,
          text: last.text ? `${last.text}\n\n_Stopped._` : "Stopped.",
        }));
        showToast("Response stopped");
      } else {
        patchLast({
          streaming: false,
          text: `That question failed: ${err.message}. Check the backend is running, then ask again.`,
        });
      }
    } finally {
      askAbortRef.current = null;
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
    setHistory([]);
    setActiveChatId(null);
    // Nothing from the signed-in session stays on screen after logout.
    setMessages([]);
    setRepo(null);
    setUrl("");
    setExpandedRepoId(null);
    setError("");
  }

  const ready = repo?.status === "ready";

  return (
    <div className={panelOpen && page === "chat" ? "app panel-open" : "app"}>
      <header className="topbar">
        <button
          className="hamburger"
          onClick={() => { setPage("chat"); setPanelOpen((open) => !open); }}
          aria-label={panelOpen ? "Hide repositories & history" : "Show repositories & history"}
          title={panelOpen ? "Hide repositories & history" : "Show repositories & history"}
        >
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
            <path d="M4 7h16M4 12h16M4 17h16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </button>
        <button
          className="brand brand-home"
          onClick={() => {
            setPage("chat");
            setMessages([]);
            setRepo(null);
            setUrl("");
            setActiveChatId(null);
            setExpandedRepoId(null);
            setError("");
            setQuestion("");
            setEditingRepo(false);
          }}
          aria-label="GitContext home"
          title="Home"
        >
          <LogoMark />
          <span className="wordmark">GitContext</span>
        </button>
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
        {page === "chat" && (
          <form
            className={urlHighlight ? "nav-repo-pill highlight" : "nav-repo-pill"}
            onSubmit={(e) => { setEditingRepo(false); handleIndex(e); }}
          >
            <RepoIcon />
            <label className="sr-only" htmlFor="repo-url">GitHub repository URL</label>
            <input
              id="repo-url"
              ref={repoUrlRef}
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://github.com/owner/repo"
              required
            />
            {repo?.status === "ready" && (
              <span className="nav-repo-ready"><span className="status-dot ready" aria-hidden="true" />Ready</span>
            )}
            <button type="submit" className="nav-repo-reindex">
              {repo?.status === "ready" ? "↻ Re-Index" : "Index repo"}
            </button>
          </form>
        )}
        <div className="top-actions">
          <ThemeToggle
            theme={theme}
            onToggle={() => setTheme(theme === "dark" ? "light" : "dark")}
          />
          <button className="secondary settings-btn" onClick={() => setSettingsOpen(true)}>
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
          {panelOpen && (
            <div
              className="panel-backdrop"
              onClick={() => setPanelOpen(false)}
              aria-hidden="true"
            />
          )}
          {panelOpen && (
            <HistoryPanel
              user={user}
              history={history}
              activeRepoId={repo?.id}
              activeChatId={activeChatId}
              expandedRepoId={expandedRepoId}
              onToggleRepo={toggleRepo}
              onNewChat={handleNewChat}
              onSelectChat={handleSelectChat}
              onDeleteChat={handleDeleteChat}
              onDeleteRepo={handleDeleteRepo}
              onAddRepository={handleAddRepository}
              onExampleRepo={handleExampleRepo}
              onClose={() => setPanelOpen(false)}
              openAuth={() => {
                setAuthMode("signup");
                setPage("auth");
              }}
            />
          )}
          <div className="chat-main">
          <div className="repo-bar">
            {repo && (repo.status === "error" || (repo.status === "ready" && editingRepo)) && (
              <p className="status-line" role="status">
                <span className={`status-dot ${repo.status}`} aria-hidden="true" />
                {repo.status === "ready" && editingRepo && (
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
                  <>Indexing {repo.owner}/{repo.name}…</>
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
            {serverWaking && !error && (
              <div className="waking-banner" role="status">
                <span className="waking-dot" aria-hidden="true" />
                <span>
                  <strong>Waking up the server…</strong> First visit can
                  take about 20 seconds.
                </span>
                <span className="waking-bar"><span /></span>
              </div>
            )}
            {error && (
              <div className="error-banner" role="alert">
                <span>{error}</span>
                <button
                  type="button"
                  onClick={() => { setError(""); if (url.trim()) indexUrl(url); }}
                >
                  Retry
                </button>
              </div>
            )}
            {(repo?.status === "indexing" || repo?.status === "pending") && (
              <div className="index-progress" role="status">
                <span>
                  {repo.status === "pending"
                    ? `Queued ${repo.owner}/${repo.name}…`
                    : `Indexing ${repo.owner}/${repo.name} — ${repo.progress_stage ?? "working"}${
                        repo.progress_total
                          ? ` ${repo.progress_current} of ${repo.progress_total}`
                          : ""
                      }`}
                </span>
                <div className="progress-track">
                  <div
                    className={
                      repo.progress_total
                        ? "progress-fill"
                        : "progress-fill indeterminate"
                    }
                    style={
                      repo.progress_total
                        ? {
                            width: `${Math.min(
                              100,
                              Math.round(
                                (repo.progress_current / repo.progress_total) * 100
                              )
                            )}%`,
                          }
                        : undefined
                    }
                  />
                </div>
                {repo.progress_total > 0 && (
                  <span>
                    {Math.min(
                      100,
                      Math.round((repo.progress_current / repo.progress_total) * 100)
                    )}
                    %
                  </span>
                )}
                <button
                  type="button"
                  className="cancel-indexing"
                  onClick={handleCancelIndexing}
                >
                  Cancel <kbd>Esc</kbd>
                </button>
              </div>
            )}          </div>

          <section className="chat-box" aria-label="Chat">
            <div className="chat-scroll" ref={chatScrollRef}>
              {messages.length === 0 && (
                <div className={ready ? "chat-empty" : "chat-empty split"}>
                  <div className="chat-empty-main">
                  <h1>Ask a codebase anything. Check every answer.</h1>
                  {ready ? (
                    <p>The repo is indexed. Ask a question below, or start with one of these:</p>
                  ) : (
                    <>
                      <ol className="steps-flow">
                        <li><span>1</span>Paste repo URL</li>
                        <li aria-hidden="true" className="steps-arrow">→</li>
                        <li><span>2</span>Index codebase</li>
                        <li aria-hidden="true" className="steps-arrow">→</li>
                        <li><span>3</span>Ask with citations</li>
                      </ol>
                      <button type="button" className="demo-btn" onClick={handleTryDemo}>
                        ▶ Try the demo — no signup, no API key
                      </button>
                      <p className="hint demo-note">
                        Indexes GitContext itself and answers a sample question
                        with citations.
                      </p>
                      <p className="hint">Or try an example:</p>
                      <div className="sample-row">
                        {EXAMPLE_REPOS.map((example) => (
                          <button
                            key={example.label}
                            className="sample"
                            onClick={() => handleExampleRepo(example)}
                          >
                            {example.label}
                          </button>
                        ))}
                      </div>
                    </>
                  )}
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
                  {!ready && (
                    <aside className="preview-card" aria-hidden="true">
                      <p className="preview-question">Where is login handled?</p>
                      <p className="preview-answer">
                        Authentication runs through{" "}
                        <code>verifyPassword</code>
                        <sup className="cite-marker">1</sup> and issues a
                        hashed session token stored on login
                        <sup className="cite-marker">2</sup>.
                      </p>
                      <div className="preview-chips">
                        <span><b>1</b> server/auth.js · 14-26</span>
                        <span><b>2</b> server.js · 140-149</span>
                      </div>
                    </aside>
                  )}
                </div>
              )}

              {messages.map((msg, i) =>
                msg.role === "user" ? (
                  <div key={i} className="msg-row user">
                    <div className="user-wrap">
                      <div className="bubble user-bubble">{msg.text}</div>
                      {msg.at && <p className="msg-time">You · {formatTime(msg.at)}</p>}
                    </div>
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
                          <span> cited locations</span>
                        )}
                        {msg.at && <span> · {formatTime(msg.at)}</span>}
                      </p>
                      {msg.streaming && !msg.text ? (
                        <p className="thinking">Reading the code…</p>
                      ) : (
                        <AnswerText text={msg.text} />
                      )}
                      {msg.citations?.length > 0 && (
                        <ul className="cite-chips">
                          {msg.citations.map((c, j) => (
                            <li key={j} className="cite-item">
                              <a href={c.url} target="_blank" rel="noreferrer">
                                <span className="chip-num">{j + 1}</span>
                                {citationLabel(c)}
                              </a>
                              {c.snippet && (
                                <div className="cite-popover" role="tooltip">
                                  <p className="cite-popover-head">
                                    {c.chunk_type === "commit"
                                      ? `commit ${c.commit_sha?.slice(0, 7) ?? ""}`
                                      : `${c.path.split("/").pop()} · lines ${c.start_line}-${c.end_line}`}
                                  </p>
                                  <pre>{c.snippet.slice(0, 400)}</pre>
                                </div>
                              )}
                            </li>
                          ))}
                        </ul>
                      )}
                      {!msg.streaming && msg.text && (
                      <button
                        className="copy-answer"
                        onClick={() => {
                          navigator.clipboard?.writeText(msg.text);
                          showToast("Answer copied");
                        }}
                        aria-label="Copy answer"
                        title="Copy answer"
                      >
                        <CopyIcon />
                      </button>
                      )}
                    </div>
                  </div>
                )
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
                placeholder={ready ? "Ask about this codebase" : "Paste a repo URL above to start asking..."}
                disabled={!ready}
              />
              {busy ? (
                <button
                  type="button"
                  className="ask-icon-btn stop"
                  onClick={() => askAbortRef.current?.abort()}
                  aria-label="Stop response"
                  title="Stop response"
                >
                  <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
                    <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" />
                  </svg>
                </button>
              ) : (
                <button
                  type="submit"
                  className="ask-icon-btn"
                  disabled={!ready || !question.trim()}
                  aria-label="Ask"
                  title="Ask"
                >
                  <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
                    <path d="M12 19V5M5 12l7-7 7 7" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </button>
              )}
            </form>
          </section>
          <p className="foot-note">
            Answers are grounded in the indexed repository. Citations link to
            the exact file or commit.
          </p>
          </div>
        </main>
      )}

      {toast && (
        <div className="toast" role="status">
          <span className="toast-check" aria-hidden="true">✓</span> {toast}
        </div>
      )}

      {settingsOpen && (
        <SettingsDrawer
          showToast={showToast}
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
