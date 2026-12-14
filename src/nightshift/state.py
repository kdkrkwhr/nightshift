"""Cross-run memory: which fingerprints were handled, and how far each repository has been read."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import now_iso


class Ledger:
    """A small JSON ledger. It answers one question: have we already dealt with this?"""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.data: dict[str, Any] = {"fingerprints": {}, "heads": {}, "runs": []}
        if self.path.exists():
            self.data.update(json.loads(self.path.read_text(encoding="utf-8")))

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
        )

    # fingerprints -----------------------------------------------------------------
    def lookup(self, fingerprint: str) -> dict[str, Any] | None:
        return self.data["fingerprints"].get(fingerprint)

    def remember(self, fingerprint: str, *, run_id: str, event_id: str, status: str) -> None:
        self.data["fingerprints"][fingerprint] = {
            "run_id": run_id,
            "event_id": event_id,
            "status": status,
            "at": now_iso(),
        }
        self.save()

    # repository heads -------------------------------------------------------------
    def head(self, repo: str) -> str | None:
        return self.data["heads"].get(repo)

    def set_head(self, repo: str, sha: str) -> None:
        self.data["heads"][repo] = sha
        self.save()

    def add_run(self, entry: dict[str, Any]) -> None:
        runs = [run for run in self.data["runs"] if run.get("run_id") != entry.get("run_id")]
        runs.append(entry)
        self.data["runs"] = runs
        self.save()

    def recent_runs(self, limit: int = 5) -> list[dict[str, Any]]:
        return list(reversed(self.data["runs"]))[:limit]

    # learned rejections (personal history) --------------------------------------------
    def learn_rejection(self, intent_key: str, *, reason: str, run_id: str, event_id: str) -> None:
        if not intent_key:
            return
        self.data.setdefault("learned_rejections", {})[intent_key] = {
            "reason": reason,
            "run_id": run_id,
            "event_id": event_id,
            "at": now_iso(),
        }
        self.save()

    def learned_rejection(self, intent_key: str) -> dict[str, Any] | None:
        if not intent_key:
            return None
        return (self.data.get("learned_rejections") or {}).get(intent_key)
