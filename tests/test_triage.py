"""The gate: silence, hold, act — decided from repository evidence, without a model call."""

from __future__ import annotations

from nightshift.models import Event, TriageResult
from nightshift.profile import load_profile, my_handle
from nightshift.state import Ledger
from nightshift.triage import load_intents, match_intent, targeting, triage


def _profile(handle: str = "@kdkrkwhr") -> dict:
    return {"user": {"name": "김동기", "handle": handle}}


def _event(**overrides) -> Event:
    base = {
        "id": "evt-test",
        "type": "issue_opened",
        "repo": "pulse-ledger",
        "received_at": "2026-12-14T09:00:00+09:00",
        "request": "부분 환불 기능이 필요합니다.",
        "payload": {"issue_number": 1},
    }
    base.update(overrides)
    return Event.from_dict(base)


def test_actionable_request_goes_to_the_agent(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    result = triage(_event(), workspace["repo"], ledger, load_intents(settings.intents_path))
    assert result.action == "act"
    assert result.code == "actionable_request"
    assert result.intent_key == "partial_refund"


# --------------------------------------------------------------- 본인 타겟팅 필터
def test_issue_assigned_to_me_passes(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    event = _event(payload={"issue_number": 1, "assignees": ["@kdkrkwhr"]})
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path), _profile())
    assert result.action == "act"
    assert result.code == "actionable_request"
    assert result.targeted == "assignee"


def test_assignee_object_and_handle_spelling_are_normalized(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    event = _event(payload={"issue_number": 1, "assignee": {"login": "KDKRKWHR"}})
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path), _profile())
    assert result.action == "act"
    assert result.targeted == "assignee"


def test_mention_in_request_passes(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    event = _event(request="@kdkrkwhr 부분 환불 기능이 필요합니다.")
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path), _profile())
    assert result.action == "act"
    assert result.targeted == "mention"


def test_mention_followed_by_korean_text_passes(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    event = _event(request="@kdkrkwhr님 부분 환불 기능이 필요합니다.")
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path), _profile())
    assert result.action == "act"
    assert result.targeted == "mention"


def test_mention_in_payload_passes(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    event = _event(payload={"issue_number": 1, "mentions": ["KimDongGi"]})
    profile = _profile("@kimdonggi")
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path), profile)
    assert result.action == "act"
    assert result.targeted == "mention"


def test_issue_assigned_to_someone_else_is_silent_without_a_model_call(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    event = _event(payload={"issue_number": 1, "assignees": ["jihye.park", "minsoo.kang"]})
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path), _profile())
    assert result.action == "silence"
    assert result.code == "not_targeted_to_me"
    assert "kdkrkwhr" in result.reason
    assert result.intent_key == ""


def test_unassigned_request_is_silent_even_when_actionable(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    result = triage(
        _event(), workspace["repo"], ledger, load_intents(settings.intents_path), _profile()
    )
    assert result.action == "silence"
    assert result.code == "not_targeted_to_me"


def test_a_longer_handle_is_not_my_mention(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    event = _event(request="@kdkrkwhr2 부분 환불 기능이 필요합니다.")
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path), _profile())
    assert result.action == "silence"
    assert result.code == "not_targeted_to_me"


def test_filter_stays_off_when_no_handle_is_configured(workspace):
    """핸들을 비우면 예전처럼 모든 이벤트를 판단한다(라이브러리로 쓸 때의 기본값)."""
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    event = _event(payload={"issue_number": 1, "assignees": ["jihye.park"]})
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path))
    assert result.action == "act"
    assert result.targeted == ""


def test_every_demo_event_is_addressed_to_the_profile_handle(workspace):
    profile = load_profile(workspace["settings"].profile_path)
    handle = my_handle(profile)
    assert handle == "kdkrkwhr"
    missed = [event.id for event in workspace["events"].values() if not targeting(event, handle)]
    assert missed == []


def test_capability_already_present_is_silent(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    event = _event(request="송금 취소 API는 어떻게 호출하나요?")
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path))
    assert result.action == "silence"
    assert result.code == "capability_already_present"
    assert result.evidence and "service.py" in result.evidence[0].path


def test_duplicate_fingerprint_is_silent(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    event = _event(request="중복 웹훅 테스트 요청")
    ledger.remember(event.fingerprint, run_id="run-x", event_id=event.id, status="executed")
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path))
    assert result.action == "silence"
    assert result.code == "duplicate_fingerprint"
    assert "run-x" in result.reason


def test_pending_approval_is_silent(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    event = _event(request="승인 대기 중 중복 요청")
    ledger.remember(event.fingerprint, run_id="run-p", event_id=event.id, status="awaiting_approval")
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path))
    assert result.action == "silence"
    assert result.code == "approval_pending"


def test_webhook_redelivery_keeps_the_same_fingerprint():
    first = _event(id="evt-a")
    second = _event(id="evt-b", payload={"issue_number": 1, "delivery": "retry-2"})
    assert first.fingerprint == second.fingerprint


def test_vague_request_is_held(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    result = triage(_event(request="정산 로직 좀 개선해 주세요."), workspace["repo"], ledger, load_intents(settings.intents_path))
    assert result.action == "hold"
    assert result.code == "underspecified_request"


def test_repo_change_with_protected_file_is_high_risk(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    event = _event(type="repo_change", request="lock 재생성", payload={"head": "abc1234", "files_changed": ["uv.lock"]})
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path))
    assert result.action == "act"
    assert result.code == "protected_files_in_change"
    assert result.risk == "high"


def test_intent_matching_prefers_the_longest_phrase(workspace):
    intents = load_intents(workspace["settings"].intents_path)
    key, symbols, phrase = match_intent("부분 환불 기능이 필요합니다", intents)
    assert key == "partial_refund"
    assert phrase == "부분 환불"
    assert "refund" in symbols


def test_triage_result_roundtrip():
    result = TriageResult(action="act", code="x", reason="y", evidence=[])
    assert TriageResult.from_dict(result.to_dict()) == result
