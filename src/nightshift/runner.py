"""One event, end to end: gate → deep agent → specforge loop → human approval → effects."""

from __future__ import annotations

import json
import os
import shutil
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langgraph.types import Command

from .agent.build import AgentHandle, build_agent, build_prompt
from .brief import write_morning_brief
from .config import Settings
from .events import find_event, resolve_head
from .models import TERMINAL_STATUSES, Event, RunRecord, now_iso
from .profile import load_profile
from .runtime import RunRuntime, load_runtime
from .state import Ledger
from .triage import load_intents, triage

CLIP = 1800


def _clip(text: Any, limit: int = CLIP) -> str:
    text = text if isinstance(text, str) else json.dumps(text, ensure_ascii=False, default=str)
    return text if len(text) <= limit else text[:limit] + f"… (+{len(text) - limit} chars)"


def new_run_id(event: Event) -> str:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"run-{stamp}-{event.id.split('-')[-1]}"


def _create_runtime(settings: Settings, event: Event) -> RunRuntime:
    ledger = Ledger(settings.ledger_path)
    profile = load_profile(settings.profile_path)
    verdict = triage(event, settings.repo_path, ledger, load_intents(settings.intents_path), profile)
    run_id = new_run_id(event)
    run_dir = settings.runs_dir / run_id
    staging = run_dir / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    model_mode = "scripted" if settings.model in {"scripted", "replay", "offline"} else settings.model
    record = RunRecord(
        run_id=run_id,
        event_id=event.id,
        status="held",
        started_at=now_iso(),
        updated_at=now_iso(),
        thread_id=f"thread-{run_id}",
        model_mode=model_mode,
        triage=verdict,
    )
    runtime = RunRuntime(
        settings=settings,
        event=event,
        triage=verdict,
        record=record,
        ledger=ledger,
        run_dir=run_dir,
        staging_dir=staging,
        profile=profile,
    )
    user = profile.get("user", {}).get("name", "사용자")
    runtime.log("event", f"이벤트 수신: {event.type} / {event.repo} / 도착 {event.received_at} / {event.request[:100]}")
    runtime.log("profile", f"프로필 적용: {user} · {settings.profile_path.name}")
    if verdict.targeted:
        runtime.log("targeting", f"나에게 걸린 이벤트입니다 (근거: {verdict.targeted})")
    runtime.log("triage", f"{verdict.action} ({verdict.code}) — {verdict.reason}")
    return runtime


def _stage_attachments(runtime: RunRuntime) -> None:
    inbox = runtime.staging_dir / "inbox"
    for attachment in runtime.event.payload.get("attachments", []) or []:
        source = Path(attachment["path"])
        if not source.is_absolute():
            source = runtime.settings.project_root / source
        if not source.exists():
            runtime.log("staging", f"첨부 파일을 찾지 못했습니다: {source}")
            continue
        inbox.mkdir(parents=True, exist_ok=True)
        target = inbox / attachment.get("name", source.name)
        shutil.copyfile(source, target)
        runtime.artifact(f"attachment:{target.name}", target)
        runtime.log("staging", f"첨부 스테이징: {target.name}")


def _record_messages(runtime: RunRuntime, messages: list[BaseMessage]) -> None:
    for message in messages[runtime.message_count :]:
        if isinstance(message, HumanMessage):
            runtime.log("prompt", _clip(message.content, 700))
        elif isinstance(message, AIMessage):
            if message.tool_calls:
                for call in message.tool_calls:
                    runtime.log(
                        "tool_call",
                        f"{call['name']}({_clip(call.get('args', {}), 220)})",
                        tool=call["name"],
                        detail={"args": json.loads(json.dumps(call.get("args", {}), default=str))},
                    )
            elif message.content:
                runtime.log("model_message", _clip(message.content, 600))
        elif isinstance(message, ToolMessage):
            runtime.log(
                "tool_result",
                _clip(message.content, 600),
                tool=message.name or "",
                detail={"content": _clip(message.content)},
            )
    runtime.message_count = len(messages)


def _capture_interrupt(runtime: RunRuntime, interrupt: Any) -> None:
    actions: list[dict[str, Any]] = []
    for item in interrupt or []:
        value = getattr(item, "value", item) or {}
        for request in value.get("action_requests", []) if isinstance(value, dict) else []:
            actions.append(
                {
                    "name": request.get("name"),
                    "args": request.get("args", {}),
                    "description": request.get("description", ""),
                }
            )
    runtime.record.approval_actions = actions
    runtime.log(
        "interrupt",
        f"사람 승인 대기: {', '.join(action['name'] for action in actions)}",
        detail={"actions": actions},
    )


def _finalize(runtime: RunRuntime, *, fallback: str = "failed") -> None:
    if runtime.outcome in {"executed", "escalated", "held", "failed"}:
        runtime.record.status = runtime.outcome  # type: ignore[assignment]
    elif runtime.record.status in TERMINAL_STATUSES:
        pass  # 게이트가 이미 결론을 정했다 (조용한 시간·거절 이력 등)
    else:
        runtime.record.status = fallback  # type: ignore[assignment]
        if not runtime.record.outcome_summary:
            runtime.record.outcome_summary = "에이전트가 finish 로 결론을 남기지 않았습니다."
    runtime.sync()
    if runtime.record.question:
        question_path = runtime.run_dir / "question.md"
        question_path.write_text(f"# 확인이 필요한 질문\n\n{runtime.record.question}\n", encoding="utf-8")
        runtime.artifact("question", question_path)
    runtime.write_trace()
    runtime.ledger.remember(
        runtime.event.fingerprint,
        run_id=runtime.record.run_id,
        event_id=runtime.event.id,
        status=runtime.record.status,
    )
    runtime.ledger.add_run(
        {
            "run_id": runtime.record.run_id,
            "event_id": runtime.event.id,
            "status": runtime.record.status,
            "summary": runtime.record.outcome_summary,
            "started_at": runtime.record.started_at,
            "updated_at": runtime.record.updated_at,
        }
    )
    write_morning_brief(runtime.settings)


def _invoke(handle: AgentHandle, runtime: RunRuntime, payload: Any, callbacks: list[Any] | None = None) -> dict:
    limit = int(os.environ.get("NIGHTSHIFT_RECURSION_LIMIT", "80"))
    config: dict[str, Any] = {"configurable": {"thread_id": runtime.record.thread_id}, "recursion_limit": limit}
    if callbacks:
        config["callbacks"] = callbacks
    started = time.perf_counter()
    result = handle.agent.invoke(payload, config)
    runtime.log("phase", f"LangGraph 실행 {time.perf_counter() - started:.2f}s")
    return result


def handle_event(
    settings: Settings,
    event: Event,
    *,
    decide: str | None = None,
    comment: str = "",
    decided_by: str = "cli",
    callbacks: list[Any] | None = None,
) -> RunRuntime:
    settings.ensure_dirs()
    event = resolve_head(event, settings.repo_path)
    runtime = _create_runtime(settings, event)

    if runtime.triage.action == "silence":
        runtime.record.status = "silent"
        runtime.record.outcome_summary = runtime.triage.reason
        runtime.sync()
        runtime.write_trace()
        runtime.ledger.remember(
            event.fingerprint, run_id=runtime.record.run_id, event_id=event.id, status="silent"
        )
        runtime.ledger.add_run(
            {
                "run_id": runtime.record.run_id,
                "event_id": event.id,
                "status": "silent",
                "summary": runtime.record.outcome_summary,
                "started_at": runtime.record.started_at,
                "updated_at": runtime.record.updated_at,
            }
        )
        write_morning_brief(settings)
        return runtime

    _stage_attachments(runtime)
    runtime.sync()

    # 선호·이력으로 이미 결론이 난 보류는 모델을 부르지 않는다(무개입).
    if runtime.triage.code in {"quiet_hours", "previously_rejected"}:
        runtime.record.status = "held"
        runtime.record.outcome_summary = runtime.triage.reason
        runtime.record.question = {
            "quiet_hours": "조용한 시간(22:00–08:00)에 도착했습니다. 다음 근무 시간에 처리할까요, 지금 바로 진행할까요?",
            "previously_rejected": (
                "지난번 거절한 유형입니다. 거절 사유가 바뀌었다면 그 근거(예: RFC 번호, 바뀐 요구)를 알려 주세요. "
                "근거가 있으면 바로 스펙을 다시 준비합니다."
            ),
        }[runtime.triage.code]
        runtime.log("hold", f"모델 호출 없이 보류: {runtime.triage.code}")
        _finalize(runtime)
        return runtime

    handle = build_agent(runtime, settings)
    try:
        result = _invoke(handle, runtime, {"messages": [HumanMessage(content=build_prompt(runtime))]}, callbacks)
        _record_messages(runtime, result.get("messages", []))
        interrupt = result.get("__interrupt__")
        if interrupt:
            _capture_interrupt(runtime, interrupt)
            runtime.record.status = "awaiting_approval"
            runtime.sync()
            runtime.write_trace()
            runtime.ledger.remember(
                event.fingerprint,
                run_id=runtime.record.run_id,
                event_id=event.id,
                status="awaiting_approval",
            )
        else:
            _finalize(runtime)
    finally:
        handle.close()

    if runtime.record.status == "awaiting_approval":
        write_morning_brief(settings)
        if decide:
            return resume_run(settings, runtime.run_dir, decide, comment, decided_by, callbacks)
    return runtime


def resume_run(
    settings: Settings,
    run_dir: Path,
    decision: str,
    comment: str = "",
    decided_by: str = "cli",
    callbacks: list[Any] | None = None,
) -> RunRuntime:
    if decision not in {"approve", "reject"}:
        raise ValueError("decision 은 approve 또는 reject 입니다.")
    runtime = load_runtime(settings, run_dir)
    if runtime.record.status != "awaiting_approval":
        raise ValueError(f"{runtime.record.run_id} 는 승인 대기 상태가 아닙니다 (현재 {runtime.record.status}).")

    runtime.record.approval_decision = decision
    runtime.record.approval_comment = comment
    runtime.record.decided_by = decided_by
    runtime.record.decided_at = now_iso()
    runtime.log("decision", f"사람 결정: {decision} — {comment or '(사유 없음)'}")

    handle = build_agent(runtime, settings)
    try:
        decisions = [
            {"type": decision, **({"message": comment} if comment else {})}
            for _ in runtime.record.approval_actions
        ] or [{"type": decision}]
        result = _invoke(handle, runtime, Command(resume={"decisions": decisions}), callbacks)
        _record_messages(runtime, result.get("messages", []))
        interrupt = result.get("__interrupt__")
        if interrupt:
            _capture_interrupt(runtime, interrupt)
            runtime.record.status = "awaiting_approval"
            runtime.sync()
            runtime.write_trace()
            write_morning_brief(settings)
            return runtime
    finally:
        handle.close()

    if decision == "reject":
        runtime.record.status = "rejected"
        if runtime.triage.intent_key:
            runtime.ledger.learn_rejection(
                runtime.triage.intent_key,
                reason=comment or "사유 없음",
                run_id=runtime.record.run_id,
                event_id=runtime.event.id,
            )
            runtime.log(
                "memory",
                f"거절 이력을 기억: '{runtime.triage.matched_phrase or runtime.triage.intent_key}' 유형은 "
                "같은 이유가 바뀌기 전까지 다시 준비하지 않습니다.",
                detail={"intent_key": runtime.triage.intent_key, "reason": comment},
            )
        if not runtime.record.outcome_summary:
            runtime.record.outcome_summary = f"승인이 거절되어 반영하지 않았습니다: {comment or '사유 없음'}"
    else:
        _finalize(runtime)
        if runtime.record.status == "failed" and not runtime.outcome:
            runtime.record.outcome_summary = runtime.record.outcome_summary or "승인 후 실행이 끝나지 않았습니다."
    runtime.sync()
    runtime.write_trace()
    runtime.ledger.remember(
        runtime.event.fingerprint,
        run_id=runtime.record.run_id,
        event_id=runtime.event.id,
        status=runtime.record.status,
    )
    runtime.ledger.add_run(
        {
            "run_id": runtime.record.run_id,
            "event_id": runtime.event.id,
            "status": runtime.record.status,
            "summary": runtime.record.outcome_summary,
            "started_at": runtime.record.started_at,
            "updated_at": runtime.record.updated_at,
        }
    )
    write_morning_brief(settings)
    return runtime


def pending_runs(settings: Settings) -> list[RunRecord]:
    records: list[RunRecord] = []
    for run_json in sorted(settings.runs_dir.glob("*/run.json")):
        data = json.loads(run_json.read_text(encoding="utf-8"))
        record = RunRecord.from_dict(data["record"])
        if record.status == "awaiting_approval":
            records.append(record)
    return records


def resolve_run_dir(settings: Settings, identifier: str) -> Path:
    """Accept a run id, or an event id whose latest run is pending approval."""
    if identifier.startswith("run-"):
        candidate = settings.runs_dir / identifier
        if candidate.exists():
            return candidate
        raise FileNotFoundError(f"실행 기록이 없습니다: {identifier}")
    candidates = [record for record in pending_runs(settings) if record.event_id == identifier]
    if not candidates:
        raise FileNotFoundError(f"{identifier} 에 대해 승인 대기 중인 실행이 없습니다.")
    latest = candidates[-1]
    return settings.runs_dir / latest.run_id


def run_event_by_id(
    settings: Settings,
    event_id: str,
    *,
    decide: str | None = None,
    comment: str = "",
    decided_by: str = "cli",
) -> RunRuntime:
    event = find_event(settings.events_path, event_id)
    return handle_event(settings, event, decide=decide, comment=comment, decided_by=decided_by)
