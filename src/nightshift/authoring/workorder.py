"""The work order that goes onto the Agent Hub board next to the spec."""

from __future__ import annotations

from typing import Any


def render_workorder(
    *,
    plan: dict[str, Any],
    spec_path: str,
    verdict: str,
    score: int,
    risk: str,
    event_id: str,
    run_id: str,
    commands: list[str],
) -> str:
    files = "\n".join(
        f"- `{item['path']}` — {item['action']}: {item.get('purpose', '')}" for item in plan["target_files"]
    )
    steps = "\n".join(f"{index}. {step['title']} — {step['change']}" for index, step in enumerate(plan["steps"], start=1))
    command_block = "\n".join(commands) or "python -m pytest -q"
    done = "\n".join(f"- [ ] {item}" for item in plan["done_criteria"])
    questions = plan.get("open_questions") or []
    question_block = (
        "\n".join(f"- {item['text']} (권고: {item.get('recommendation', '')})" for item in questions)
        if questions
        else "- 없음"
    )

    return f"""# {plan['title']}

- 이벤트: `{event_id}`
- 실행(run): `{run_id}`
- 스펙: `{spec_path}`
- 검증: **{verdict} {score}/100** (specforge)
- 위험도: **{risk}**
- 담당: 다음 코딩 에이전트 (Claude Code / Codex / Cursor)

## 목표

{plan['objective']}

## 대상 파일

{files}

## 구현 순서

{steps}

## 검증

```bash
{command_block}
```

## 완료 기준

{done}

## 확인이 필요한 항목

{question_block}

## 롤백

{plan.get('rollback', '적용 커밋을 revert 하고 대상 파일만 되돌린다.')}
"""


def render_review_card(
    *,
    title: str,
    spec_path: str,
    verdict: str,
    score: int,
    risk: str,
    event_id: str,
    run_id: str,
    note: str,
    commands: list[str],
) -> str:
    """A card for a spec the agent only reviewed — someone else's draft, not its own plan."""
    command_block = "\n".join(commands) or "python -m pytest -q"
    return f"""# {title}

- 이벤트: `{event_id}`
- 실행(run): `{run_id}`
- 스펙: `{spec_path}`
- 검증: **{verdict} {score}/100** (specforge)
- 위험도: **{risk}**

## 검토 의견

{note or '형식 검증만 통과했습니다. 내용 검토는 사람이 합니다.'}

## 검증 명령

```bash
{command_block}
```

## 다음 단계

사람이 반영 여부를 결정한 뒤 코딩 에이전트에 넘깁니다.
"""
