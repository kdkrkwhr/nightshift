"""Detailed, judge-readable execution records: one JSON trace and one Markdown trace per run."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import RunRecord

MAX_FIELD = 2600


def _clip(value: Any, limit: int = MAX_FIELD) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + f"… (+{len(text) - limit} chars)"


def render_markdown(trace: dict[str, Any], record: RunRecord, event: dict[str, Any]) -> str:
    triage = record.triage
    approval = record.to_dict()["approval"]

    lines: list[str] = []
    counter = {"n": 0}

    def section(title: str) -> None:
        counter["n"] += 1
        lines.append(f"## {counter['n']}. {title}")
        lines.append("")

    lines.append(f"# 실행 기록 — {record.run_id}")
    lines.append("")
    lines.append("| 항목 | 값 |")
    lines.append("|---|---|")
    lines.append(f"| 이벤트 | `{event['id']}` ({event['type']}) |")
    lines.append(f"| 요청 | {_clip(event.get('request', ''), 220)} |")
    lines.append(f"| 결과 | **{record.status}** |")
    lines.append(f"| 판단 | {triage.action} / {triage.code} |")
    lines.append(f"| 모델 | {record.model_mode} |")
    lines.append(f"| 시작 | {record.started_at} |")
    lines.append(f"| 갱신 | {record.updated_at} |")
    lines.append("")

    section("무개입 게이트 (triage)")
    lines.append(f"- 판단: **{triage.action}** (`{triage.code}`)")
    if triage.targeted:
        lines.append(f"- 대상: 나에게 걸린 이벤트 (`{triage.targeted}`)")
    lines.append(f"- 근거: {triage.reason}")
    if triage.evidence:
        lines.append("- 저장소 증거: " + ", ".join(item.cite() for item in triage.evidence))
    lines.append(f"- 위험도: {triage.risk}")
    lines.append("")

    section("실행 타임라인")
    lines.append("| # | 시각 | 종류 | 내용 |")
    lines.append("|---|---|---|---|")
    for step in record.timeline:
        summary = step.summary.replace("\n", " ").replace("|", "\\|")
        lines.append(f"| {step.n} | {step.at} | {step.kind} | {_clip(summary, 240)} |")
    lines.append("")

    if record.verification:
        section("검증 루프 (specforge)")
        lines.append("| 시도 | 판정 | 점수 | 스펙 | 실패 항목 |")
        lines.append("|---|---|---|---|---|")
        for item in record.verification:
            failures = "<br>".join(f.replace("|", "\\|") for f in item.failures[:6]) or "—"
            lines.append(f"| {item.attempt} | {item.verdict} | {item.score} | `{item.spec_path}` | {failures} |")
        lines.append("")

    if approval["required"]:
        section("사람 승인 (Human-in-the-loop)")
        lines.append("| 요청 도구 | 인자 요약 |")
        lines.append("|---|---|")
        for action in approval["actions"]:
            args = action.get("args", {})
            lines.append(f"| `{action.get('name')}` | {_clip(args, 200)} |")
        lines.append("")
        lines.append(
            f"- 결정: **{approval['decision'] or '대기 중'}**"
            + (f" / {approval['decided_by']}" if approval["decided_by"] else "")
            + (f" / {approval['decided_at']}" if approval["decided_at"] else "")
        )
        if approval["comment"]:
            lines.append(f"- 사유: {approval['comment']}")
        lines.append("")

    if record.effects:
        section("외부 반영 결과")
        lines.append("| 종류 | 대상 | 상세 | 변경 전 sha256 | 변경 후 sha256 |")
        lines.append("|---|---|---|---|---|")
        for effect in record.effects:
            lines.append(
                f"| {effect.kind} | `{effect.target}` | {_clip(effect.detail, 120)} | "
                f"{(effect.sha256_before or '—')[:12]} | {(effect.sha256_after or '—')[:12]} |"
            )
        lines.append("")

    if record.artifacts:
        section("산출물")
        for name, path in record.artifacts.items():
            lines.append(f"- {name}: `{path}`")
        lines.append("")

    section("결론")
    lines.append(record.outcome_summary or "—")
    if record.question:
        lines.append("")
        lines.append(f"**되돌린 질문:** {record.question}")
    if record.next_action:
        lines.append("")
        lines.append(f"**다음 행동:** {record.next_action}")
    lines.append("")
    return "\n".join(lines)


def write_trace(run_dir: Path, trace: dict[str, Any], record: RunRecord, event: dict[str, Any]) -> Path:
    run_dir.mkdir(parents=True, exist_ok=True)
    json_path = run_dir / "trace.json"
    json_path.write_text(json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8")
    (run_dir / "trace.md").write_text(render_markdown(trace, record, event), encoding="utf-8")
    return json_path
