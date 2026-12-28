"""Clone a GitHub repo, walk its files, and read its commit history."""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from ..config import settings
from .chunker import Chunk

GITHUB_URL = re.compile(
    r"^https://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$"
)

IGNORED_DIRS = {
    ".git", "node_modules", "venv", ".venv", "__pycache__", "dist", "build",
    ".next", "target", ".idea", ".vscode", "vendor", ".cache",
}
IGNORED_FILES = {".env", ".env.local", "package-lock.json", "yarn.lock",
                 "pnpm-lock.yaml", "poetry.lock"}
INDEXABLE_EXTS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".md", ".txt", ".java", ".go",
    ".rs", ".c", ".h", ".cpp", ".hpp", ".html", ".css", ".json", ".yml",
    ".yaml", ".toml",
}
MAX_DIFF_CHARS = 4000


@dataclass
class Commit:
    sha: str
    author: str
    date: str
    message: str
    files: list[str]
    diff_excerpt: str

    def to_chunk(self) -> Chunk:
        text = (
            f"Commit {self.sha[:10]} by {self.author} on {self.date}\n"
            f"Message: {self.message}\n"
            f"Files changed: {', '.join(self.files)}\n\n{self.diff_excerpt}"
        )
        return Chunk(
            text=text[:6000],
            path=self.files[0] if self.files else "",
            symbol=self.message.splitlines()[0][:120] if self.message else self.sha[:10],
            chunk_type="commit",
            language="git",
            start_line=1,
            end_line=1,
            commit_sha=self.sha,
            metadata={"author": self.author, "date": self.date,
                      "files": self.files},
        )


def parse_github_url(url: str) -> tuple[str, str]:
    match = GITHUB_URL.match(url.strip())
    if not match:
        raise ValueError(
            "Only public GitHub repo URLs are supported, "
            "e.g. https://github.com/owner/repo"
        )
    return match.group(1), match.group(2)


class GitCancelled(Exception):
    pass


def _git(cwd: Path | None, *args: str, cancel_event=None) -> str:
    proc = subprocess.Popen(
        ["git", *args], cwd=cwd, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True,
    )
    try:
        while True:
            try:
                out, err = proc.communicate(timeout=0.25)
                break
            except subprocess.TimeoutExpired:
                if cancel_event is not None and cancel_event.is_set():
                    proc.kill()
                    proc.communicate()
                    raise GitCancelled("git operation cancelled")
    except GitCancelled:
        raise
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {err.strip()[:500]}")
    return out


def repo_dir(owner: str, name: str) -> Path:
    return settings.repos_dir / f"{owner}__{name}"


def clone_or_update(owner: str, name: str, branch: str | None, cancel_event=None) -> Path:
    path = repo_dir(owner, name)
    url = f"https://github.com/{owner}/{name}.git"
    if (path / ".git").exists():
        _git(path, "fetch", "--all", "--prune", cancel_event=cancel_event)
        target = branch or _git(path, "rev-parse", "--abbrev-ref", "HEAD").strip()
        _git(path, "checkout", target, cancel_event=cancel_event)
        _git(path, "pull", "--ff-only", cancel_event=cancel_event)
    else:
        args = ["clone"]
        if settings.clone_depth > 0:
            args += ["--depth", str(settings.clone_depth)]
        if branch:
            args += ["--branch", branch]
        _git(None, *args, url, str(path), cancel_event=cancel_event)
    return path


def head_sha(path: Path) -> str:
    return _git(path, "rev-parse", "HEAD").strip()


def current_branch(path: Path) -> str:
    return _git(path, "rev-parse", "--abbrev-ref", "HEAD").strip()


def is_indexable(rel_path: Path, size: int) -> bool:
    if any(part in IGNORED_DIRS for part in rel_path.parts):
        return False
    if rel_path.name in IGNORED_FILES or rel_path.name.startswith(".env"):
        return False  # never index secrets
    if rel_path.name.upper().startswith("README"):
        return size <= settings.max_file_bytes
    if rel_path.suffix.lower() not in INDEXABLE_EXTS:
        return False
    return size <= settings.max_file_bytes


def iter_indexable_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if is_indexable(rel, path.stat().st_size):
            files.append(rel)
    return files


def read_file(root: Path, rel_path: Path) -> str | None:
    try:
        return (root / rel_path).read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None


def changed_files(root: Path, old_sha: str, new_sha: str) -> tuple[list[str], list[str]]:
    """Return (changed_or_added, deleted) paths between two commits."""
    out = _git(root, "diff", "--name-status", old_sha, new_sha)
    changed, deleted = [], []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status, path = parts[0], parts[-1]
        if status.startswith("D"):
            deleted.append(path)
        else:
            changed.append(path)
    return changed, deleted


def read_commits(root: Path, since_sha: str | None = None) -> list[Commit]:
    """Read recent commits (or only new ones since `since_sha`) with diffs."""
    rev_range = f"{since_sha}..HEAD" if since_sha else "HEAD"
    log = _git(
        root, "log", rev_range, f"--max-count={settings.max_commits}",
        "--pretty=format:%H%x1f%an%x1f%ad%x1f%B%x1e", "--date=short",
    )
    commits: list[Commit] = []
    for record in log.split("\x1e"):
        record = record.strip("\n")
        if not record.strip():
            continue
        sha, author, date, message = (record.split("\x1f", 3) + ["", "", "", ""])[:4]
        sha = sha.strip()
        files = _git(root, "show", "--pretty=format:", "--name-only", sha)
        diff = _git(root, "show", "--pretty=format:", "--unified=2", sha)
        commits.append(
            Commit(
                sha=sha,
                author=author.strip(),
                date=date.strip(),
                message=message.strip(),
                files=[f for f in files.splitlines() if f.strip()],
                diff_excerpt=diff[:MAX_DIFF_CHARS],
            )
        )
    return commits
