"""Which model answers the tool calls.

`scripted` (the default) replays the deterministic policy so the whole pipeline — including
specforge verification, LangGraph tool loops and human-in-the-loop interrupts — runs with no API
key. Any `provider:model` string is handed to LangChain's `init_chat_model`, which turns the
same run into a real LLM run without touching the rest of the code.
"""

from __future__ import annotations

import uuid
from typing import Any, Sequence

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from ..config import Settings
from ..runtime import RunRuntime
from .policy import ScriptedPolicy


class ScriptedChatModel(BaseChatModel):
    """A chat model whose answers come from `ScriptedPolicy` instead of a network call."""

    policy: Any = None
    model_name: str = "scripted-policy-v1"

    @property
    def _llm_type(self) -> str:
        return "nightshift-scripted"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "ScriptedChatModel":  # noqa: ARG002
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: Sequence[str] | None = None,  # noqa: ARG002
        run_manager: Any = None,  # noqa: ARG002
        **kwargs: Any,  # noqa: ARG002
    ) -> ChatResult:
        action = self.policy.next_action(messages)
        calls = []
        for index, call in enumerate(action.get("calls", [])):
            calls.append(
                {
                    "name": call["name"],
                    "args": call.get("args", {}),
                    "id": f"call_{uuid.uuid4().hex[:10]}",
                    "type": "tool_call",
                }
            )
        message = AIMessage(content=action.get("text", ""), tool_calls=calls)
        return ChatResult(generations=[ChatGeneration(message=message)])


def build_model(settings: Settings, runtime: RunRuntime) -> BaseChatModel:
    if settings.model in {"scripted", "replay", "offline"}:
        return ScriptedChatModel(policy=ScriptedPolicy(runtime.event, runtime.triage))
    try:
        from langchain.chat_models import init_chat_model
    except ImportError as exc:  # pragma: no cover - langchain ships init_chat_model
        raise RuntimeError("langchain 의 init_chat_model 을 불러오지 못했습니다.") from exc
    try:
        return init_chat_model(settings.model, temperature=0)
    except Exception as exc:  # noqa: BLE001 - surfaced with a stable message
        raise RuntimeError(
            f"모델 '{settings.model}' 을 초기화하지 못했습니다: {exc}\n"
            "NIGHTSHIFT_MODEL=scripted 로 시뮬레이션 모드에서 실행하거나, "
            "해당 공급자 패키지(langchain-anthropic, langchain-openai)와 API 키를 준비하세요."
        ) from exc
