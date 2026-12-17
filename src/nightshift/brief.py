"""The one screen to read with the first coffee: MORNING_BRIEF.md.

Rebuilt from `runs/*/trace.json` after every run, approval, rejection and report. It answers three
questions in the order a lead developer asks them at 09:00:

1. What is waiting for my decision right now?
2. What did Nightshift decide not to do, and why?
3. Which files did it leave for me (spec drafts, applied specs, board cards, PR drafts)?
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import Settings
from .models import now_iso

STATUS_LABELS = {
    "executed": "실행 완료",
    "awaiting_approval": "승인 대기",
    "rejected": "거절",
    "silent": "침묵",
    "held": "보류",
    "escalated": "에스컬레이션",
    "failed": "실패",
}

STATUS_ORDER = ["executed", "awaiting_approval", "rejected", "silent", "held", "escalated", "failed"]

ARTIFACT_LABELS = [
    ("spec_draft", "스펙 초안"),
    ("applied_spec", "반영된 스펙"),
    ("kanban_card", "보드 카드"),
    ("pr_body", "PR 본문"),
    ("pr_draft", "PR 초안"),
    ("question", "질문 파일"),
]


def _cell(value: Any, limit: int = 90) -> str:
    text = str(value or "").replace("\n", " ").replace("|", "\\|").strip()
    if len(text) > limit:
        text = text[:limit] + "…"
    return text or "-"


def load_run_entries(settings: Settings) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for path in sorted(settings.runs_dir.glob("*/trace.json")):
        trace = json.loads(path.read_text(encoding="utf-8"))
        record = trace.get("record", {})
        event = trace.get("event", {})
        entries.append({"record": record, "event": event, "trace_path": str(path)})
    return entries


def _reason_for(record: dict[str, Any]) -> str:
    summary = (record.get("outcome_summary") or "").strip()
    comment = ((record.get("approval") or {}).get("comment") or "").strip()
    if record.get("status") == "rejected" and comment:
        return f"{summary} (거절 사유: {comment})" if summary else f"승인 거절: {comment}"
    if summary:
        return summary
    return str((record.get("triage") or {}).get("reason", ""))


def _verification_text(record: dict[str, Any]) -> str:
    items = record.get("verification") or []
    if not items:
        return "-"
    last = items[-1]
    return f"{last.get('verdict', '')} {last.get('score', '')}".strip()


def render_morning_brief(settings: Settings, entries: list[dict[str, Any]]) -> str:
    counts: dict[str, int] = {}
    for entry in entries:
        status = entry["record"].get("status", "")
        counts[status] = counts.get(status, 0) + 1
    total = len(entries)
    breakdown = " · ".join(
        f"{STATUS_LABELS.get(status, status)} {counts[status]}"
        for status in STATUS_ORDER
        if counts.get(status)
    )

    lines: list[str] = []
    lines.append("# 아침 요약 — Nightshift")
    lines.append("")
    lines.append(f"- 생성: {now_iso()}")
    lines.append(f"- 대상 저장소: `{settings.repo_path}`")
    lines.append(f"- 프로필: `{settings.profile_path.name}` · 모델: `{settings.model}`")
    lines.append(f"- 처리: **{total}건**" + (f" ({breakdown})" if breakdown else ""))
    lines.append("")

    pending = [entry for entry in entries if entry["record"].get("status") == "awaiting_approval"]
    lines.append(f"## 지금 결정할 것 — 승인 대기 {len(pending)}건")
    lines.append("")
    if pending:
        lines.append("| 이벤트 | 요청 | 검증 | 승인할 도구 | 스펙 초안 | 실행 |")
        lines.append("|---|---|---|---|---|---|")
        for entry in pending:
            record = entry["record"]
            event = entry["event"]
            actions = ", ".join(
                action.get("name", "") for action in (record.get("approval") or {}).get("actions", [])
            )
            spec = (record.get("artifacts") or {}).get("spec_draft", "-")
            lines.append(
                f"| `{record.get('event_id')}` | {_cell(event.get('request'), 70)} | "
                f"{_verification_text(record)} | {_cell(actions, 80)} | `{spec}` | "
                f"`{record.get('run_id')}` |"
            )
        lines.append("")
        lines.append("승인이나 거절은 다른 프로세스에서 실행해도 됩니다. 체크포인트로 이어집니다.")
        lines.append("")
        lines.append("```bash")
        lines.append('python -m nightshift.cli approve <이벤트 id> --comment "사유"')
        lines.append('python -m nightshift.cli reject <이벤트 id> --comment "사유"')
        lines.append("```")
    else:
        lines.append("승인 대기 중인 실행이 없습니다.")
    lines.append("")

    quiet = [
        entry
        for entry in entries
        if entry["record"].get("status") in {"silent", "held", "escalated", "rejected", "failed"}
    ]
    lines.append(f"## 침묵·보류 사유 ({len(quiet)}건)")
    lines.append("")
    if quiet:
        lines.append("| 이벤트 | 결과 | 게이트 | 사유 | 되돌린 질문 |")
        lines.append("|---|---|---|---|---|")
        for entry in quiet:
            record = entry["record"]
            triage = record.get("triage") or {}
            gate = f"{triage.get('action', '')} / {triage.get('code', '')}".strip(" /")
            lines.append(
                f"| `{record.get('event_id')}` | {STATUS_LABELS.get(record.get('status'), record.get('status'))} | "
                f"`{_cell(gate, 40)}` | {_cell(_reason_for(record), 110)} | {_cell(record.get('question'), 80)} |"
            )
    else:
        lines.append("침묵·보류로 끝난 실행이 없습니다.")
    lines.append("")

    lines.append("## 생성된 파일")
    lines.append("")
    known_keys = {key for key, _ in ARTIFACT_LABELS}
    file_blocks: list[str] = []
    for entry in entries:
        record = entry["record"]
        artifacts = record.get("artifacts") or {}
        rows: list[tuple[str, str]] = [
            (label, artifacts[key]) for key, label in ARTIFACT_LABELS if artifacts.get(key)
        ]
        for key, value in artifacts.items():
            if key in known_keys or not value:
                continue
            rows.append(("첨부" if key.startswith("attachment:") else key, value))
        if not rows:
            continue
        file_blocks.append(
            f"- `{record.get('event_id')}` ({STATUS_LABELS.get(record.get('status'), record.get('status'))})"
        )
        for label, value in rows:
            file_blocks.append(f"  - {label}: `{value}`")
    if file_blocks:
        lines.extend(file_blocks)
    else:
        lines.append("생성된 파일이 없습니다.")
    lines.append("")

    lines.append("## 전체 실행")
    lines.append("")
    if entries:
        lines.append("| 이벤트 | 실행 | 결과 | 게이트 | 검증 | 승인 | 반영 | 요약 |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for entry in entries:
            record = entry["record"]
            triage = record.get("triage") or {}
            approval = record.get("approval") or {}
            decision = approval.get("decision") or ("대기" if approval.get("required") else "-")
            gate = f"{triage.get('action', '')} / {triage.get('code', '')}".strip(" / ")
            lines.append(
                f"| `{record.get('event_id')}` | `{record.get('run_id')}` | "
                f"**{STATUS_LABELS.get(record.get('status'), record.get('status'))}** | "
                f"{_cell(gate, 40)} | "
                f"{_verification_text(record)} | {decision} | {len(record.get('effects') or [])} | "
                f"{_cell(record.get('outcome_summary'), 70)} |"
            )
    else:
        lines.append("실행 기록이 없습니다.")
    lines.append("")
    lines.append("이 파일은 실행·승인·거절이 끝날 때마다 `runs/*/trace.json` 에서 다시 만듭니다. `nightshift brief` 로 직접 만들 수도 있습니다.")
    lines.append("")
    return "\n".join(lines)


def write_morning_brief(settings: Settings) -> Path:
    out = settings.project_root / "MORNING_BRIEF.md"
    entries = load_run_entries(settings)
    out.write_text(render_morning_brief(settings, entries), encoding="utf-8")
    return out
