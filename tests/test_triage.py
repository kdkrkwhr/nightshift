"""The gate: silence, hold, act — decided from repository evidence, without a model call."""

from __future__ import annotations

from nightshift.models import Event, TriageResult
from nightshift.state import Ledger
from nightshift.triage import load_intents, match_intent, triage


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
