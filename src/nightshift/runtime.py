"""Per-run state: what this run may touch, what it has already done, and the trace it leaves."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import Settings
from .models import Effect, Event, RunRecord, TimelineStep, TriageResult, VerificationRecord, now_iso
from .state import Ledger
from .trace import write_trace


@dataclass
class RunRuntime:
    settings: Settings
    event: Event
    triage: TriageResult
    record: RunRecord
    ledger: Ledger
    run_dir: Path
    staging_dir: Path
    profile: dict[str, Any] = field(default_factory=dict)
    scan: dict[str, Any] | None = None
    verification: list[VerificationRecord] = field(default_factory=list)
    effects: list[Effect] = field(default_factory=list)
    plan: dict[str, Any] = field(default_factory=dict)
    applied_specs: list[str] = field(default_factory=list)
    outcome: str = ""
    verify_attempts: int = 0
    findings: list[str] = field(default_factory=list)
    message_count: int = 0

    # -- timeline ---------------------------------------------------------------
    def log(self, kind: str, summary: str, *, tool: str = "", detail: dict[str, Any] | None = None) -> None:
        step = TimelineStep(
            n=len(self.record.timeline) + 1,
            at=now_iso(),
            kind=kind,
            summary=summary,
            tool=tool,
            detail=detail or {},
        )
        self.record.timeline.append(step)

    # -- persistence ------------------------------------------------------------
    def sync(self) -> None:
        self.record.updated_at = now_iso()
        self.record.verification = list(self.verification)
        rank = {"apply_spec": 0, "publish_card": 1, "prepare_pull_request": 2}
        self.record.effects = sorted(self.effects, key=lambda item: (rank.get(item.kind, 9), item.target))
        self.save()

    def save(self) -> None:
        self.run_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "record": self.record.to_dict(),
            "event": self.event.to_dict(),
            "plan": self.plan,
            "staging_dir": str(self.staging_dir),
            "settings": self.settings.describe(),
            "message_count": self.message_count,
            "profile": self.profile,
        }
        (self.run_dir / "run.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def write_trace(self) -> Path:
        trace = {
            "schema": "nightshift.trace/1",
            "generated_at": now_iso(),
            "record": self.record.to_dict(),
            "event": self.event.to_dict(),
            "settings": self.settings.describe(),
            "plan": self.plan,
            "verify_attempts": self.verify_attempts,
            "findings": self.findings,
        }
        return write_trace(self.run_dir, trace, self.record, self.event.to_dict())

    def artifact(self, name: str, path: Path | str) -> None:
        target = Path(path)
        try:
            target = target.resolve().relative_to(self.settings.project_root)
            self.record.artifacts[name] = str(target)
        except (ValueError, OSError):
            self.record.artifacts[name] = str(path)


def load_runtime(settings: Settings, run_dir: Path) -> RunRuntime:
    """Rebuild the run from disk so an approval can arrive in a later process."""
    data = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    record = RunRecord.from_dict(data["record"])
    event = Event.from_dict(data["event"])
    runtime = RunRuntime(
        settings=settings,
        event=event,
        triage=record.triage,
        record=record,
        ledger=Ledger(settings.ledger_path),
        run_dir=run_dir,
        staging_dir=Path(data.get("staging_dir", run_dir / "staging")),
        profile=data.get("profile") or {},
        plan=data.get("plan", {}) or {},
        verification=list(record.verification),
        effects=list(record.effects),
        message_count=int(data.get("message_count", 0)),
        verify_attempts=len(record.verification),
    )
    runtime.findings = [
        failure for item in record.verification if item.verdict != "PASS" for failure in item.failures
    ]
    return runtime
