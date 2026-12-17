"""Ready-to-use deliverables: PR markdown next to the JSON draft, MORNING_BRIEF.md, local repo CLI."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from nightshift import cli
from nightshift.authoring.pull_request import render_pr_body
from nightshift.runner import handle_event, resume_run


def test_pr_markdown_is_written_next_to_json(workspace):
    settings = workspace["settings"]
    runtime = handle_event(settings, workspace["events"]["evt-2026-12-14-001"])
    resumed = resume_run(settings, runtime.run_dir, "approve", "진행", "김동기")
    assert resumed.record.status == "executed"

    outbox = settings.outbox_dir
    json_path = outbox / f"pr-{resumed.record.run_id}.json"
    md_path = outbox / f"pr-{resumed.record.run_id}.md"
    assert json_path.exists() and md_path.exists()

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["dry_run"] is True
    assert payload["body_file"] == f"outbox/pr-{resumed.record.run_id}.md"

    body = md_path.read_text(encoding="utf-8")
    assert "## 요약" in body
    assert "specs/2026-12-14-partial-refund.md" in body
    assert "PASS 100/100" in body
    assert "## 구현 순서" in body
    assert "## 완료 기준" in body
    assert "push 는 하지 않았습니다" in body

    record = json.loads((runtime.run_dir / "run.json").read_text(encoding="utf-8"))["record"]
    assert record["artifacts"]["pr_body"] == f"outbox/pr-{resumed.record.run_id}.md"
    assert record["artifacts"]["pr_draft"] == f"outbox/pr-{resumed.record.run_id}.json"


def test_pr_body_renderer_works_without_a_plan():
    body = render_pr_body(
        title="[nightshift] 리뷰 요청",
        summary="동료 스펙 초안 검토",
        spec_path="inbox/draft.md",
        files=[],
        verification={"verdict": "PASS", "score": 100},
        event_id="evt-x",
        run_id="run-x",
    )
    assert "동료 스펙 초안 검토" in body
    assert "`inbox/draft.md`" in body
    assert "PASS 100/100" in body
    assert "구현 순서" not in body


def test_morning_brief_shows_pending_approval_then_generated_files(workspace):
    settings = workspace["settings"]
    runtime = handle_event(settings, workspace["events"]["evt-2026-12-14-001"])
    brief_path = settings.project_root / "MORNING_BRIEF.md"
    assert brief_path.exists()

    brief = brief_path.read_text(encoding="utf-8")
    assert "승인 대기 1건" in brief
    assert "evt-2026-12-14-001" in brief
    assert "apply_spec, publish_card, prepare_pull_request" in brief
    assert "staging/specs/2026-12-14-partial-refund.md" in brief

    resumed = resume_run(settings, runtime.run_dir, "approve", "진행", "김동기")
    brief = brief_path.read_text(encoding="utf-8")
    assert "승인 대기 0건" in brief
    assert f"PR 본문: `outbox/pr-{resumed.record.run_id}.md`" in brief
    assert f"PR 초안: `outbox/pr-{resumed.record.run_id}.json`" in brief
    assert "반영된 스펙: `" in brief


def test_morning_brief_lists_silence_and_hold_reasons(workspace):
    settings = workspace["settings"]
    handle_event(settings, workspace["events"]["evt-2026-12-14-002"])
    handle_event(settings, workspace["events"]["evt-2026-12-14-005"])
    handle_event(settings, workspace["events"]["evt-2026-12-14-008"])

    brief = (settings.project_root / "MORNING_BRIEF.md").read_text(encoding="utf-8")
    assert "침묵·보류 사유 (3건)" in brief
    assert "capability_already_present" in brief
    assert "service.py:52" in brief
    assert "underspecified_request" in brief
    assert "quiet_hours" in brief
    assert "승인 대기 0건" in brief


def test_cli_runs_against_an_arbitrary_local_git_checkout(tmp_path, repo_template, monkeypatch, capsys):
    from conftest import PROJECT, _specforge_scripts  # noqa: WPS433

    home = tmp_path / "home"
    for name in ("data", "policies"):
        shutil.copytree(PROJECT / name, home / name)

    repo = tmp_path / "my-app"
    shutil.copytree(repo_template, repo, symlinks=True)
    assert (repo / ".git").exists()

    events = tmp_path / "my-events.jsonl"
    events.write_text(
        json.dumps(
            {
                "id": "evt-my-001",
                "type": "issue_opened",
                "repo": "my-app",
                "received_at": "2026-12-17T09:40:00+09:00",
                "actor": "teammate",
                "request": "부분 환불 기능을 추가해 주세요. 운영자가 일부 금액만 되돌릴 수 있어야 합니다.",
                "payload": {"issue_number": 7, "title": "부분 환불", "assignees": ["kdkrkwhr"]},
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("SPECFORGE_HOME", str(_specforge_scripts()))
    prefix = ["--home", str(home), "--repo", str(repo), "--events", str(events)]

    assert cli.main(prefix + ["run", "evt-my-001"]) == 0
    out = capsys.readouterr().out
    assert "awaiting_approval" in out
    brief = (home / "MORNING_BRIEF.md").read_text(encoding="utf-8")
    assert "승인 대기 1건" in brief
    assert str(repo) in brief

    assert cli.main(prefix + ["approve", "evt-my-001", "--comment", "진행"]) == 0
    capsys.readouterr()

    assert (repo / "specs" / "2026-12-14-partial-refund.md").exists()
    outbox = home / "outbox"
    json_files = sorted(outbox.glob("pr-*.json"))
    md_files = sorted(outbox.glob("pr-*.md"))
    assert len(json_files) == 1 and len(md_files) == 1
    assert md_files[0].stem == json_files[0].stem
    assert "specs/2026-12-14-partial-refund.md" in md_files[0].read_text(encoding="utf-8")

    # brief 명령으로 다시 만들어도 같은 파일이 나온다
    assert cli.main(prefix + ["brief"]) == 0
    assert "승인 대기 0건" in capsys.readouterr().out
    assert (home / "MORNING_BRIEF.md").exists()
