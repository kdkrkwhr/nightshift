"""Paths, model choice and limits. Every value can be overridden by an environment variable."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    project_root: Path
    repo_path: Path
    runs_dir: Path
    state_dir: Path
    board_dir: Path
    outbox_dir: Path
    events_path: Path
    intents_path: Path
    profile_path: Path
    specforge_scripts: Path
    model: str
    max_verify_attempts: int = 3

    @property
    def staging_root(self) -> Path:
        return self.runs_dir

    @property
    def checkpoints_path(self) -> Path:
        return self.state_dir / "checkpoints.sqlite"

    @property
    def ledger_path(self) -> Path:
        return self.state_dir / "ledger.json"

    def ensure_dirs(self) -> None:
        for path in (self.runs_dir, self.state_dir, self.board_dir, self.outbox_dir):
            path.mkdir(parents=True, exist_ok=True)

    def describe(self) -> dict:
        return {
            "project_root": str(self.project_root),
            "repo_path": str(self.repo_path),
            "events": str(self.events_path),
            "profile": str(self.profile_path),
            "specforge_scripts": str(self.specforge_scripts),
            "model": self.model,
            "max_verify_attempts": self.max_verify_attempts,
        }


def load_settings(
    *,
    project_root: Path | str | None = None,
    repo_path: Path | str | None = None,
    events_path: Path | str | None = None,
    model: str | None = None,
    state_dir: Path | str | None = None,
    specforge_home: Path | str | None = None,
    profile_path: Path | str | None = None,
) -> Settings:
    root = Path(project_root or os.environ.get("NIGHTSHIFT_HOME", PROJECT_ROOT)).resolve()
    repo = Path(repo_path or os.environ.get("NIGHTSHIFT_REPO", root / "work" / "pulse-ledger")).resolve()
    events = Path(events_path or os.environ.get("NIGHTSHIFT_EVENTS", root / "data" / "events" / "demo.jsonl")).resolve()
    state = Path(state_dir or os.environ.get("NIGHTSHIFT_STATE", root / "state")).resolve()
    specforge_defaults = [
        root / "refs" / "specforge" / "skills" / "specforge" / "scripts",
        root.parent / "refs" / "specforge" / "skills" / "specforge" / "scripts",
    ]
    env_specforge = os.environ.get("SPECFORGE_HOME")
    if specforge_home:
        specforge = Path(specforge_home).resolve()
    elif env_specforge:
        specforge = Path(env_specforge).resolve()
    else:
        specforge = next(
            (candidate for candidate in specforge_defaults if (candidate / "scan_context.py").exists()),
            specforge_defaults[0],
        )
    chosen_model = model or os.environ.get("NIGHTSHIFT_MODEL", "scripted")
    attempts = int(os.environ.get("NIGHTSHIFT_MAX_VERIFY_ATTEMPTS", "3"))
    return Settings(
        project_root=root,
        repo_path=repo,
        runs_dir=root / "runs",
        state_dir=state,
        board_dir=root / "board",
        outbox_dir=root / "outbox",
        events_path=events,
        intents_path=root / "policies" / "intents.json",
        profile_path=Path(
            profile_path or os.environ.get("NIGHTSHIFT_PROFILE", root / "data" / "profile" / "default.json")
        ).resolve(),
        specforge_scripts=specforge,
        model=chosen_model,
        max_verify_attempts=attempts,
    )
