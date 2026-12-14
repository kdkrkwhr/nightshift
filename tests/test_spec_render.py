"""The spec renderer must produce documents the real specforge verifier accepts."""

from __future__ import annotations

import json

import pytest

from nightshift.agent.policy import build_refund_plan, build_revision_plan, mark_missing_paths_new
from nightshift.authoring.spec import PlanError, render_spec, validate_plan
from nightshift.bridge import specforge
from nightshift.evidence import read_lines


@pytest.fixture()
def scan(workspace):
    return specforge.scan_context(workspace["settings"].specforge_scripts, workspace["repo"])


def _read(repo, path):
    lines, total = read_lines(repo, path, 1, total_lines_default(repo, path))
    return {"path": path, "total_lines": total, "lines": lines}


def total_lines_default(repo, path):
    return (repo / path).read_text(encoding="utf-8").count("\n") + 1


def test_rendered_refund_spec_passes_strict_verification(workspace, scan, tmp_path):
    repo = workspace["repo"]
    plan = build_refund_plan(
        workspace["events"]["evt-2026-12-14-001"],
        scan,
        _read(repo, "src/pulse_ledger/service.py"),
        _read(repo, "docs/architecture.md"),
    )
    spec = tmp_path / "refund.md"
    spec.write_text(render_spec(plan, scan, target_label=repo.name, date="2026-12-14"), encoding="utf-8")

    result = specforge.verify_spec(workspace["settings"].specforge_scripts, spec, repo, strict=True)
    assert result["verdict"] == "PASS", json.dumps(result["checks"], ensure_ascii=False)[:800]
    assert result["score"] == 100


def test_missing_path_is_caught_and_then_fixed(workspace, scan, tmp_path):
    repo = workspace["repo"]
    plan = build_revision_plan(
        workspace["events"]["evt-2026-12-14-003"],
        scan,
        _read(repo, "src/pulse_ledger/api.py"),
        first_guess=True,
    )
    spec = tmp_path / "v2.md"
    spec.write_text(render_spec(plan, scan, target_label=repo.name, date="2026-12-14"), encoding="utf-8")
    failed = specforge.verify_spec(workspace["settings"].specforge_scripts, spec, repo, strict=True)
    assert failed["verdict"] == "FAIL"
    missing = specforge.missing_paths(failed)
    assert "src/pulse_ledger/api_v2.py" in missing

    plan = build_revision_plan(
        workspace["events"]["evt-2026-12-14-003"],
        scan,
        _read(repo, "src/pulse_ledger/api.py"),
        first_guess=False,
    )
    plan.pop("revision_of", None)  # 이 테스트의 대상 저장소에는 1차 스펙이 아직 적용되지 않았다
    plan["evidence"] = [item for item in plan["evidence"] if "partial-refund.md" not in item["cite"]]
    fixed = mark_missing_paths_new(plan, missing)
    spec.write_text(render_spec(fixed, scan, target_label=repo.name, date="2026-12-14"), encoding="utf-8")
    passed = specforge.verify_spec(workspace["settings"].specforge_scripts, spec, repo, strict=True)
    assert passed["verdict"] == "PASS"


def test_plan_validation_rejects_thin_plans():
    with pytest.raises(PlanError):
        validate_plan({"title": "x"})
    with pytest.raises(PlanError):
        validate_plan(
            {
                "title": "x",
                "objective": "y",
                "in_scope": ["a"],
                "out_of_scope": ["b"],
                "evidence": [{"claim": "c", "cite": "`d`"}],
                "assumptions": [{"text": "t"}],
                "target_files": [{"path": "src/x.py", "action": "MODIFY"}],
                "steps": [{"title": "s", "change": "c"}],
                "done_criteria": ["only one"],
            }
        )
