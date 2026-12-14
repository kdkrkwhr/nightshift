"""Reading the target repository. Every read here is real: paths are resolved, files opened."""

from __future__ import annotations

import fnmatch
import hashlib
import re
from pathlib import Path

from .models import Evidence

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", "node_modules", ".venv", "venv", "runs", "state"}


def safe_path(repo: Path, rel: str) -> Path:
    """Resolve `rel` inside `repo`, refusing anything that escapes it or hits a skipped dir."""
    if not rel:
        raise ValueError("path is required")
    candidate = (repo / rel).resolve()
    root = repo.resolve()
    if root not in candidate.parents and candidate != root:
        raise ValueError(f"path escapes the repository: {rel}")
    if any(part in SKIP_DIRS for part in candidate.relative_to(root).parts):
        raise ValueError(f"path is not readable: {rel}")
    return candidate


def read_lines(repo: Path, rel: str, start: int = 1, end: int = 120) -> tuple[list[str], int]:
    path = safe_path(repo, rel)
    if not path.is_file():
        raise ValueError(f"not a file: {rel}")
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    start = max(1, start)
    end = min(len(lines), max(start, end))
    return [f"{number:>4}: {lines[number - 1]}" for number in range(start, end + 1)], len(lines)


def grep(
    repo: Path,
    pattern: str,
    *,
    glob: str = "**/*.py",
    max_hits: int = 20,
    ignore_case: bool = True,
) -> list[Evidence]:
    regex = re.compile(pattern, re.IGNORECASE if ignore_case else 0)
    hits: list[Evidence] = []
    for path in sorted(repo.glob(glob)):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            if regex.search(line):
                hits.append(Evidence(str(path.relative_to(repo)), number, line.strip()))
                if len(hits) >= max_hits:
                    return hits
    return hits


def find_definition(repo: Path, symbol: str) -> Evidence | None:
    """Find `def symbol(`, `class Symbol` or `SYMBOL =` — proof that a capability exists."""
    pattern = rf"(def\s+{re.escape(symbol)}\s*\(|class\s+{re.escape(symbol)}\b|{re.escape(symbol)}\s*=)"
    hits = grep(repo, pattern, ignore_case=False, max_hits=1)
    return hits[0] if hits else None


def heading_line(repo: Path, rel: str, heading: str) -> Evidence | None:
    path = safe_path(repo, rel)
    if not path.is_file():
        return None
    needle = heading.strip().lower()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.strip().lower().startswith("#") and needle in line.lower():
            return Evidence(rel, number, line.strip())
    return None


def sha256_file(path: Path | str) -> str | None:
    target = Path(path)
    if not target.exists() or not target.is_file():
        return None
    return hashlib.sha256(target.read_bytes()).hexdigest()


def matches_any(rel_path: str, patterns: list[str]) -> str | None:
    name = Path(rel_path).name
    for pattern in patterns:
        if fnmatch.fnmatch(name, pattern) or fnmatch.fnmatch(rel_path, pattern):
            return pattern
    return None
