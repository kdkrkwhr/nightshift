"""Render a SpecForge-shaped task spec from the plan the agent produced.

The agent decides *what* to specify; this renderer guarantees the *shape* the verifier
expects (sections, guardrails copied from the scan, runnable commands, checkable done
criteria) and keeps the document deterministic so two runs on the same evidence produce
the same file hash.
"""

from __future__ import annotations

import re
from typing import Any

from ..profile import goal_line

REQUIRED_PLAN_KEYS = (
    "title",
    "objective",
    "in_scope",
    "out_of_scope",
    "evidence",
    "assumptions",
    "target_files",
    "steps",
    "done_criteria",
)


class PlanError(ValueError):
    pass


def validate_plan(plan: dict[str, Any]) -> None:
    missing = [key for key in REQUIRED_PLAN_KEYS if not plan.get(key)]
    if missing:
        raise PlanError(f"스펙 계획에 빠진 항목: {', '.join(missing)}")
    if len(plan["done_criteria"]) < 2:
        raise PlanError("완료 기준은 최소 2개가 필요합니다.")
    if len(plan["assumptions"]) < 1:
        raise PlanError("가정은 최소 1개를 명시해야 합니다.")
    for item in plan["target_files"]:
        if not item.get("path") or not item.get("action"):
            raise PlanError("target_files 항목에는 path 와 action 이 필요합니다.")


def _bullets(items: list[str], prefix: str = "- ") -> str:
    return "\n".join(f"{prefix}{item}" for item in items)


def _table(rows: list[list[str]], header: list[str]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def _path_cell(path: str, action: str) -> str:
    new = "CREATE [NEW]" in action or action.strip().upper().startswith("CREATE")
    token = f"`[NEW] {path}`" if new else f"`{path}`"
    return f"{token} | {action}"


def _verification_commands(plan: dict[str, Any], scan: dict[str, Any]) -> list[str]:
    commands: list[str] = []
    for command in plan.get("verification_commands", []) or []:
        if command and command not in commands:
            commands.append(command)
    for item in scan.get("verification", {}).get("commands", []):
        command = item.get("command", "").strip()
        if "unittest discover" in command and any("pytest" in existing for existing in commands):
            continue
        if "unittest discover" in command and any(
            "pytest" in entry.get("command", "") for entry in scan.get("verification", {}).get("commands", [])
        ):
            continue
        if command and command not in commands:
            commands.append(command)
    return commands


def _file_token(path: str, new_paths: frozenset[str] = frozenset()) -> str:
    """A step's file reference. New files carry [NEW]; lock files are marked read-only so a
    checker (and a human) never reads the step as an instruction to edit them by hand."""
    bare = path.replace("[NEW]", "").strip()
    token = f"[NEW] {bare}" if bare in new_paths else bare
    rendered = f"`{token}`"
    if bare.endswith(".lock"):
        rendered += " (읽기 전용, 도구로만 재생성)"
    return rendered


def render_spec(
    plan: dict[str, Any],
    scan: dict[str, Any],
    *,
    target_label: str,
    date: str,
    profile: dict[str, Any] | None = None,
) -> str:
    validate_plan(plan)
    compact = bool(((profile or {}).get("preferences") or {}).get("spec_detail") == "compact")
    goal = goal_line(profile or {}, plan.get("intent_key", ""))
    guardrails = list(scan.get("guardrails", {}).get("rules", []))
    for rule in plan.get("guardrails", []) or []:
        if rule not in guardrails:
            guardrails.append(rule)
    commands = _verification_commands(plan, scan)

    evidence_rows = [
        [f"E{index}", item["claim"], item.get("cite", ""), item.get("confidence", "high")]
        for index, item in enumerate(plan["evidence"], start=1)
    ]
    assumption_rows = [
        [item.get("id", f"A{index}"), item["text"], item.get("why", ""), item.get("falsify", "")]
        for index, item in enumerate((plan["assumptions"][:2] if compact else plan["assumptions"]), start=1)
    ]
    file_rows = [
        _path_cell(item["path"], item["action"]) + f" | {item.get('purpose', '')}"
        for item in plan["target_files"]
    ]

    steps: list[str] = []
    new_paths = frozenset(
        item["path"].replace("[NEW]", "").strip()
        for item in plan["target_files"]
        if "[NEW]" in item["path"] or "CREATE" in item["action"].upper()
    )
    for index, step in enumerate(plan["steps"], start=1):
        files = ", ".join(_file_token(path, new_paths) for path in step.get("files", [])) or "—"
        steps.append(
            "\n".join(
                [
                    f"### Step {index} — {step['title']}",
                    "",
                    f"- **Files:** {files}",
                    f"- **Change:** {step['change']}",
                    f"- **Why:** {step.get('why', '')}",
                    f"- **Verify:** {step.get('verify', '')}",
                ]
            )
        )

    revision = ""
    if plan.get("revision_of"):
        revision = f"\n> revision of: `{plan['revision_of']}` — 이전 스펙을 대체합니다."
    open_questions = [] if compact else (plan.get("open_questions") or [])
    questions_block = ""
    if open_questions:
        questions_block = "\n".join(
            f"- [ ] {item['text']} — 권고: {item.get('recommendation', '')}" for item in open_questions
        )
    else:
        questions_block = "없음 — 모든 불확실성은 가정 표에 반증 방법과 함께 적었다."
    questions_section = "" if compact else f"**Open questions**\n\n{questions_block}"

    command_block = "\n".join(commands)
    default_expected = [f"`{commands[0]}` 가 exit 0 으로 끝난다."] if commands else []
    expected = plan.get("expected_result") or default_expected
    non_goals = plan.get("non_goals") or plan["out_of_scope"]

    doc = f"""# {plan['title']}

> nightshift · specforge 검증 루프 · target: {target_label} · generated: {date}
>
> 이 문서는 저장소 원문과 specforge 스캔 결과에 근거합니다. 각 주장은 `path:line` 근거 또는
> 가정 항목 중 하나로만 표기합니다.{revision}

## 1. 목표 (Objective)

{plan['objective']}
{f'{chr(10)}{chr(10)}**정렬된 목표:** {goal}' if goal else ''}

요청 원문: "{plan.get('request', '')}" — 표에 적힌 파일 밖은 수정하지 않는다.

**Non-goals**

{_bullets(non_goals)}

## 2. 근거 (Evidence Ledger)

{_table(evidence_rows, ["#", "주장", "근거", "신뢰도"])}

## 3. 가정과 미확인 (Assumptions)

{_table(assumption_rows, ["ID", "가정", "안전한 이유", "반증 방법"])}

{questions_section}

## 4. 범위 (Scope)

### In scope

{_bullets(plan['in_scope'])}

### Out of scope

{_bullets(plan['out_of_scope'])}

## 5. 변경 대상 파일 (Target Files)

{_table(file_rows, ["파일", "동작", "목적"])}

표에 없는 파일은 수정 범위 밖입니다.

## 6. 구현 단계 (Implementation Steps)

{chr(10).join(steps)}

## 7. 가드레일 (Guardrails)

{_bullets(guardrails)}

## 8. 검증 (Verification)

### Commands

```bash
{command_block}
```

### Expected result

{_bullets(expected)}

## 9. 완료 기준 (Done Criteria)

{_bullets(plan['done_criteria'], prefix='- [ ] ')}

## 10. 롤백 (Rollback)

{plan.get('rollback', '적용 커밋을 revert 하고 대상 파일만 원래 내용으로 되돌린다. 데이터 마이그레이션은 없다.')}

## 11. 인계 메모 (Handoff Notes)

{_bullets(plan.get('handoff') or ([] if compact else ['표에 없는 파일은 건드리지 않는다.', '검증 명령은 저장소 루트에서 실행한다.']))}
"""
    return doc


def spec_slug(title: str) -> str:
    slug = re.sub(r"[^0-9A-Za-z가-힣]+", "-", title).strip("-").lower()
    return slug[:60] or "spec"
