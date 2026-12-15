"""Assemble the deep agent: tools, sandbox backend, approval interrupts, checkpointer."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from langgraph.checkpoint.sqlite import SqliteSaver

from ..config import Settings
from ..runtime import RunRuntime
from ..tools import GATED_TOOLS, build_tools
from .model import build_model

SYSTEM_PROMPT = """당신은 'nightshift' 입니다. 개발자의 저장소 이벤트를 대신 처리하는 개인 에이전트입니다.
SpecForge(스펙 검증)와 Agent Hub(칸반·작업지시서)를 도구로 사용합니다.

지켜야 할 규칙:
1. 쓰기 전에 읽습니다. 모든 주장에는 저장소의 `path:line` 근거를 붙입니다. 근거가 없으면 가정으로 표시합니다.
2. 스펙은 draft_spec 으로 쓰고 verify_spec 으로 검사합니다. PASS 가 나올 때까지 고쳐서 다시 검사하며,
   검증 예산은 3회입니다. FAIL 을 숨기고 넘어가지 않습니다.
3. lock 파일, requirements, .env 같은 보호 파일은 직접 수정하지 않습니다. 도구로 재생성하는 경로만 제안합니다.
4. apply_spec, publish_card, prepare_pull_request 는 바깥 세계를 바꾸는 도구입니다. 반드시 사람 승인을 받습니다.
   승인이 거절되면 아무것도 바꾸지 않고 그 사실을 finish 로 보고합니다.
5. 요청이 불명확하면 추측으로 범위를 넓히지 않습니다. finish(outcome="held") 로 질문 하나를 남깁니다.
6. 실행이 끝나면 반드시 finish 를 호출해 outcome(executed|escalated|held|failed)과 요약을 남깁니다.

한국어로 짧게 판단하고, 스펙·작업지시서 본문은 한국어로 씁니다. 명령·경로·식별자는 원문 그대로 둡니다."""


@dataclass
class AgentHandle:
    agent: object
    connection: sqlite3.Connection

    def close(self) -> None:
        try:
            self.connection.close()
        except sqlite3.Error:
            pass


def build_agent(runtime: RunRuntime, settings: Settings) -> AgentHandle:
    runtime.staging_dir.mkdir(parents=True, exist_ok=True)
    settings.state_dir.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(settings.checkpoints_path), check_same_thread=False)
    agent = create_deep_agent(
        model=build_model(settings, runtime),
        tools=build_tools(runtime),
        system_prompt=SYSTEM_PROMPT,
        backend=FilesystemBackend(root_dir=str(runtime.staging_dir), virtual_mode=True),
        interrupt_on=GATED_TOOLS,
        checkpointer=SqliteSaver(connection),
        name="nightshift",
    )
    return AgentHandle(agent=agent, connection=connection)


def build_prompt(runtime: RunRuntime) -> str:
    event = runtime.event
    triage = runtime.triage
    lines = [
        f"이벤트 `{event.id}` ({event.type}) 가 도착했습니다.",
        f"- 저장소: {event.repo} (대상 경로: {runtime.settings.repo_path})",
        f"- 보낸 사람: {event.actor or '알 수 없음'}",
        f"- 나에게 걸린 경위: {triage.targeted or '본인 타겟팅 필터 꺼짐'}",
        f"- 요청: {event.request or '(요청 본문 없음)'}",
    ]
    if event.payload:
        payload = {key: value for key, value in event.payload.items() if key != "draft_spec"}
        lines.append(f"- payload: {payload}")
    if event.payload.get("draft_spec"):
        lines.append("- 첨부 스펙 초안은 staging 의 inbox/ 아래에 있습니다.")
    lines.append(f"- 무개입 게이트 판단: {triage.action} ({triage.code}) — {triage.reason}")
    lines.append(f"- 위험도: {triage.risk}")
    lines.append("")
    lines.append(
        "지금 할 일: 저장소를 읽고 근거를 모은 뒤, 이 요청을 실행 가능한 스펙으로 만들고 specforge 로 검증하세요. "
        "바깥 반영이 필요하면 승인 도구를 호출하고, 마지막에 finish 로 결론을 남기세요."
    )
    return "\n".join(lines)
