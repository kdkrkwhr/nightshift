"""The deep agent's toolbelt.

Read tools (`repo_*`, `history_read`, `board_read`) look at the real repository and at what
earlier runs produced. Authoring tools write only into the run's staging directory. Three
tools reach outside the staging sandbox (`apply_spec`, `publish_card`, `prepare_pull_request`)
and each of them is registered with `interrupt_on`, so they cannot run without a human
decision on the LangGraph checkpoint.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from langchain_core.tools import tool

from .authoring.pull_request import render_pr_body
from .authoring.spec import PlanError, render_spec, validate_plan
from .authoring.workorder import render_review_card, render_workorder
from .bridge import agenthub, specforge
from .evidence import grep, read_lines, safe_path, sha256_file
from .models import Effect, VerificationRecord, now_iso
from .profile import pref
from .runtime import RunRuntime

WRITABLE_PREFIXES = ("specs/", "docs/")


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False)


def _clip(text: str, limit: int = 4000) -> str:
    return text if len(text) <= limit else text[:limit] + f"… (+{len(text) - limit} chars)"


def _planned_destination(rt: RunRuntime) -> str:
    """Where the spec will land in the target repository, independent of tool ordering.

    LangGraph runs the approved tool calls of one turn concurrently, so a card must not depend
    on `apply_spec` having finished first.
    """
    if rt.applied_specs:
        return rt.applied_specs[-1]
    if rt.verification and rt.plan and rt.verification[-1].spec_path:
        return f"specs/{Path(rt.verification[-1].spec_path).name}"
    return ""


def build_tools(rt: RunRuntime) -> list[Any]:
    settings = rt.settings
    repo = settings.repo_path

    def cached_scan() -> dict:
        if rt.scan is None:
            rt.scan = specforge.scan_context(settings.specforge_scripts, repo)
        return rt.scan

    def resolve_spec(spec_path: str) -> Path:
        candidate = Path(spec_path)
        if not candidate.is_absolute():
            candidate = rt.staging_dir / candidate
        candidate = candidate.resolve()
        if rt.staging_dir.resolve() not in candidate.parents:
            raise ValueError(f"스펙은 스테이징 디렉터리 안에 있어야 합니다: {spec_path}")
        if not candidate.is_file():
            raise ValueError(f"스펙 파일이 없습니다: {spec_path}")
        return candidate

    # ------------------------------------------------------------------ read tools
    @tool
    def repo_scan() -> str:
        """저장소 전체 스택·문서 상태·검증 명령·가드레일·최근 커밋을 한 번에 조회한다. 작업 시작 시 먼저 호출한다."""
        scan = cached_scan()
        return _dumps(
            {
                "target": scan.get("target", {}),
                "identity": scan.get("identity", {}),
                "docs": scan.get("docs", {}),
                "verification": scan.get("verification", {}),
                "guardrails": scan.get("guardrails", {}),
                "git": scan.get("git", {}),
                "topology": scan.get("topology", {}).get("directories", []),
                "warnings": scan.get("warnings", []),
            }
        )

    @tool
    def repo_read(path: str, start_line: int = 1, end_line: int = 120) -> str:
        """저장소의 실제 파일을 줄 번호와 함께 읽는다. 근거(path:line)를 만들 때 사용한다."""
        try:
            lines, total = read_lines(repo, path, start_line, end_line)
        except ValueError as exc:
            return _dumps({"error": str(exc)})
        return _dumps({"path": path, "total_lines": total, "start": start_line, "lines": lines})

    @tool
    def repo_grep(pattern: str, glob: str = "**/*.py", max_hits: int = 20) -> str:
        """저장소에서 정규식으로 코드를 검색한다. 기능이 이미 있는지 확인할 때 사용한다."""
        hits = grep(repo, pattern, glob=glob, max_hits=max_hits)
        return _dumps(
            {
                "pattern": pattern,
                "count": len(hits),
                "hits": [{"path": item.path, "line": item.line, "text": item.text} for item in hits],
            }
        )

    @tool
    def repo_git_log(limit: int = 5) -> str:
        """대상 저장소의 최근 커밋을 조회한다."""
        try:
            out = subprocess.run(
                ["git", "-C", str(repo), "log", f"-{max(1, min(limit, 20))}", "--pretty=%h %ad %s", "--date=short"],
                capture_output=True,
                text=True,
                timeout=20,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return _dumps({"error": f"git log 실패: {exc}"})
        commits = [line for line in out.stdout.splitlines() if line.strip()]
        return _dumps({"commits": commits, "stderr": out.stderr.strip()[:200]})

    @tool
    def history_read(limit: int = 5) -> str:
        """이전 실행(run)과 이 저장소에 이미 적용된 스펙을 조회한다. 같은 일을 두 번 하지 않기 위해 사용한다."""
        specs_dir = repo / "specs"
        specs = sorted(path.name for path in specs_dir.glob("*.md")) if specs_dir.exists() else []
        return _dumps(
            {
                "previous_runs": rt.ledger.recent_runs(limit),
                "applied_specs": specs,
                "revisions": rt.ledger.lookup(rt.event.fingerprint),
            }
        )

    @tool
    def board_read() -> str:
        """Agent Hub 칸반 보드의 현재 카드 목록을 조회한다."""
        board = agenthub.load_board(settings.board_dir)
        return _dumps(
            {
                "lanes": board.get("lanes", []),
                "cards": [
                    {key: card.get(key) for key in ("id", "title", "lane", "spec_path", "run_id")}
                    for card in board.get("cards", [])
                ],
            }
        )

    # --------------------------------------------------------------- authoring tools
    @tool
    def draft_spec(plan_json: str, filename: str = "") -> str:
        """스펙 계획(JSON)을 받아 SpecForge 형식 스펙을 스테이징에 작성한다.

        plan_json 필드: title, objective, request, non_goals, in_scope, out_of_scope,
        evidence[{claim,cite,confidence}], assumptions[{id,text,why,falsify}],
        open_questions[{text,recommendation}], target_files[{path,action,purpose}],
        steps[{title,files,change,why,verify}], done_criteria[], guardrails[], rollback.
        """
        try:
            plan = json.loads(plan_json)
        except json.JSONDecodeError as exc:
            return _dumps({"error": f"plan_json 이 올바른 JSON 이 아닙니다: {exc}"})
        if not isinstance(plan, dict):
            return _dumps({"error": "plan_json 은 객체여야 합니다."})
        try:
            validate_plan(plan)
        except PlanError as exc:
            return _dumps({"error": str(exc)})

        scan = cached_scan()
        date = now_iso()[:10]
        name = filename or f"{date}-{plan['title'].split(':')[0][:40].strip().replace(' ', '-')}.md"
        if not name.endswith(".md"):
            name += ".md"
        spec_dir = rt.staging_dir / "specs"
        spec_dir.mkdir(parents=True, exist_ok=True)
        spec_path = spec_dir / name
        plan.setdefault("intent_key", rt.triage.intent_key)
        text = render_spec(plan, scan, target_label=repo.name, date=date, profile=rt.profile)
        spec_path.write_text(text, encoding="utf-8")
        rt.plan = plan
        rt.artifact("spec_draft", spec_path)
        rt.sync()
        return _dumps(
            {
                "spec_path": str(spec_path.relative_to(rt.staging_dir)),
                "bytes": len(text.encode("utf-8")),
                "sha256": sha256_file(spec_path),
                "target_files": [item["path"] for item in plan["target_files"]],
            }
        )

    @tool
    def verify_spec(spec_path: str, strict: bool | None = None) -> str:
        """작성한 스펙을 specforge 검증기로 검사한다. PASS 가 나올 때까지 고쳐서 다시 검사한다.

        strict 를 생략하면 사용자 프로필의 verify_mode 를 따른다.
        """
        if strict is None:
            strict = pref(rt.profile, "verify_mode", "strict") != "plain"
        if rt.verify_attempts >= settings.max_verify_attempts:
            return _dumps(
                {
                    "error": "검증 예산을 모두 사용했습니다.",
                    "attempts": rt.verify_attempts,
                    "last_failures": rt.findings[-8:],
                }
            )
        try:
            target = resolve_spec(spec_path)
        except ValueError as exc:
            return _dumps({"error": str(exc)})

        result = specforge.verify_spec(settings.specforge_scripts, target, repo, strict=strict)
        rt.verify_attempts += 1
        failures = specforge.failing_findings(result)
        rt.verification.append(
            VerificationRecord(
                attempt=rt.verify_attempts,
                verdict=result.get("verdict", "ERROR"),
                score=int(result.get("score", 0)),
                spec_path=str(target.relative_to(rt.staging_dir)),
                failures=failures,
                summary=f"{result.get('error_count', 0)} error / {result.get('warning_count', 0)} warning",
            )
        )
        if result.get("verdict") != "PASS":
            rt.findings.extend(failures)
        rt.sync()
        return _dumps(
            {
                "attempt": rt.verify_attempts,
                "verdict": result.get("verdict"),
                "score": result.get("score"),
                "error_count": result.get("error_count"),
                "warning_count": result.get("warning_count"),
                "failures": failures[:10],
                "missing_paths": specforge.missing_paths(result),
                "budget_left": max(0, settings.max_verify_attempts - rt.verify_attempts),
            }
        )

    # ------------------------------------------------------- gated (approval) tools
    @tool
    def apply_spec(spec_path: str, destination: str = "") -> str:
        """[승인 필요] 검증을 통과한 스펙을 대상 저장소의 specs/ 로 복사한다."""
        try:
            source = resolve_spec(spec_path)
        except ValueError as exc:
            return _dumps({"error": str(exc)})

        passed = any(item.verdict == "PASS" for item in rt.verification)
        if not passed:
            return _dumps({"error": "검증(PASS)을 통과하지 않은 스펙은 적용할 수 없습니다."})

        rel = destination or f"specs/{source.name}"
        if not rel.startswith(WRITABLE_PREFIXES):
            return _dumps({"error": f"적용 가능한 경로는 {WRITABLE_PREFIXES} 아래뿐입니다: {rel}"})
        try:
            target = safe_path(repo, rel)
        except ValueError as exc:
            return _dumps({"error": str(exc)})

        before = sha256_file(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
        after = sha256_file(target)
        rt.effects.append(
            Effect(
                kind="apply_spec",
                target=rel,
                detail=f"검증 통과 스펙 {source.name} 적용",
                sha256_before=before,
                sha256_after=after,
            )
        )
        rt.applied_specs.append(rel)
        rt.artifact("applied_spec", target)
        rt.sync()
        return _dumps({"applied": rel, "sha256": after, "created": before is None})

    @tool
    def publish_card(lane: str = "planned", title: str = "", note: str = "") -> str:
        """[승인 필요] 검증된 스펙과 작업지시서를 Agent Hub 칸반 보드에 카드로 올린다.

        다른 사람이 보낸 스펙을 검토만 한 경우에는 note 에 검토 의견을 적는다.
        """
        verification = rt.verification[-1] if rt.verification else None
        if verification is None or verification.verdict != "PASS":
            return _dumps({"error": "검증(PASS)을 통과한 스펙만 카드로 올릴 수 있습니다."})

        spec_path = _planned_destination(rt) or rt.record.artifacts.get("spec_draft", "")
        commands = [
            item["command"] for item in cached_scan().get("verification", {}).get("commands", []) if item.get("command")
        ]
        lane = lane or pref(rt.profile, "default_lane", "planned")
        assignee = pref(rt.profile, "assignee", "coding-agent")
        if rt.plan:
            workorder_md = render_workorder(
                plan=rt.plan,
                spec_path=spec_path,
                verdict=verification.verdict,
                score=verification.score,
                risk=rt.triage.risk,
                event_id=rt.event.id,
                run_id=rt.record.run_id,
                commands=commands,
            )
        else:
            workorder_md = render_review_card(
                title=title or rt.event.request[:80] or rt.event.id,
                spec_path=spec_path,
                verdict=verification.verdict,
                score=verification.score,
                risk=rt.triage.risk,
                event_id=rt.event.id,
                run_id=rt.record.run_id,
                note=note,
                commands=commands,
            )
        board_path = settings.board_dir / "board.json"
        before = sha256_file(board_path)
        card = agenthub.add_card(
            settings.board_dir,
            title=title or rt.plan["title"],
            lane=lane,
            workorder_md=workorder_md,
            spec_path=spec_path,
            event_id=rt.event.id,
            run_id=rt.record.run_id,
            risk=rt.triage.risk,
            verification={"verdict": verification.verdict, "score": verification.score},
            assignee=assignee,
            tags=[rt.triage.intent_key or rt.event.type],
        )
        after = sha256_file(board_path)
        rt.effects.append(
            Effect(
                kind="publish_card",
                target=f"board/{card['id']}",
                detail=f"{lane} 레인에 카드 생성 ({card['title']})",
                sha256_before=before,
                sha256_after=after,
            )
        )
        rt.artifact("kanban_card", card["workorder_path"])
        rt.sync()
        return _dumps({"card_id": card["id"], "lane": card["lane"], "workorder": card["workorder_path"]})

    @tool
    def prepare_pull_request(title: str, body: str = "") -> str:
        """[승인 필요] PR 초안을 outbox 에 만든다: pr-*.json(기계용)과 pr-*.md(붙여넣을 본문). push 는 하지 않는다(dry-run)."""
        files = [_planned_destination(rt)] if _planned_destination(rt) else []
        branch = f"nightshift/{rt.record.run_id}"
        payload = {
            "dry_run": True,
            "run_id": rt.record.run_id,
            "event_id": rt.event.id,
            "base": "main",
            "branch": branch,
            "title": title,
            "body": body or rt.plan.get("objective", ""),
            "files": files,
            "created_at": now_iso(),
        }
        outbox = settings.outbox_dir
        outbox.mkdir(parents=True, exist_ok=True)
        path = outbox / f"pr-{rt.record.run_id}.json"
        body_path = outbox / f"pr-{rt.record.run_id}.md"

        verification = rt.verification[-1] if rt.verification else None
        commands = [
            item["command"]
            for item in cached_scan().get("verification", {}).get("commands", [])
            if item.get("command")
        ]
        body_markdown = render_pr_body(
            title=title,
            summary=body or rt.plan.get("objective", ""),
            spec_path=files[0] if files else rt.record.artifacts.get("spec_draft", ""),
            files=files,
            verification=(
                {"verdict": verification.verdict, "score": verification.score} if verification else None
            ),
            risk=rt.triage.risk,
            plan=rt.plan,
            commands=commands,
            event_id=rt.event.id,
            run_id=rt.record.run_id,
            branch=branch,
            base=payload["base"],
        )
        try:
            payload["body_file"] = str(body_path.relative_to(settings.project_root))
        except ValueError:
            payload["body_file"] = str(body_path)

        before = sha256_file(path)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        body_path.write_text(body_markdown, encoding="utf-8")
        rt.effects.append(
            Effect(
                kind="prepare_pull_request",
                target=str(path.relative_to(settings.project_root)),
                detail="PR 초안 생성 (outbox/pr-*.json, outbox/pr-*.md, push 없음, dry-run)",
                sha256_before=before,
                sha256_after=sha256_file(path),
                dry_run=True,
            )
        )
        rt.artifact("pr_draft", path)
        rt.artifact("pr_body", body_path)
        rt.sync()
        return _dumps(
            {
                "pr_draft": str(path),
                "pr_body": str(body_path),
                "dry_run": True,
                "files": payload["files"],
            }
        )

    # ----------------------------------------------------------------- declaration
    @tool
    def finish(outcome: str, summary: str, next_action: str = "", question: str = "") -> str:
        """이번 실행의 결론을 선언한다. outcome 은 executed | escalated | held | failed 중 하나다."""
        if outcome not in {"executed", "escalated", "held", "failed"}:
            return _dumps({"error": "outcome 은 executed | escalated | held | failed 중 하나여야 합니다."})
        rt.outcome = outcome
        rt.record.outcome_summary = summary
        rt.record.next_action = next_action
        rt.record.question = question
        rt.sync()
        return _dumps({"ok": True, "outcome": outcome})

    return [
        repo_scan,
        repo_read,
        repo_grep,
        repo_git_log,
        history_read,
        board_read,
        draft_spec,
        verify_spec,
        apply_spec,
        publish_card,
        prepare_pull_request,
        finish,
    ]


GATED_TOOLS = {
    "apply_spec": {"allowed_decisions": ["approve", "reject"]},
    "publish_card": {"allowed_decisions": ["approve", "reject"]},
    "prepare_pull_request": {"allowed_decisions": ["approve", "reject"]},
}
