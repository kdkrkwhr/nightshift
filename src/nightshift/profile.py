"""The user this agent works for.

Three things are personal and they change behavior measurably:

1. **선호 (preferences)** — 조용한 시간, 검증 엄격도, 스펙 상세도, 카드가 들어갈 레인과 담당자.
2. **이력 (history)** — 사용자가 거절한 유형은 같은 이유가 바뀌기 전까지 다시 준비하지 않는다.
3. **목표 (goals)** — 스펙 첫머리에 "이 작업이 어떤 목표에 정렬되는지"를 적는다.

`data/profile/default.json` 이 김동기 님의 기본값이고, `compact.json` 은 "짧게, 인박스로,
경고는 통과" 를 선호하는 같은 사용자의 다른 설정이다. 같은 이벤트라도 결과가 달라진다.
"""

from __future__ import annotations

import json
from datetime import datetime, time
from pathlib import Path
from typing import Any

DEFAULT_PROFILE: dict[str, Any] = {
    "user": {"name": "사용자", "handle": "", "role": ""},
    "goals": [],
    "preferences": {
        "quiet_hours": None,
        "verify_mode": "strict",
        "spec_detail": "standard",
        "default_lane": "planned",
        "assignee": "coding-agent",
        "ask_before_assuming": True,
    },
    "history": {"rejected_intents_days": 30},
}


def _merge(base: dict, override: dict) -> dict:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


def load_profile(path: Path | str | None) -> dict[str, Any]:
    if path is None:
        return json.loads(json.dumps(DEFAULT_PROFILE))
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"프로필 파일이 없습니다: {target}")
    return _merge(DEFAULT_PROFILE, json.loads(target.read_text(encoding="utf-8")))


def pref(profile: dict[str, Any], key: str, default: Any = None) -> Any:
    return (profile.get("preferences") or {}).get(key, default)


def handle_key(value: Any) -> str:
    """비교용 핸들 표기: `@KimDongGi ` → `kimdonggi`."""
    return str(value or "").strip().lstrip("@").strip().lower()


def my_handle(profile: dict[str, Any]) -> str:
    """내 핸들(비교용). 비어 있으면 본인 타겟팅 필터를 켜지 않는다."""
    return handle_key((profile.get("user") or {}).get("handle", ""))


def _parse_clock(value: str) -> time:
    hour, minute = value.split(":")
    return time(int(hour), int(minute))


def in_quiet_hours(profile: dict[str, Any], received_at: str) -> tuple[bool, str]:
    """Is this moment inside the user's quiet window? Returns (yes, human-readable window)."""
    window = pref(profile, "quiet_hours")
    if not window or len(window) != 2:
        return False, ""
    try:
        moment = datetime.fromisoformat(received_at).time()
    except (TypeError, ValueError):
        return False, ""
    start, end = _parse_clock(window[0]), _parse_clock(window[1])
    label = f"{window[0]}–{window[1]}"
    if start <= end:
        return start <= moment < end, label
    return moment >= start or moment < end, label


def goal_line(profile: dict[str, Any], intent_key: str) -> str:
    """One line connecting the task to something the user said they care about."""
    goals = profile.get("goals") or []
    if not goals:
        return ""
    keyword_map = {
        "partial_refund": "제품 요구를 스펙으로 바꿔 개발 병목을 줄인다",
        "response_schema": "공개 API 호환성을 지킨다",
        "transfer_cancel": "이미 있는 기능을 다시 만들지 않는다",
        "ledger_export": "운영 리포트 요구를 스펙으로 정리한다",
    }
    hint = keyword_map.get(intent_key)
    for goal in goals:
        if hint and any(word in goal for word in hint.split()):
            return f"{goal} — 이 작업은 그 목표에 직접 기여합니다."
    return f"{goals[0]} — 이 작업이 그 목표와 맞는지 먼저 확인합니다."
