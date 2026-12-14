"""End to end: the seven demo events, including the three approval branches."""

from __future__ import annotations

import json

import pytest

from nightshift.runner import handle_event, pending_runs, resolve_run_dir, resume_run


@pytest.fixture(scope="module")
def workspace(tmp_path_factory, repo_template):
    """The seven events are one story, so this module shares one workspace and runs in order."""
    from conftest import build_workspace  # noqa: WPS433

    return build_workspace(tmp_path_factory.mktemp("e2e"), repo_template)


def _run(workspace, event_id, **kwargs):
    return handle_event(workspace["settings"], workspace["events"][event_id], **kwargs)


def test_01_approved_run_applies_spec_and_card(workspace):
    runtime = _run(workspace, "evt-2026-12-14-001")
    assert runtime.record.status == "awaiting_approval"
    assert [action["name"] for action in runtime.record.approval_actions] == [
        "apply_spec",
        "publish_card",
        "prepare_pull_request",
    ]
    assert runtime.record.verification[-1].verdict == "PASS"

    resumed = resume_run(workspace["settings"], runtime.run_dir, "approve", "스펙 승인", "김동기")
    assert resumed.record.status == "executed"
    assert resumed.record.approval_decision == "approve"
    kinds = [effect.kind for effect in resumed.record.effects]
    assert kinds == ["apply_spec", "publish_card", "prepare_pull_request"]

    repo = workspace["repo"]
    assert (repo / "specs" / "2026-12-14-partial-refund.md").exists()
    board = json.loads((workspace["settings"].board_dir / "board.json").read_text(encoding="utf-8"))
    assert board["cards"][0]["lane"] == "planned"
    assert board["cards"][0]["spec_path"] == "specs/2026-12-14-partial-refund.md"

    pr = json.loads((workspace["settings"].outbox_dir / f"pr-{resumed.record.run_id}.json").read_text(encoding="utf-8"))
    assert pr["dry_run"] is True
    assert pr["files"] == ["specs/2026-12-14-partial-refund.md"]


def test_02_silent_when_capability_exists(workspace):
    runtime = _run(workspace, "evt-2026-12-14-002")
    assert runtime.record.status == "silent"
    assert runtime.record.triage.code == "capability_already_present"
    # 무개입: 모델 호출(tool_call/model_message)이 전혀 없다
    assert not [step for step in runtime.record.timeline if step.kind in {"tool_call", "model_message"}]


def test_03_correction_loops_from_fail_to_pass(workspace):
    runtime = _run(workspace, "evt-2026-12-14-003")
    assert runtime.record.status == "awaiting_approval"
    verdicts = [item.verdict for item in runtime.record.verification]
    assert verdicts == ["FAIL", "PASS"]
    assert runtime.record.verification[0].score < runtime.record.verification[1].score

    resumed = resume_run(workspace["settings"], runtime.run_dir, "approve", "정정 반영", "김동기")
    assert resumed.record.status == "executed"
    assert (workspace["repo"] / "specs" / "2026-12-14-partial-refund-v2.md").exists()


def test_04_rejection_leaves_no_trace_in_the_repo(workspace):
    board_before = (workspace["settings"].board_dir / "board.json").read_text(encoding="utf-8")
    specs_before = sorted(path.name for path in (workspace["repo"] / "specs").glob("*.md"))

    runtime = _run(workspace, "evt-2026-12-14-004")
    assert runtime.record.status == "awaiting_approval"
    resumed = resume_run(workspace["settings"], runtime.run_dir, "reject", "v1 스키마 유지", "김동기")

    assert resumed.record.status == "rejected"
    assert resumed.record.effects == []
    assert resumed.record.approval_comment == "v1 스키마 유지"
    assert (workspace["settings"].board_dir / "board.json").read_text(encoding="utf-8") == board_before
    assert sorted(path.name for path in (workspace["repo"] / "specs").glob("*.md")) == specs_before


def test_05_vague_request_is_held_with_one_question(workspace):
    runtime = _run(workspace, "evt-2026-12-14-005")
    assert runtime.record.status == "held"
    assert runtime.record.question
    assert (runtime.run_dir / "question.md").exists()
    assert runtime.record.effects == []


def test_06_protected_file_escalates_without_side_effects(workspace):
    runtime = _run(workspace, "evt-2026-12-14-006")
    assert runtime.record.status == "escalated"
    assert runtime.record.triage.risk == "high"
    assert runtime.record.verification[-1].verdict == "PASS"
    assert runtime.record.effects == []


def test_07_redelivery_is_silent(workspace):
    runtime = _run(workspace, "evt-2026-12-14-007")
    assert runtime.record.status == "silent"
    assert runtime.record.triage.code == "duplicate_fingerprint"


def test_pending_queue_is_empty_at_the_end(workspace):
    assert pending_runs(workspace["settings"]) == []


def test_finished_run_cannot_be_resolved_as_pending(workspace):
    with pytest.raises(FileNotFoundError):
        resolve_run_dir(workspace["settings"], "evt-2026-12-14-002")
