"""The gate in front of the LLM.

Four questions, answered with repository evidence, before any model turn is spent:

0. Is this event mine at all? (`silence` — `assignee == me` or an `@me` mention; no model call)
1. Have we already handled this work? (`silence` — no model call, no output)
2. Does the repository already contain the capability being asked for? (`silence`)
3. Is the request specific enough to act on? (`hold` — the agent asks one question)

Everything else goes to the deep agent (`act`). This is the "무개입" branch of the demo: the
cheapest correct action for an event that needs nothing is to do nothing, loudly recorded.
The first question is the persona: only work that is assigned to me or that mentions me by
handle reaches a model at all. Work assigned to someone else is not mine to start.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .evidence import find_definition, matches_any
from .models import TERMINAL_STATUSES, Event, Evidence, TriageResult, normalize
from .profile import handle_key, in_quiet_hours, my_handle
from .state import Ledger

ASSIGNEE_KEYS = ("assignee", "assignees")
MENTION_KEYS = ("mentions", "mention")
NAME_KEYS = ("login", "handle", "username", "name", "id")


def load_intents(path: Path | str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def match_intent(request: str, intents: dict) -> tuple[str, list[str], str]:
    text = normalize(request)
    best = ("", [], "")
    for intent in intents.get("intents", []):
        for phrase in intent.get("phrases", []):
            if normalize(phrase) in text:
                # Longest phrase wins, so "부분 환불" beats a bare "환불".
                if len(phrase) > len(best[2]):
                    best = (intent["key"], list(intent.get("symbols", [])), phrase)
    return best


def probe_capability(repo: Path, symbols: list[str]) -> list[Evidence]:
    found: list[Evidence] = []
    for symbol in symbols:
        hit = find_definition(repo, symbol)
        if hit is not None:
            found.append(hit)
    return found


def _names(value: Any) -> list[str]:
    """핸들 목록을 문자열·객체·중첩 리스트 어느 형태로 줘도 평평하게 만든다."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [value[key] for key in NAME_KEYS if isinstance(value.get(key), str)]
    if isinstance(value, (list, tuple, set)):
        return [name for item in value for name in _names(item)]
    return []


def targeting(event: Event, handle: str) -> str:
    """이 이벤트가 내게 걸린 것인지: `assignee` | `mention` | 빈 문자열(아님).

    `payload.assignees`/`assignee` 에 내 핸들이 있으면 `assignee == me`, 요청 본문이나
    `payload.mentions` 에 `@내핸들` 이 있으면 `@mention` 으로 본다. 핸들 비교는 `@` 와
    대소문자를 무시하지만(@KimDongGi == kimdonggi), `@kdkrkwhr2` 같은 다른 핸들은
    멘션으로 치지 않는다.
    """
    if not handle:
        return ""
    for key in ASSIGNEE_KEYS:
        if handle in {handle_key(name) for name in _names(event.payload.get(key))}:
            return "assignee"
    for key in MENTION_KEYS:
        if handle in {handle_key(name) for name in _names(event.payload.get(key))}:
            return "mention"
    if re.search(rf"@{re.escape(handle)}(?![A-Za-z0-9_-])", event.request or "", re.IGNORECASE):
        return "mention"
    return ""


def _within_window(stamp: str, days: int) -> bool:
    if days <= 0:
        return True
    try:
        when = datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return True
    now = datetime.now(when.tzinfo or timezone.utc)
    return (now - when).total_seconds() <= days * 86_400


def triage(
    event: Event,
    repo: Path,
    ledger: Ledger,
    intents: dict,
    profile: dict | None = None,
) -> TriageResult:
    """본인 타겟팅을 먼저 보고, 통과한 이벤트만 아래 판단으로 넘긴다."""
    handle = my_handle(profile or {})
    targeted = targeting(event, handle)
    if handle and not targeted:
        return TriageResult(
            action="silence",
            code="not_targeted_to_me",
            reason=(
                f"내 핸들(@{handle})에게 할당되지도, 멘션되지도 않은 이벤트입니다. "
                "다른 사람에게 걸린 작업은 모델을 부르지 않고 넘깁니다."
            ),
        )
    result = _decide(event, repo, ledger, intents, profile)
    result.targeted = targeted
    return result


def _decide(
    event: Event,
    repo: Path,
    ledger: Ledger,
    intents: dict,
    profile: dict | None = None,
) -> TriageResult:
    known = ledger.lookup(event.fingerprint)
    if known and known.get("status") == "awaiting_approval":
        return TriageResult(
            action="silence",
            code="approval_pending",
            reason=(
                f"같은 작업이 이미 승인 대기 중입니다 (run {known['run_id']}). "
                "중복 실행을 만들지 않고 기존 승인 대기를 그대로 둡니다."
            ),
        )
    if known and known.get("status") in TERMINAL_STATUSES:
        return TriageResult(
            action="silence",
            code="duplicate_fingerprint",
            reason=(
                f"같은 작업 지문(fingerprint {event.fingerprint})이 이미 처리되었습니다 "
                f"(run {known['run_id']}, 결과 {known['status']})."
            ),
        )

    intent_key, symbols, phrase = match_intent(event.request, intents)
    protected_patterns = intents.get("protected_patterns", [])

    # 선호: 조용한 시간에는 일하지 않고 대기열로 넘긴다.
    quiet, window = in_quiet_hours(profile or {}, event.received_at)
    if quiet and event.type != "repo_change":
        return TriageResult(
            action="hold",
            code="quiet_hours",
            reason=(
                f"도착 시각이 사용자의 조용한 시간({window}) 안입니다. 알림을 만들지 않고 "
                "다음 근무 시간 대기열로 넘깁니다."
            ),
            intent_key=intent_key,
            symbols=symbols,
            matched_phrase=phrase,
        )

    changed = [str(item) for item in event.payload.get("files_changed", [])]
    protected_hits = [hit for hit in (matches_any(path, protected_patterns) for path in changed) if hit]
    risk = "high" if protected_hits else "low"

    if event.type == "repo_change":
        head = str(event.payload.get("head", ""))
        if head and ledger.head(event.repo) == head:
            return TriageResult(
                action="silence",
                code="no_new_commit",
                reason=f"이 저장소의 마지막으로 처리한 커밋({head[:7]})과 같아 새 작업이 없습니다.",
                risk=risk,
            )
        return TriageResult(
            action="act",
            code="protected_files_in_change" if protected_hits else "repository_change",
            reason=(
                f"새 커밋 {head[:7]}이 올라왔고 보호 파일이 포함되어 위험도 high로 분류했습니다: "
                f"{', '.join(protected_hits)}"
                if protected_hits
                else f"새 커밋 {head[:7]}이 올라와 후속 작업을 준비합니다."
            ),
            intent_key=intent_key,
            symbols=symbols,
            risk=risk,
            matched_phrase=phrase,
        )

    if intent_key and symbols:
        capability = probe_capability(repo, symbols)
        if capability:
            cites = ", ".join(item.cite() for item in capability)
            return TriageResult(
                action="silence",
                code="capability_already_present",
                reason=(
                    f"요청한 기능({'/'.join(symbols)})이 이미 저장소에 구현되어 있습니다: {cites}. "
                    "새 작업을 만들지 않고 기존 구현 위치만 답합니다."
                ),
                intent_key=intent_key,
                symbols=symbols,
                evidence=capability,
                risk=risk,
                matched_phrase=phrase,
            )

        # 이력: 사용자가 거절한 유형은 같은 이유가 바뀌기 전까지 다시 준비하지 않는다.
        learned = ledger.learned_rejection(intent_key)
        days = int((profile or {}).get("history", {}).get("rejected_intents_days", 0))
        if learned and _within_window(learned.get("at", ""), days):
            return TriageResult(
                action="hold",
                code="previously_rejected",
                reason=(
                    f"'{phrase}' 유형은 사용자가 {learned['at'][:10]} 에 거절한 기록이 있습니다 "
                    f"(run {learned['run_id']}): \"{learned['reason']}\". 같은 이유가 바뀌었다는 근거가 없어 "
                    "새 스펙을 만들지 않고 확인을 요청합니다."
                ),
                intent_key=intent_key,
                symbols=symbols,
                risk=risk,
                matched_phrase=phrase,
            )

    if not intent_key:
        return TriageResult(
            action="hold",
            code="underspecified_request",
            reason=(
                "요청에서 바꿀 대상(모듈·기능)이나 완료 조건을 특정할 수 없습니다. "
                "추측으로 스펙을 만들지 않고 한 가지 질문으로 되돌립니다."
            ),
            risk=risk,
        )

    return TriageResult(
        action="act",
        code="actionable_request",
        reason=f"'{phrase}' 요청이 구체적이고 저장소에 아직 없어 스펙 작성으로 넘깁니다.",
        intent_key=intent_key,
        symbols=symbols,
        risk=risk,
        matched_phrase=phrase,
    )
