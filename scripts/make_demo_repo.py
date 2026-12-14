#!/usr/bin/env python3
"""Build the demo target repository `work/pulse-ledger` from the versioned template.

Three commits are created with fixed dates so the scan output (head, recent commits) is stable
and a judge can reproduce the exact same starting point on their machine.

    python scripts/make_demo_repo.py            # build or rebuild
    python scripts/make_demo_repo.py --check    # build and run the target's own test suite
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "examples" / "pulse-ledger"
TARGET = ROOT / "work" / "pulse-ledger"

COMMITS = [
    ("part1", "feat: append-only ledger core with transfer, cancel and balance", "2026-12-10T09:12:00+09:00"),
    ("part2", "docs: publish the reversal model and agent rules", "2026-12-11T14:03:00+09:00"),
    ("part3", "docs: add a development section to the README", "2026-12-12T10:41:00+09:00"),
    ("part4", "chore: add pytest-cov to dev requirements", "2026-12-13T16:26:00+09:00"),
]


def _git(repo: Path, *args: str, env: dict | None = None) -> str:
    merged = os.environ.copy()
    merged.update(
        {
            "GIT_AUTHOR_NAME": "pulse-team",
            "GIT_AUTHOR_EMAIL": "dev@pulse.example",
            "GIT_COMMITTER_NAME": "pulse-team",
            "GIT_COMMITTER_EMAIL": "dev@pulse.example",
        }
    )
    merged.update(env or {})
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=merged)
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def _overlay(source: Path, target: Path) -> None:
    for path in source.rglob("*"):
        if path.is_dir():
            continue
        destination = target / path.relative_to(source)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)


def build(target: Path | None = None, force: bool = True) -> Path:
    repo = Path(target) if target else TARGET
    if repo.exists() and force:
        shutil.rmtree(repo)
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    for part, message, date in COMMITS:
        _overlay(TEMPLATE / part, repo)
        _git(repo, "add", "-A")
        _git(repo, "commit", "-m", message, env={"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date})
    return repo


def check(repo: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"], cwd=repo, capture_output=True, text=True
    )
    sys.stdout.write(result.stdout[-1500:])
    if result.returncode != 0:
        raise SystemExit("target repository tests failed:\n" + result.stderr[-1500:])


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the nightshift demo repository")
    parser.add_argument("--check", action="store_true", help="run the target's pytest suite after building")
    args = parser.parse_args()
    repo = build()
    print(f"built {repo}")
    print(_git(repo, "log", "--pretty=%h %ad %s", "--date=short"))
    if args.check:
        check(repo)


if __name__ == "__main__":
    main()
