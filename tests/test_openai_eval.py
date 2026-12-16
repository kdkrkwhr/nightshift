"""OpenAI 실모델 평가 스크립트: 기준표·프롬프트·집계·드라이런 산출물.

실제 API 호출은 하지 않는다. 드라이런 모의 모델로 파일 포맷과 집계를 검증하고,
기준표(data/eval/labels.json)가 결정적 게이트의 실제 판정과 같은지 대조한다.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from nightshift.models import Event
from nightshift.profile import load_profile
from nightshift.state import Ledger
from nightshift.triage import load_intents, triage
from run_openai_eval import (
    PROMPT_VERSION,
    Usage,
    capability_probe,
    cost_usd,
    load_cases,
    load_labels,
    load_json,
    main,
    parse_decision,
    system_prompt,
)

PROJECT = Path(__file__).resolve().parents[1]


def _policies() -> dict:
    return load_json(PROJECT / "policies" / "intents.json")


def _pricing() -> dict:
    return load_json(PROJECT / "data" / "eval" / "pricing.json")


# ------------------------------------------------------------------ 기준표
def test_labels_cover_every_case():
    cases = load_cases(load_labels())
    ids = [case["event"].id for case in cases]
    assert len(ids) == 10
    assert ids[0] == "evt-2026-12-14-001"
    assert ids[-1] == "evt-2026-12-15-010"
    for case in cases:
        label = case["label"]
        assert label["expected_action"] in {"act", "silence", "hold"}
        assert label["expected_code"]
        assert label["expected_status"] in {"executed", "silent", "held", "rejected", "escalated"}


def test_expected_labels_match_the_deterministic_gate(workspace):
    """기준표가 실제 게이트 판정(같은 순서·같은 이력)과 어긋나지 않는지 확인한다."""
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    intents = load_intents(settings.intents_path)
    profile = load_profile(settings.profile_path)
    for case in load_cases(load_labels()):
        event: Event = case["event"]
        label = case["label"]
        result = triage(event, workspace["repo"], ledger, intents, profile)
        assert (result.action, result.code) == (label["expected_action"], label["expected_code"]), event.id
        ledger.remember(event.fingerprint, run_id=f"run-{event.id}", event_id=event.id,
                        status=label["expected_status"])
        if label["expected_status"] == "rejected":
            ledger.learn_rejection(
                result.intent_key or "response_schema",
                reason=label["reject_reason"],
                run_id=f"run-{event.id}",
                event_id=event.id,
            )


def test_extra_case_is_someone_elses_issue(workspace):
    settings = workspace["settings"]
    ledger = Ledger(settings.ledger_path)
    case = [case for case in load_cases(load_labels()) if case["event"].id == "evt-2026-12-15-010"][0]
    result = triage(
        case["event"],
        workspace["repo"],
        ledger,
        load_intents(settings.intents_path),
        load_profile(settings.profile_path),
    )
    assert result.action == "silence"
    assert result.code == "not_targeted_to_me"


# ------------------------------------------------------------------ 프롬프트·집계
def test_capability_probe_marks_present_and_missing_symbols(workspace):
    text = capability_probe(workspace["repo"], _policies())
    assert "cancel_transfer: `src/pulse_ledger/service.py:52`" in text
    assert "- refund: 없음" in text
    assert "- response_schema: 없음" in text


def test_system_prompt_keeps_single_braces_and_the_probe(workspace):
    text = system_prompt(workspace["repo"], load_profile(workspace["settings"].profile_path), _policies())
    assert "@kdkrkwhr" in text
    assert "기능 존재 확인표" in text
    assert "capability_already_present" in text
    assert '"decision": "silence|hold|act"' in text
    assert "{{" not in text


def test_parse_decision_reads_fenced_json():
    parsed = parse_decision('```json\n{"decision": "hold", "code": "quiet_hours", "reason": "밤"}\n```')
    assert parsed["decision"] == "hold"
    assert parsed["code"] == "quiet_hours"

    with pytest.raises(ValueError):
        parse_decision('{"decision": "maybe", "code": "x"}')


def test_cost_uses_the_price_table():
    pricing = _pricing()
    assert cost_usd("openai:gpt-4o-mini", Usage(input_tokens=1_000_000, output_tokens=0), pricing) == 0.15
    assert cost_usd("openai:gpt-4o", Usage(input_tokens=0, output_tokens=1_000_000), pricing) == 10.0
    assert cost_usd("openai:unknown-model", Usage(input_tokens=10, output_tokens=10), pricing) is None


# ------------------------------------------------------------------ 드라이런 산출물
def test_judge_dry_run_writes_traces_and_comparison(tmp_path):
    code = main(["--dry-run", "--out", str(tmp_path), "--stamp", "t", "--repeat", "1"])
    assert code == 0
    base = tmp_path / "t-judge-dryrun"
    assert (base / "COMPARISON.md").exists()
    assert (base / "prompt-system.md").exists()
    index = load_json(base / "index.json")
    assert index["mode"] == "dry-run"
    assert index["prompt_version"] == PROMPT_VERSION
    lines = (base / "gpt-4o-mini" / "trace.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 10
    first = json.loads(lines[0])
    assert first["mode"] == "dry-run"
    assert first["match"]["code"] is True
    assert first["prompt"]["user"].startswith("## 판단할 이벤트")
    assert (tmp_path / "latest.json").exists()


def test_agent_dry_run_runs_the_pipeline_end_to_end(tmp_path):
    code = main(
        [
            "--dry-run",
            "--mode",
            "agent",
            "--models",
            "openai:gpt-4o-mini",
            "--only",
            "evt-2026-12-14-005,evt-2026-12-15-010",
            "--out",
            str(tmp_path),
            "--work",
            str(tmp_path / "work"),
            "--stamp",
            "a",
        ]
    )
    assert code == 0
    base = tmp_path / "a-agent-dryrun"
    lines = (base / "gpt-4o-mini" / "trace.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    records = [json.loads(line) for line in lines]
    assert [record["event_id"] for record in records] == ["evt-2026-12-14-005", "evt-2026-12-15-010"]
    assert [record["status"] for record in records] == ["held", "silent"]
    for record in records:
        assert record["match"]["status"] is True
        assert (PROJECT / record["trace"]).exists()


def test_live_without_a_key_stops_before_calling(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        main(["--live", "--stamp", "nokey", "--out", "unused"])
