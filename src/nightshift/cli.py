"""Command line entry point: `nightshift <command>`.

    nightshift setup --reset
    nightshift events
    nightshift run evt-2026-12-14-001
    nightshift approve evt-2026-12-14-001 --comment "…"
    nightshift reject  evt-2026-12-14-004 --comment "…"
    nightshift pending
    nightshift brief
    nightshift report
    nightshift doctor
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from .brief import write_morning_brief
from .config import Settings, load_settings
from .events import EventStreamError, find_event, load_events
from .report import render_table, write_report
from .runner import handle_event, pending_runs, resolve_run_dir, resume_run
from .state import Ledger


def _settings(args: argparse.Namespace) -> Settings:
    return load_settings(
        project_root=args.home,
        repo_path=args.repo,
        events_path=args.events,
        model=args.model,
        profile_path=args.profile,
    )


def _print_run(runtime) -> None:
    record = runtime.record
    print(f"run       : {record.run_id}")
    print(f"event     : {record.event_id} ({runtime.event.type})")
    print(f"gate      : {record.triage.action} / {record.triage.code}")
    print(f"status    : {record.status}")
    if record.verification:
        last = record.verification[-1]
        chain = " → ".join(f"{item.verdict} {item.score}" for item in record.verification)
        print(f"verify    : {chain} (최종 {last.verdict} {last.score}/100)")
    if record.approval_actions:
        names = ", ".join(action["name"] for action in record.approval_actions)
        print(f"approval  : {record.approval_decision or '대기'} ({names})")
    if record.effects:
        for effect in record.effects:
            suffix = " [dry-run]" if effect.dry_run else ""
            print(f"effect    : {effect.kind} → {effect.target}{suffix}")
    if record.outcome_summary:
        print(f"summary   : {record.outcome_summary}")
    if record.question:
        print(f"question  : {record.question}")
    print(f"trace     : {runtime.run_dir / 'trace.md'}")
    if record.status == "awaiting_approval":
        print("")
        print(f"다음 단계 : nightshift approve {record.event_id} --comment \"...\"")
        print(f"           nightshift reject  {record.event_id} --comment \"...\"")


def _reset(settings: Settings) -> None:
    for path in (settings.runs_dir, settings.state_dir, settings.board_dir, settings.outbox_dir):
        if path.exists():
            shutil.rmtree(path)
    brief = settings.project_root / "MORNING_BRIEF.md"
    if brief.exists():
        brief.unlink()
    settings.ensure_dirs()


def cmd_setup(settings: Settings, args: argparse.Namespace) -> int:
    sys.path.insert(0, str(settings.project_root / "scripts"))
    from make_demo_repo import build  # noqa: WPS433 - script import by design

    repo = build()
    print(f"데모 저장소: {repo}")
    if args.reset:
        _reset(settings)
        print("실행 기록·보드·외부 반출함을 초기화했습니다.")
    else:
        settings.ensure_dirs()
    Ledger(settings.ledger_path).save()
    print("다음 단계: nightshift run --all")
    return 0


def cmd_events(settings: Settings, args: argparse.Namespace) -> int:
    for event in load_events(settings.events_path):
        print(f"{event.id}  {event.type:<14} {event.repo:<14} {event.request[:70]}")
    return 0


def cmd_run(settings: Settings, args: argparse.Namespace) -> int:
    decisions = {}
    if args.decisions:
        decisions = json.loads(Path(args.decisions).read_text(encoding="utf-8"))

    if args.all:
        events = load_events(settings.events_path)
    else:
        if not args.event:
            print("이벤트 id 를 주거나 --all 을 쓰세요.", file=sys.stderr)
            return 2
        events = [find_event(settings.events_path, args.event)]

    for event in events:
        decision = args.decide or decisions.get(event.id, {}).get("decide")
        comment = args.comment or decisions.get(event.id, {}).get("comment", "")
        decided_by = args.decided_by or decisions.get(event.id, {}).get("by", "cli")
        runtime = handle_event(
            settings, event, decide=decision, comment=comment, decided_by=decided_by
        )
        print(f"\n=== {event.id} ===")
        _print_run(runtime)
    return 0


def cmd_decide(settings: Settings, args: argparse.Namespace, decision: str) -> int:
    run_dir = resolve_run_dir(settings, args.target)
    runtime = resume_run(
        settings, run_dir, decision, comment=args.comment, decided_by=args.by
    )
    print(f"=== {decision} {args.target} ===")
    _print_run(runtime)
    return 0


def cmd_pending(settings: Settings, args: argparse.Namespace) -> int:
    records = pending_runs(settings)
    if not records:
        print("승인 대기 중인 실행이 없습니다.")
        return 0
    for record in records:
        names = ", ".join(action["name"] for action in record.approval_actions)
        print(f"{record.run_id}  {record.event_id}  {names}")
    return 0


def cmd_report(settings: Settings, args: argparse.Namespace) -> int:
    from .report import collect_runs

    path = write_report(settings)
    print(render_table(collect_runs(settings)))
    print(f"\n보고서: {path}")
    return 0


def cmd_brief(settings: Settings, args: argparse.Namespace) -> int:
    path = write_morning_brief(settings)
    print(path.read_text(encoding="utf-8"))
    print(f"아침 요약: {path}")
    return 0


def cmd_doctor(settings: Settings, args: argparse.Namespace) -> int:
    import importlib.metadata as metadata

    print("설정")
    for key, value in settings.describe().items():
        print(f"  {key:<22} {value}")
    print("환경")
    for package in ("deepagents", "langgraph", "langchain-core", "langgraph-checkpoint-sqlite"):
        try:
            print(f"  {package:<22} {metadata.version(package)}")
        except metadata.PackageNotFoundError:
            print(f"  {package:<22} 없음")
    ok = True
    checks = {
        "대상 저장소": settings.repo_path.exists(),
        "specforge scan": (settings.specforge_scripts / "scan_context.py").exists(),
        "specforge verify": (settings.specforge_scripts / "verify_spec.py").exists(),
        "이벤트 파일": settings.events_path.exists(),
        "intent 정책": settings.intents_path.exists(),
    }
    print("확인")
    for label, value in checks.items():
        print(f"  {'✓' if value else '✗'} {label}")
        ok = ok and value
    if not checks["대상 저장소"]:
        print("  → python scripts/make_demo_repo.py 로 데모 저장소를 만드세요.")
    if not checks["specforge scan"]:
        print("  → git clone https://github.com/kdkrkwhr/specforge refs/specforge")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nightshift", description="이벤트 기반 개인 에이전트")
    parser.add_argument("--home", help="프로젝트 루트 (기본: 저장소 루트)")
    parser.add_argument("--repo", help="대상 저장소 경로")
    parser.add_argument("--events", help="이벤트 스트림 경로")
    parser.add_argument("--model", help="scripted 또는 provider:model")
    parser.add_argument("--profile", help="사용자 프로필 JSON (기본: data/profile/default.json)")
    sub = parser.add_subparsers(dest="command", required=True)

    setup = sub.add_parser("setup", help="데모 저장소를 만들고 상태를 초기화한다")
    setup.add_argument("--reset", action="store_true", help="runs/state/board/outbox 를 지운다")

    sub.add_parser("events", help="이벤트 스트림을 나열한다")

    run = sub.add_parser("run", help="이벤트를 처리한다")
    run.add_argument("event", nargs="?")
    run.add_argument("--all", action="store_true")
    run.add_argument("--decide", choices=["approve", "reject"])
    run.add_argument("--comment", default="")
    run.add_argument("--decided-by", default=None)
    run.add_argument("--decisions", help="이벤트별 결정을 담은 JSON 파일")

    approve = sub.add_parser("approve", help="승인 대기 실행을 승인하고 이어서 실행한다")
    approve.add_argument("target", help="run id 또는 event id")
    approve.add_argument("--comment", default="")
    approve.add_argument("--by", default="cli")

    reject = sub.add_parser("reject", help="승인 대기 실행을 거절한다")
    reject.add_argument("target", help="run id 또는 event id")
    reject.add_argument("--comment", default="")
    reject.add_argument("--by", default="cli")

    sub.add_parser("pending", help="승인 대기 중인 실행")
    sub.add_parser("brief", help="아침 요약 MORNING_BRIEF.md 를 다시 만들고 출력한다")
    sub.add_parser("report", help="실행 기록 표와 docs/TRACES.md 를 만든다")
    sub.add_parser("doctor", help="환경 점검")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = _settings(args)
    try:
        if args.command == "setup":
            return cmd_setup(settings, args)
        if args.command == "events":
            return cmd_events(settings, args)
        if args.command == "run":
            return cmd_run(settings, args)
        if args.command == "approve":
            return cmd_decide(settings, args, "approve")
        if args.command == "reject":
            return cmd_decide(settings, args, "reject")
        if args.command == "pending":
            return cmd_pending(settings, args)
        if args.command == "brief":
            return cmd_brief(settings, args)
        if args.command == "report":
            return cmd_report(settings, args)
        if args.command == "doctor":
            return cmd_doctor(settings, args)
    except (EventStreamError, FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
