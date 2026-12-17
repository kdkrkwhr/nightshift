"""Aggregate every run into a table a judge (or the owner) can read in ten seconds."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .brief import write_morning_brief
from .config import Settings

STATUS_ORDER = ["executed", "awaiting_approval", "rejected", "silent", "held", "escalated", "failed"]


def collect_runs(settings: Settings) -> list[dict[str, Any]]:
    runs: list[dict[str, Any]] = []
    for path in sorted(settings.runs_dir.glob("*/trace.json")):
        trace = json.loads(path.read_text(encoding="utf-8"))
        record = trace.get("record", {})
        runs.append(
            {
                "run_id": record.get("run_id"),
                "event_id": record.get("event_id"),
                "status": record.get("status"),
                "triage": f"{record.get('triage', {}).get('action')} / {record.get('triage', {}).get('code')}",
                "verification": (
                    f"{record['verification'][-1]['verdict']} {record['verification'][-1]['score']}"
                    if record.get("verification")
                    else "—"
                ),
                "approval": record.get("approval", {}).get("decision") or "—",
                "effects": len(record.get("effects", [])),
                "summary": (record.get("outcome_summary") or "").strip(),
                "trace": str(path.relative_to(settings.project_root)),
            }
        )
    return runs


def render_table(runs: list[dict[str, Any]]) -> str:
    if not runs:
        return "실행 기록이 없습니다. `nightshift run --all` 로 먼저 실행하세요."
    header = "| 이벤트 | 실행 | 결과 | 게이트 | 검증 | 승인 | 반영 | 요약 |"
    lines = [header, "|---|---|---|---|---|---|---|---|"]
    for run in runs:
        summary = run["summary"].replace("|", "\\|")
        if len(summary) > 90:
            summary = summary[:90] + "…"
        lines.append(
            f"| {run['event_id']} | {run['run_id']} | **{run['status']}** | {run['triage']} | "
            f"{run['verification']} | {run['approval']} | {run['effects']} | {summary} |"
        )
    return "\n".join(lines)


def write_report(settings: Settings) -> Path:
    runs = collect_runs(settings)
    counts: dict[str, int] = {}
    for run in runs:
        counts[run["status"]] = counts.get(run["status"], 0) + 1

    lines = [
        "# 실행 기록 모음 (자동 생성)",
        "",
        f"- 총 실행: **{len(runs)}건**",
        "- 상태 분포: " + ", ".join(f"{key} {value}" for key, value in sorted(counts.items())),
        "- 각 실행의 상세 trace 는 `runs/<run_id>/trace.md` 와 `trace.json` 에 있습니다.",
        "- 이 파일은 `nightshift report` 가 `runs/*/trace.json` 에서 다시 만듭니다.",
        "",
        render_table(runs),
        "",
    ]
    out = settings.project_root / "docs" / "TRACES.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    (settings.runs_dir / "index.json").write_text(
        json.dumps(runs, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_morning_brief(settings)
    return out
