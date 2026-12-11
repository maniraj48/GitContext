"""Code-aware chunking.

Instead of splitting files into random fixed-size pieces, we split on
meaningful boundaries so every chunk makes sense on its own:

- Python: AST walk -> one chunk per function / class / method.
- JS/TS: regex for function / class / arrow-function declarations,
  falling back to line windows.
- Markdown: one chunk per heading section (README included).
- Everything else: overlapping line windows.

Roadmap: swap the JS/TS regex (and add more languages) for Tree-sitter.
"""
from __future__ import annotations

import ast
import re
from dataclasses import asdict, dataclass, field

LANGUAGE_BY_EXT = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".md": "markdown",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".c": "c",
    ".cpp": "cpp",
    ".html": "html",
    ".css": "css",
    ".json": "json",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".toml": "toml",
    ".txt": "text",
}

WINDOW_LINES = 80
WINDOW_OVERLAP = 10
MAX_CHUNK_CHARS = 6000


@dataclass
class Chunk:
    text: str
    path: str
    symbol: str | None
    chunk_type: str  # function|class|method|module|section|window|commit
    language: str
    start_line: int
    end_line: int
    repo_id: int = 0
    commit_sha: str | None = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Chunk":
        return cls(**data)


def language_for(path: str) -> str:
    name = path.rsplit("/", 1)[-1]
    if name.upper().startswith("README"):
        return "markdown"
    dot = path.rfind(".")
    return LANGUAGE_BY_EXT.get(path[dot:].lower(), "text") if dot >= 0 else "text"


def _window_chunks(path: str, source: str, language: str) -> list[Chunk]:
    lines = source.splitlines()
    chunks: list[Chunk] = []
    step = WINDOW_LINES - WINDOW_OVERLAP
    for start in range(0, max(len(lines), 1), step):
        end = min(start + WINDOW_LINES, len(lines))
        text = "\n".join(lines[start:end]).strip()
        if text:
            chunks.append(
                Chunk(text[:MAX_CHUNK_CHARS], path, None, "window", language,
                      start + 1, end)
            )
        if end >= len(lines):
            break
    return chunks


def _python_chunks(path: str, source: str) -> list[Chunk]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return _window_chunks(path, source, "python")

    lines = source.splitlines()
    chunks: list[Chunk] = []

    def add(node: ast.AST, symbol: str, chunk_type: str) -> None:
        start = node.lineno  # type: ignore[attr-defined]
        end = node.end_lineno or start  # type: ignore[attr-defined]
        # Include decorators so the chunk shows routes/registration too.
        decorators = getattr(node, "decorator_list", [])
        if decorators:
            start = min(start, min(d.lineno for d in decorators))
        text = "\n".join(lines[start - 1:end]).strip()
        if text:
            chunks.append(
                Chunk(text[:MAX_CHUNK_CHARS], path, symbol, chunk_type,
                      "python", start, end)
            )

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            add(node, node.name, "function")
        elif isinstance(node, ast.ClassDef):
            add(node, node.name, "class")
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    add(child, f"{node.name}.{child.name}", "method")

    if not chunks:  # script-style file with no defs/classes
        return _window_chunks(path, source, "python")
    return chunks


_JS_DECL = re.compile(
    r"^(?:export\s+(?:default\s+)?)?(?:async\s+)?"
    r"(?:function\s+(\w+)|class\s+(\w+)|const\s+(\w+)\s*=\s*(?:async\s*)?\()",
    re.MULTILINE,
)


def _js_chunks(path: str, source: str, language: str) -> list[Chunk]:
    matches = list(_JS_DECL.finditer(source))
    if not matches:
        return _window_chunks(path, source, language)
    lines = source.splitlines()
    chunks: list[Chunk] = []
    for i, match in enumerate(matches):
        start_line = source[: match.start()].count("\n") + 1
        next_start = (
            source[: matches[i + 1].start()].count("\n") + 1
            if i + 1 < len(matches)
            else len(lines) + 1
        )
        end_line = next_start - 1
        symbol = next(g for g in match.groups() if g)
        chunk_type = "class" if match.group(2) else "function"
        text = "\n".join(lines[start_line - 1:end_line]).strip()
        if text:
            chunks.append(
                Chunk(text[:MAX_CHUNK_CHARS], path, symbol, chunk_type,
                      language, start_line, end_line)
            )
    return chunks


def _markdown_chunks(path: str, source: str) -> list[Chunk]:
    lines = source.splitlines()
    chunks: list[Chunk] = []
    heading, start, buffer = None, 1, []

    def flush(end_line: int) -> None:
        text = "\n".join(buffer).strip()
        if text:
            chunks.append(
                Chunk(text[:MAX_CHUNK_CHARS], path, heading, "section",
                      "markdown", start, end_line)
            )

    for idx, line in enumerate(lines, start=1):
        if line.startswith("#") and buffer:
            flush(idx - 1)
            heading, start, buffer = line.lstrip("# ").strip(), idx, [line]
        else:
            if line.startswith("#") and heading is None:
                heading, start = line.lstrip("# ").strip(), idx
            buffer.append(line)
    flush(len(lines))
    return chunks or _window_chunks(path, source, "markdown")


def chunk_file(path: str, source: str) -> list[Chunk]:
    """Split one file into code-aware chunks."""
    language = language_for(path)
    if language == "python":
        return _python_chunks(path, source)
    if language in ("javascript", "typescript"):
        return _js_chunks(path, source, language)
    if language == "markdown":
        return _markdown_chunks(path, source)
    return _window_chunks(path, source, language)
