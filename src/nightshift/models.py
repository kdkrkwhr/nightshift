"""Data carried through one event handling: the event, the triage verdict, the run record."""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

RunStatus = Literal[
    "awaiting_approval",
    "executed",
    "rejected",
    "silent",
    "held",
    "escalated",
    "failed",
]

TERMINAL_STATUSES: frozenset[str] = frozenset({"executed", "rejected", "silent", "held", "escalated"})


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


@dataclass
class Event:
    id: str
    type: str
    repo: str
    received_at: str
    request: str = ""
    actor: str = ""
    source: str = "simulation"
    payload: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Event":
        return cls(
            id=data["id"],
            type=data["type"],
            repo=data.get("repo", ""),
            received_at=data.get("received_at", now_iso()),
            request=data.get("request", ""),
            actor=data.get("actor", ""),
            source=data.get("source", "simulation"),
            payload=data.get("payload", {}) or {},
        )

    @property
    def issue_number(self) -> str:
        return str(self.payload.get("issue_number", ""))

    @property
    def fingerprint(self) -> str:
        """Stable identity of the *work*, not of the delivery.

        A webhook redelivery carries a new `id` but the same issue and wording, so it
        must map to the same fingerprint and be recognised as already handled.
        """
        basis = "|".join(
            [
                self.type.split("_")[0],
                self.repo,
                self.issue_number,
                normalize(self.request),
            ]
        )
        return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:16]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["fingerprint"] = self.fingerprint
        return data


@dataclass
class Evidence:
    path: str
    line: int
    text: str

    def cite(self) -> str:
        return f"`{self.path}:{self.line}`"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TriageResult:
    action: Literal["act", "silence", "hold"]
    code: str
    reason: str
    intent_key: str = ""
    symbols: list[str] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    risk: str = "low"
    matched_phrase: str = ""
    targeted: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["evidence"] = [item.to_dict() for item in self.evidence]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TriageResult":
        return cls(
            action=data["action"],
            code=data["code"],
            reason=data.get("reason", ""),
            intent_key=data.get("intent_key", ""),
            symbols=list(data.get("symbols", [])),
            evidence=[Evidence(**item) for item in data.get("evidence", [])],
            risk=data.get("risk", "low"),
            matched_phrase=data.get("matched_phrase", ""),
            targeted=data.get("targeted", ""),
        )


@dataclass
class VerificationRecord:
    attempt: int
    verdict: str
    score: int
    spec_path: str
    failures: list[str] = field(default_factory=list)
    summary: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Effect:
    kind: str
    target: str
    detail: str = ""
    sha256_before: str | None = None
    sha256_after: str | None = None
    dry_run: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TimelineStep:
    n: int
    at: str
    kind: str
    summary: str
    tool: str = ""
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RunRecord:
    run_id: str
    event_id: str
    status: RunStatus
    started_at: str
    updated_at: str
    thread_id: str
    model_mode: str
    triage: TriageResult
    outcome_summary: str = ""
    next_action: str = ""
    question: str = ""
    verification: list[VerificationRecord] = field(default_factory=list)
    approval_actions: list[dict[str, Any]] = field(default_factory=list)
    approval_decision: str = ""
    approval_comment: str = ""
    decided_by: str = ""
    decided_at: str = ""
    effects: list[Effect] = field(default_factory=list)
    artifacts: dict[str, str] = field(default_factory=dict)
    timeline: list[TimelineStep] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "event_id": self.event_id,
            "status": self.status,
            "started_at": self.started_at,
            "updated_at": self.updated_at,
            "thread_id": self.thread_id,
            "model_mode": self.model_mode,
            "triage": self.triage.to_dict(),
            "outcome_summary": self.outcome_summary,
            "next_action": self.next_action,
            "question": self.question,
            "verification": [item.to_dict() for item in self.verification],
            "approval": {
                "required": bool(self.approval_actions),
                "actions": self.approval_actions,
                "decision": self.approval_decision,
                "comment": self.approval_comment,
                "decided_by": self.decided_by,
                "decided_at": self.decided_at,
            },
            "effects": [item.to_dict() for item in self.effects],
            "artifacts": self.artifacts,
            "timeline": [step.to_dict() for step in self.timeline],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RunRecord":
        approval = data.get("approval", {})
        return cls(
            run_id=data["run_id"],
            event_id=data["event_id"],
            status=data["status"],
            started_at=data["started_at"],
            updated_at=data["updated_at"],
            thread_id=data["thread_id"],
            model_mode=data.get("model_mode", "scripted"),
            triage=TriageResult.from_dict(data["triage"]),
            outcome_summary=data.get("outcome_summary", ""),
            next_action=data.get("next_action", ""),
            question=data.get("question", ""),
            verification=[VerificationRecord(**item) for item in data.get("verification", [])],
            approval_actions=approval.get("actions", []),
            approval_decision=approval.get("decision", ""),
            approval_comment=approval.get("comment", ""),
            decided_by=approval.get("decided_by", ""),
            decided_at=approval.get("decided_at", ""),
            effects=[Effect(**item) for item in data.get("effects", [])],
            artifacts=data.get("artifacts", {}),
            timeline=[TimelineStep(**item) for item in data.get("timeline", [])],
        )
