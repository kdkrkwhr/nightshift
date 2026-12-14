"""Approval arrives in a later process: the checkpoint, not Python memory, carries the run."""

from __future__ import annotations

from nightshift.runner import handle_event, load_runtime, resolve_run_dir, resume_run


def test_interrupt_survives_a_fresh_process(workspace):
    runtime = handle_event(workspace["settings"], workspace["events"]["evt-2026-12-14-001"])
    assert runtime.record.status == "awaiting_approval"
    run_dir = runtime.run_dir

    # Nothing of the original Python objects is reused here: load_runtime reads run.json,
    # build_agent rebuilds the same graph, and SqliteSaver replays the checkpoint.
    assert resolve_run_dir(workspace["settings"], "evt-2026-12-14-001") == run_dir
    reloaded = load_runtime(workspace["settings"], run_dir)
    assert reloaded.record.status == "awaiting_approval"
    assert reloaded.record.approval_actions

    resumed = resume_run(workspace["settings"], run_dir, "approve", "다음 날 승인", "김동기")
    assert resumed.record.status == "executed"
    assert resumed.record.decided_by == "김동기"
    assert resumed.record.effects
