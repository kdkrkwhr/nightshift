"""Personalization: the same events behave differently for a different profile or history."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

from nightshift.events import Event
from nightshift.profile import in_quiet_hours, load_profile
from nightshift.runner import handle_event
from nightshift.state import Ledger
from nightshift.triage import load_intents, triage


def _event(**overrides) -> Event:
    base = {
        "id": "evt-profile",
        "type": "issue_opened",
        "repo": "pulse-ledger",
        "received_at": "2026-12-14T10:00:00+09:00",
        "request": "부분 환불 기능이 필요합니다.",
        "payload": {"issue_number": 900, "assignees": ["kdkrkwhr"]},
    }
    base.update(overrides)
    return Event.from_dict(base)


def test_default_profile_follows_quiet_hours():
    profile = load_profile(Path(__file__).resolve().parents[1] / "data" / "profile" / "default.json")
    assert in_quiet_hours(profile, "2026-12-14T23:10:00+09:00")[0] is True
    assert in_quiet_hours(profile, "2026-12-14T09:20:00+09:00")[0] is False


def test_quiet_hours_hold_without_a_model_call(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    profile = load_profile(settings.profile_path)
    event = _event(received_at="2026-12-14T23:10:00+09:00")
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path), profile)
    assert result.action == "hold"
    assert result.code == "quiet_hours"

    runtime = handle_event(settings, event)
    assert runtime.record.status == "held"
    assert runtime.record.question
    assert [step.kind for step in runtime.record.timeline][-1] in {"phase", "hold", "triage", "profile", "event"}


def test_quiet_hours_can_be_turned_off_by_profile(workspace):
    settings = workspace["settings"]
    compact = dataclasses.replace(settings, profile_path=workspace["root"] / "data" / "profile" / "compact.json")
    ledger = Ledger(settings.ledger_path)
    profile = load_profile(compact.profile_path)
    event = _event(received_at="2026-12-14T23:10:00+09:00", payload={"issue_number": 901, "assignees": ["kdkrkwhr"]})
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path), profile)
    assert result.action == "act"


def test_rejection_is_remembered_and_changes_later_behavior(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    profile = load_profile(settings.profile_path)
    ledger.learn_rejection(
        "response_schema",
        reason="v1 응답 스키마 유지, RFC 없이는 안 됨",
        run_id="run-past",
        event_id="evt-past",
    )
    event = _event(request="응답 스키마 정리 다시 올립니다.", payload={"issue_number": 902, "assignees": ["kdkrkwhr"]})
    result = triage(event, workspace["repo"], ledger, load_intents(settings.intents_path), profile)
    assert result.action == "hold"
    assert result.code == "previously_rejected"
    assert "run-past" in result.reason
    assert "RFC" in result.reason


def test_compact_profile_changes_card_lane_assignee_and_spec_detail(workspace):
    compact_settings = dataclasses.replace(
        workspace["settings"], profile_path=workspace["root"] / "data" / "profile" / "compact.json"
    )
    runtime = handle_event(compact_settings, workspace["events"]["evt-2026-12-14-001"], decide="approve", comment="ok")
    assert runtime.record.status == "executed"

    board = json.loads((compact_settings.board_dir / "board.json").read_text(encoding="utf-8"))
    card = board["cards"][0]
    assert card["lane"] == "inbox"
    assert card["assignee"] == "codex"

    spec = (workspace["repo"] / "specs" / "2026-12-14-partial-refund.md").read_text(encoding="utf-8")
    assert "Open questions" not in spec
    assert "**정렬된 목표:**" in spec
    assert spec.count("| A1 |") == 1 and "| A3 |" not in spec  # compact: 가정 2개까지만


def test_default_profile_keeps_planned_lane_and_three_assumptions(workspace):
    runtime = handle_event(workspace["settings"], workspace["events"]["evt-2026-12-14-001"], decide="approve", comment="ok")
    assert runtime.record.status == "executed"
    board = json.loads((workspace["settings"].board_dir / "board.json").read_text(encoding="utf-8"))
    card = board["cards"][0]
    assert card["lane"] == "planned"
    assert card["assignee"] == "coding-agent"
    spec = (workspace["repo"] / "specs" / "2026-12-14-partial-refund.md").read_text(encoding="utf-8")
    assert "| A3 |" in spec
    assert "Open questions" in spec
