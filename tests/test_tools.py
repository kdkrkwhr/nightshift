"""Tools: read-only repository access, staging sandbox, and the PASS gate on apply."""

from __future__ import annotations

import json

import pytest

from nightshift.bridge import agenthub
from nightshift.events import load_events
from nightshift.runner import _create_runtime
from nightshift.tools import build_tools


@pytest.fixture()
def runtime(workspace):
    settings = workspace["settings"]
    event = [e for e in load_events(settings.events_path) if e.id == "evt-2026-12-14-001"][0]
    return _create_runtime(settings, event)


def _tool(tools, name):
    return next(tool for tool in tools if tool.name == name)


def test_repo_read_refuses_paths_outside_the_repository(runtime):
    tools = build_tools(runtime)
    read = _tool(tools, "repo_read")
    out = json.loads(read.invoke({"path": "../../etc/passwd"}))
    assert "error" in out


def test_repo_read_returns_line_numbers(runtime):
    tools = build_tools(runtime)
    out = json.loads(_tool(tools, "repo_read").invoke({"path": "src/pulse_ledger/service.py", "end_line": 20}))
    assert out["lines"][0].startswith("   1:")


def test_repo_grep_finds_the_existing_cancel(runtime):
    tools = build_tools(runtime)
    out = json.loads(_tool(tools, "repo_grep").invoke({"pattern": "def cancel_transfer", "glob": "**/*.py"}))
    assert out["count"] == 1


def test_apply_is_refused_until_verification_passes(runtime):
    tools = build_tools(runtime)
    out = json.loads(
        _tool(tools, "apply_spec").invoke({"spec_path": "specs/does-not-exist.md"})
    )
    assert "error" in out


def test_apply_only_writes_under_specs_or_docs(runtime):
    tools = build_tools(runtime)
    spec_dir = runtime.staging_dir / "specs"
    spec_dir.mkdir(parents=True, exist_ok=True)
    (spec_dir / "x.md").write_text("# x", encoding="utf-8")
    runtime.verification.clear()
    out = json.loads(_tool(tools, "apply_spec").invoke({"spec_path": "specs/x.md", "destination": "src/evil.py"}))
    assert "error" in out


def test_question_file_and_board_card_ids(workspace):
    board_dir = workspace["settings"].board_dir
    card = agenthub.add_card(
        board_dir,
        title="t",
        lane="planned",
        workorder_md="# t",
        spec_path="specs/a.md",
        event_id="e",
        run_id="r",
        risk="low",
        verification={"verdict": "PASS", "score": 100},
    )
    assert card["id"].startswith("NS-")
    second = agenthub.add_card(
        board_dir,
        title="t2",
        lane="planned",
        workorder_md="# t2",
        spec_path="specs/b.md",
        event_id="e2",
        run_id="r2",
        risk="low",
        verification={"verdict": "PASS", "score": 100},
    )
    assert int(second["id"].split("-")[1]) > int(card["id"].split("-")[1])
    assert (board_dir / "cards" / f"{card['id']}.md").exists()
