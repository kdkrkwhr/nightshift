"""Shared fixtures. Every test runs against a throwaway copy of the demo workspace, so the
event order of one test can never leak into another."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))
sys.path.insert(0, str(PROJECT / "scripts"))

from nightshift.config import load_settings  # noqa: E402
from nightshift.events import load_events  # noqa: E402


def _specforge_scripts() -> Path:
    candidates = [
        PROJECT / "refs" / "specforge" / "skills" / "specforge" / "scripts",
        PROJECT.parent / "refs" / "specforge" / "skills" / "specforge" / "scripts",
    ]
    for candidate in candidates:
        if (candidate / "scan_context.py").exists():
            return candidate
    pytest.skip("specforge 를 찾지 못했습니다. refs/specforge 를 클론하세요.")


@pytest.fixture(scope="session")
def repo_template(tmp_path_factory) -> Path:
    from make_demo_repo import build  # noqa: WPS433

    template = tmp_path_factory.mktemp("template") / "pulse-ledger"
    return build(template)


def build_workspace(root: Path, repo_template: Path) -> dict:
    """A demo workspace rooted at `root`: events, policies, a fresh copy of the target repo."""
    for name in ("data", "policies", "examples"):
        shutil.copytree(PROJECT / name, root / name)
    repo = root / "work" / "pulse-ledger"
    shutil.copytree(repo_template, repo, symlinks=True)

    settings = load_settings(
        project_root=root,
        repo_path=repo,
        events_path=root / "data" / "events" / "demo.jsonl",
        state_dir=root / "state",
        specforge_home=_specforge_scripts(),
        model="scripted",
    )
    settings.ensure_dirs()
    events = {event.id: event for event in load_events(settings.events_path)}
    return {"root": root, "repo": repo, "settings": settings, "events": events}


@pytest.fixture()
def workspace(tmp_path, repo_template) -> dict:
    return build_workspace(tmp_path, repo_template)
