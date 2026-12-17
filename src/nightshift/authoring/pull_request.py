"""The PR description that sits next to `outbox/pr-*.json`.

GitHub's pull request form takes a title and a body separately, and
`gh pr create --body-file outbox/pr-<run>.md` passes the file straight through as the body.
So this file holds only the description: what changed, which spec it came from, how the
verifier scored it, the steps the coding agent should follow, and a checklist to close.
Nothing here creates a branch or pushes.
"""

from __future__ import annotations

from typing import Any


def render_pr_body(
    *,
    title: str,
    summary: str,
    spec_path: str,
    files: list[str],
    verification: dict[str, Any] | None = None,
    risk: str = "",
    plan: dict[str, Any] | None = None,
    commands: list[str] | None = None,
    event_id: str = "",
    run_id: str = "",
    branch: str = "",
    base: str = "main",
) -> str:
    plan = plan or {}
    verification = verification or {}
    lines: list[str] = []

    lines.append("## 요약")
    lines.append("")
    lines.append(summary.strip() or plan.get("objective", "").strip() or "Nightshift 가 준비한 스펙 초안입니다.")
    lines.append("")

    if plan.get("objective"):
        lines.append("## 목표")
        lines.append("")
        lines.append(str(plan["objective"]).strip())
        lines.append("")

    lines.append("## 스펙")
    lines.append("")
    if spec_path:
        lines.append(f"- 스펙 파일: `{spec_path}`")
    if verification.get("verdict"):
        score = verification.get("score", 0)
        lines.append(f"- SpecForge 검증: **{verification['verdict']} {score}/100**")
    if risk:
        lines.append(f"- 위험도: {risk}")
    lines.append("")

    lines.append("## 바뀌는 파일")
    lines.append("")
    if files:
        for path in files:
            lines.append(f"- `{path}`")
    elif plan.get("target_files"):
        for item in plan["target_files"]:
            lines.append(f"- `{item['path']}` ({item.get('action', '')})")
    else:
        lines.append("- 스펙 파일만 추가됩니다.")
    lines.append("")

    steps = plan.get("steps") or []
    if steps:
        lines.append("## 구현 순서")
        lines.append("")
        for index, step in enumerate(steps, start=1):
            lines.append(f"{index}. **{step.get('title', '')}**")
            if step.get("change"):
                lines.append(f"   {step['change'].strip()}")
            if step.get("verify"):
                lines.append(f"   - 확인: {step['verify'].strip()}")
        lines.append("")

    command_list = [item for item in (commands or []) if item]
    if not command_list and plan.get("verification_commands"):
        command_list = [str(item) for item in plan["verification_commands"] if item]
    lines.append("## 검증")
    lines.append("")
    lines.append("```bash")
    lines.extend(command_list or ["python -m pytest -q"])
    lines.append("```")
    lines.append("")

    done = plan.get("done_criteria") or []
    if done:
        lines.append("## 완료 기준")
        lines.append("")
        for item in done:
            lines.append(f"- [ ] {item}")
        lines.append("")

    questions = plan.get("open_questions") or []
    if questions:
        lines.append("## 확인이 필요한 항목")
        lines.append("")
        for item in questions:
            text = item.get("text", "")
            recommendation = item.get("recommendation", "")
            lines.append(f"- {text}" + (f" (권고: {recommendation})" if recommendation else ""))
        lines.append("")

    lines.append("## 실행 정보")
    lines.append("")
    if title:
        lines.append(f"- 제목: {title}")
    if event_id:
        lines.append(f"- 이벤트: `{event_id}`")
    if run_id:
        lines.append(f"- 실행: `{run_id}`")
    if branch:
        lines.append(f"- 브랜치: `{branch}` (base `{base}`)")
    lines.append("- 이 설명은 Nightshift 가 만든 dry-run 초안입니다. 브랜치 생성과 push 는 하지 않았습니다.")
    lines.append("")
    return "\n".join(lines)
