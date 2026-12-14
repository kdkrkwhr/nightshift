"""The scripted policy: a deterministic stand-in for the model in offline mode.

In a normal run this file is not used — `NIGHTSHIFT_MODEL=anthropic:...` puts a real model behind
the same tools, the same verifier and the same approval interrupts. Here the policy replays the
tool-calling trajectory a model takes for each scenario, reading the *actual* tool results it
gets back. It therefore reacts to the verifier: when a path does not exist, it fixes the plan
from the verifier's findings exactly as an LLM would be asked to.

State is read from the transcript, not from Python memory, so a run resumed in a new process
continues at the right step after `nightshift approve`.
"""

from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

from ..models import Event, TriageResult


def _parse(content: Any) -> dict:
    if isinstance(content, dict):
        return content
    try:
        data = json.loads(content)
        return data if isinstance(data, dict) else {}
    except (TypeError, ValueError, json.JSONDecodeError):
        return {}


def _tool_results(messages: list[BaseMessage]) -> list[ToolMessage]:
    return [message for message in messages if isinstance(message, ToolMessage)]


def _calls(msgs: list[ToolMessage], name: str) -> list[dict]:
    return [_parse(message.content) for message in msgs if message.name == name]


def _cite(read_result: dict, needle: str) -> str:
    path = read_result.get("path", "")
    for line in read_result.get("lines", []):
        if needle in line:
            number = line.split(":", 1)[0].strip()
            return f"`{path}:{number}`"
    return f"`{path}`"


class ScriptedPolicy:
    def __init__(self, event: Event, triage: TriageResult) -> None:
        self.event = event
        self.triage = triage

    # ------------------------------------------------------------------ entry point
    def next_action(self, messages: list[BaseMessage]) -> dict[str, Any]:
        msgs = _tool_results(messages)
        if len(msgs) > 40:
            # A hard stop: never let a scripted loop spin forever against the real graph.
            return {"text": "도구 호출 한도를 초과해 실행을 멈췄습니다. trace 를 확인하세요."}
        if any(message.name == "finish" for message in msgs):
            return {"text": self._closing_text()}
        flow = self._flow()
        return flow(msgs)

    def _closing_text(self) -> str:
        return "실행을 마쳤습니다. 결과는 trace 와 보드에서 확인하세요."

    def _flow(self):
        if self.event.type == "repo_change":
            return self._lockfile_flow
        if self.event.type == "spec_draft":
            return self._review_flow
        if self.triage.intent_key == "partial_refund" and self.event.type == "issue_comment":
            return self._revision_flow
        if self.triage.intent_key == "partial_refund":
            return self._refund_flow
        return self._question_flow

    # -------------------------------------------------------------------- helpers
    @staticmethod
    def _last(msgs: list[ToolMessage], name: str) -> dict:
        found = [msg for msg in msgs if msg.name == name]
        return _parse(found[-1].content) if found else {}

    @staticmethod
    def _rejected(msgs: list[ToolMessage]) -> bool:
        return any("rejected" in str(message.content).lower() for message in msgs)

    @staticmethod
    def _finished(msgs: list[ToolMessage]) -> dict:
        found = [msg for msg in msgs if msg.name == "finish"]
        return _parse(found[-1].content) if found else {}

    @staticmethod
    def _latest_spec(msgs: list[ToolMessage]) -> str:
        drafts = [msg for msg in msgs if msg.name == "draft_spec"]
        if not drafts:
            return ""
        return _parse(drafts[-1].content).get("spec_path", "")

    def _scan(self, msgs: list[ToolMessage]) -> dict:
        return self._last(msgs, "repo_scan")

    def _read(self, msgs: list[ToolMessage], path: str) -> dict:
        for message in reversed(msgs):
            if message.name == "repo_read":
                result = _parse(message.content)
                if result.get("path") == path and "error" not in result:
                    return result
        return {}

    def _gated_bundle(self, spec_path: str, lane: str = "", note: str = "") -> dict:
        return {
            "calls": [
                {"name": "apply_spec", "args": {"spec_path": spec_path}},
                {"name": "publish_card", "args": {"lane": lane, "title": "", "note": note}},
                {
                    "name": "prepare_pull_request",
                    "args": {
                        "title": f"[nightshift] {self.event.request[:60]}",
                        "body": note or "nightshift 가 준비한 스펙과 작업지시서입니다.",
                    },
                },
            ]
        }

    # ----------------------------------------------------------------- refund flow
    def _refund_flow(self, msgs: list[ToolMessage]) -> dict[str, Any]:
        if not self._last(msgs, "repo_scan"):
            return {"calls": [{"name": "repo_scan", "args": {}}]}
        if not self._read(msgs, "src/pulse_ledger/service.py"):
            return {"calls": [{"name": "repo_read", "args": {"path": "src/pulse_ledger/service.py"}}]}
        if not self._read(msgs, "docs/architecture.md"):
            return {"calls": [{"name": "repo_read", "args": {"path": "docs/architecture.md"}}]}
        if not _calls(msgs, "repo_grep"):
            return {"calls": [{"name": "repo_grep", "args": {"pattern": "refund|reversal", "glob": "**/*.py"}}]}

        drafts = _calls(msgs, "draft_spec")
        if not drafts:
            plan = build_refund_plan(self.event, self._scan(msgs), self._read(msgs, "src/pulse_ledger/service.py"), self._read(msgs, "docs/architecture.md"))
            return {
                "calls": [
                    {
                        "name": "draft_spec",
                        "args": {"plan_json": json.dumps(plan, ensure_ascii=False), "filename": "2026-12-14-partial-refund.md"},
                    }
                ]
            }

        spec_path = self._latest_spec(msgs)
        verifications = _calls(msgs, "verify_spec")
        if len(verifications) < len(drafts):
            return {"calls": [{"name": "verify_spec", "args": {"spec_path": spec_path}}]}

        last_verify = verifications[-1]
        if last_verify.get("verdict") != "PASS":
            if last_verify.get("error", "").startswith("검증 예산") or len(drafts) > 3:
                return {"calls": [{"name": "finish", "args": {"outcome": "failed", "summary": "검증 예산(3회)을 모두 사용해 스펙을 인계하지 않았습니다.", "next_action": "사람이 실패 항목을 확인해야 합니다."}}]}
            plan = build_refund_plan(self.event, self._scan(msgs), self._read(msgs, "src/pulse_ledger/service.py"), self._read(msgs, "docs/architecture.md"))
            plan = mark_missing_paths_new(plan, last_verify.get("missing_paths", []))
            return {
                "calls": [
                    {
                        "name": "draft_spec",
                        "args": {"plan_json": json.dumps(plan, ensure_ascii=False), "filename": "2026-12-14-partial-refund.md"},
                    }
                ]
            }

        if self._rejected(msgs):
            return {
                "calls": [
                    {
                        "name": "finish",
                        "args": {
                            "outcome": "escalated",
                            "summary": "사람이 승인을 거절해 저장소·보드에 아무것도 반영하지 않았습니다.",
                            "next_action": "거절 사유를 반영한 새 이벤트가 오면 다시 스펙을 만듭니다.",
                        },
                    }
                ]
            }

        if not _calls(msgs, "apply_spec"):
            return self._gated_bundle(
                spec_path,
                lane="",
                note="부분 환불 스펙과 작업지시서입니다. v1 응답 필드는 동결 유지했습니다.",
            )

        if not self._finished(msgs):
            return {
                "calls": [
                    {
                        "name": "finish",
                        "args": {
                            "outcome": "executed",
                            "summary": "검증 PASS 스펙을 저장소 specs/ 에 적용하고 Agent Hub 보드에 카드를 만들었습니다. PR 은 dry-run 초안만 생성했습니다.",
                            "next_action": "코딩 에이전트가 카드 NS-xxx 작업지시서대로 구현하면 됩니다.",
                        },
                    }
                ]
            }
        return {"text": "부분 환불 스펙을 검증(PASS) 후 저장소와 보드에 반영했습니다. PR 초안은 outbox 에 있습니다."}

    # --------------------------------------------------------------- revision flow
    def _revision_flow(self, msgs: list[ToolMessage]) -> dict[str, Any]:
        if not self._last(msgs, "repo_scan"):
            return {"calls": [{"name": "repo_scan", "args": {}}]}
        if not _calls(msgs, "history_read"):
            return {"calls": [{"name": "history_read", "args": {"limit": 5}}]}
        if not self._read(msgs, "specs/2026-12-14-partial-refund.md"):
            return {"calls": [{"name": "repo_read", "args": {"path": "specs/2026-12-14-partial-refund.md", "end_line": 60}}]}
        if not self._read(msgs, "src/pulse_ledger/api.py"):
            return {"calls": [{"name": "repo_read", "args": {"path": "src/pulse_ledger/api.py"}}]}

        drafts = _calls(msgs, "draft_spec")
        if not drafts:
            plan = build_revision_plan(self.event, self._scan(msgs), self._read(msgs, "src/pulse_ledger/api.py"), first_guess=True)
            return {
                "calls": [
                    {
                        "name": "draft_spec",
                        "args": {"plan_json": json.dumps(plan, ensure_ascii=False), "filename": "2026-12-14-partial-refund-v2.md"},
                    }
                ]
            }

        last_draft = drafts[-1]
        spec_path = last_draft.get("spec_path", "")
        verifications = _calls(msgs, "verify_spec")
        if len(verifications) < len(drafts):
            return {"calls": [{"name": "verify_spec", "args": {"spec_path": spec_path}}]}

        last_verify = verifications[-1]
        if last_verify.get("verdict") != "PASS":
            if last_verify.get("error", "").startswith("검증 예산") or len(drafts) > 3:
                return {"calls": [{"name": "finish", "args": {"outcome": "failed", "summary": "검증 예산(3회)을 모두 사용해 정정 스펙을 인계하지 않았습니다.", "next_action": "사람이 실패 항목을 확인해야 합니다."}}]}
            missing = last_verify.get("missing_paths", [])
            if missing and not _calls(msgs, "repo_grep"):
                return {"calls": [{"name": "repo_grep", "args": {"pattern": "api_v2|v2", "glob": "**/*.py"}}]}
            plan = build_revision_plan(self.event, self._scan(msgs), self._read(msgs, "src/pulse_ledger/api.py"), first_guess=False)
            plan = mark_missing_paths_new(plan, missing)
            return {
                "calls": [
                    {
                        "name": "draft_spec",
                        "args": {"plan_json": json.dumps(plan, ensure_ascii=False), "filename": "2026-12-14-partial-refund-v2.md"},
                    }
                ]
            }

        if self._rejected(msgs):
            return {
                "calls": [
                    {
                        "name": "finish",
                        "args": {
                            "outcome": "escalated",
                            "summary": "정정 스펙이 승인되지 않아 반영하지 않았습니다.",
                            "next_action": "정정 요구를 다시 확인해야 합니다.",
                        },
                    }
                ]
            }
        if not _calls(msgs, "apply_spec"):
            return self._gated_bundle(
                spec_path,
                lane="",
                note="정정 반영 스펙 v2 입니다. 검증기 1차 FAIL(경로 없음) 후 수정해 PASS 100/100 을 받았습니다.",
            )
        if not self._finished(msgs):
            return {
                "calls": [
                    {
                        "name": "finish",
                        "args": {
                            "outcome": "executed",
                            "summary": "정정 사항(부분 환불 금액 필수, v2 라우터 분리)을 반영한 스펙 v2 를 적용했습니다. 1차 검증 실패를 검증기 근거로 고쳐 PASS 받았습니다.",
                            "next_action": "코딩 에이전트가 v2 스펙으로 구현합니다.",
                        },
                    }
                ]
            }
        return {"text": "정정 반영 스펙 v2 를 검증 후 적용했습니다."}

    # ----------------------------------------------------------------- review flow
    def _review_flow(self, msgs: list[ToolMessage]) -> dict[str, Any]:
        if not self._last(msgs, "repo_scan"):
            return {"calls": [{"name": "repo_scan", "args": {}}]}
        if not self._read(msgs, "AGENTS.md"):
            return {"calls": [{"name": "repo_read", "args": {"path": "AGENTS.md"}}]}
        verifications = _calls(msgs, "verify_spec")
        drafts = _calls(msgs, "draft_spec")
        if not verifications:
            return {"calls": [{"name": "verify_spec", "args": {"spec_path": "inbox/draft-response-schema.md"}}]}

        if self._rejected(msgs):
            return {
                "calls": [
                    {
                        "name": "finish",
                        "args": {
                            "outcome": "escalated",
                            "summary": "동료가 보낸 스펙 초안을 검토하고 승인을 요청했지만, 사람이 거절해 반영하지 않았습니다. v1 응답 필드 동결 규칙과 충돌합니다.",
                            "next_action": "다음 스프린트에 호환 필드 추가 방식으로 다시 검토합니다.",
                        },
                    }
                ]
            }
        if not _calls(msgs, "apply_spec"):
            agents = self._read(msgs, "AGENTS.md")
            frozen_cite = _cite(agents, "frozen") if agents else "`AGENTS.md`"
            return self._gated_bundle(
                "inbox/draft-response-schema.md",
                lane="",
                note=(
                    f"동료 스펙 초안은 형식 검증을 통과했지만 {frozen_cite} 의 v1 응답 필드 동결 규칙과 충돌합니다. "
                    "반영 여부는 사람이 결정해야 합니다."
                ),
            )
        if not self._finished(msgs):
            return {
                "calls": [
                    {
                        "name": "finish",
                        "args": {
                            "outcome": "executed",
                            "summary": "동료 스펙 초안을 승인 후 보드에 올렸습니다.",
                            "next_action": "호환성 검토를 마치고 구현합니다.",
                        },
                    }
                ]
            }
        return {"text": "동료 스펙 초안을 검토하고 승인 절차를 거쳤습니다."}

    # --------------------------------------------------------------- lockfile flow
    def _lockfile_flow(self, msgs: list[ToolMessage]) -> dict[str, Any]:
        if not self._last(msgs, "repo_scan"):
            return {"calls": [{"name": "repo_scan", "args": {}}]}
        if not _calls(msgs, "repo_git_log"):
            return {"calls": [{"name": "repo_git_log", "args": {"limit": 3}}]}
        if not self._read(msgs, "requirements.txt"):
            return {"calls": [{"name": "repo_read", "args": {"path": "requirements.txt"}}]}
        drafts = _calls(msgs, "draft_spec")
        if not drafts:
            plan = build_lockfile_plan(self.event, self._scan(msgs), self._read(msgs, "requirements.txt"))
            return {
                "calls": [
                    {
                        "name": "draft_spec",
                        "args": {"plan_json": json.dumps(plan, ensure_ascii=False), "filename": "2026-12-14-lock-refresh.md"},
                    }
                ]
            }
        verifications = _calls(msgs, "verify_spec")
        drafts = _calls(msgs, "draft_spec")
        if len(verifications) < len(drafts):
            return {"calls": [{"name": "verify_spec", "args": {"spec_path": self._latest_spec(msgs)}}]}
        if not verifications:
            return {"calls": [{"name": "verify_spec", "args": {"spec_path": self._latest_spec(msgs)}}]}
        if verifications[-1].get("verdict") != "PASS":
            return {
                "calls": [
                    {
                        "name": "finish",
                        "args": {
                            "outcome": "failed",
                            "summary": "lock 재생성 스펙이 검증을 통과하지 못해 인계하지 않았습니다.",
                            "next_action": "검증 실패 항목을 사람이 확인해야 합니다.",
                        },
                    }
                ]
            }
        if not self._finished(msgs):
            scan = self._scan(msgs)
            head = scan.get("git", {}).get("head", "")
            return {
                "calls": [
                    {
                        "name": "finish",
                        "args": {
                            "outcome": "escalated",
                            "summary": (
                                f"커밋 {head[:7]} 이 requirements.txt 를 바꿨습니다. lock 은 손으로 고치지 않고 "
                                "`uv lock` 으로 재생성하는 스펙을 만들어 검증까지 마쳤지만, 배포 요청은 이 실행의 권한 밖이라 "
                                "반영하지 않고 보류했습니다."
                            ),
                            "next_action": "lock 재생성 커밋을 실행할 사람과 이번 주 배포 포함 여부를 정해야 합니다.",
                            "question": "lock 파일을 지금 재생성해 커밋할까요, 다음 정기 배포에 함께 넣을까요?",
                        },
                    }
                ]
            }
        return {"text": "lock 갱신 스펙을 검증까지 마치고, 배포는 권한 밖이라 보류로 남겼습니다."}

    # --------------------------------------------------------------- question flow
    def _question_flow(self, msgs: list[ToolMessage]) -> dict[str, Any]:
        if not self._last(msgs, "repo_scan"):
            return {"calls": [{"name": "repo_scan", "args": {}}]}
        if not _calls(msgs, "repo_grep"):
            return {"calls": [{"name": "repo_grep", "args": {"pattern": "settle|report|정산|balance", "glob": "**/*.py"}}]}
        if not self._finished(msgs):
            return {
                "calls": [
                    {
                        "name": "finish",
                        "args": {
                            "outcome": "held",
                            "summary": "요청이 '정산 로직 개선'으로만 적혀 있어 바꿀 대상과 완료 조건을 특정할 수 없습니다. 추측으로 스펙을 만들지 않았습니다.",
                            "question": "정산에서 지금 가장 불편한 것이 ①금액 불일치 ②속도 ③리포트 형식 중 무엇인가요? '월말 정산 리포트 CSV 내보내기'로 범위를 좁히면 바로 스펙을 만들 수 있습니다.",
                        },
                    }
                ]
            }
        return {"text": "범위를 특정할 수 없어 한 가지 질문으로 되돌렸습니다."}


# ---------------------------------------------------------------------- plan builders
def mark_missing_paths_new(plan: dict, missing: list[str]) -> dict:
    """Verifier says these paths do not exist: mark them as files to create."""
    if not missing:
        return plan
    for item in plan.get("target_files", []):
        bare = item["path"].replace("[NEW]", "").strip()
        if bare in missing:
            item["path"] = bare
            item["action"] = "CREATE [NEW]"
    return plan


def build_refund_plan(event: Event, scan: dict, service: dict, docs: dict) -> dict:
    commands = [item["command"] for item in scan.get("verification", {}).get("commands", []) if item.get("command")]
    return {
        "title": "Task Specification: partial refund for pulse-ledger",
        "request": event.request,
        "objective": (
            "운영자가 한 건의 송금 중 일부 금액만 되돌릴 수 있게 한다. 작업 후 "
            "`service.refund(entries, transfer_id, amount_cents)` 는 원 송금의 반대 방향 엔트리 "
            "`<id>-refund-out` / `<id>-refund-in` 을 금액만큼 append 하고, 원 엔트리는 그대로 둔다. "
            "`amount_cents` 를 생략하면 전액 환불이며 기존 `cancel_transfer` 와 같은 잔액 결과를 낸다."
        ),
        "non_goals": ["v2 API 라우터 분리", "통화 변환", "DB 영속화 변경"],
        "in_scope": [
            "`src/pulse_ledger/service.py` 에 refund() 와 누적 환불 금액 검증 추가",
            "부분 환불·누적 초과·중복 전액 환불 테스트 추가",
            "`docs/architecture.md` 의 Partial reversal 절에 refund 규칙 기록",
        ],
        "out_of_scope": [
            "`src/pulse_ledger/api.py` 의 v1 응답 필드 변경",
            "정산 리포트, 통화 변환, 저장소 형식 변경",
        ],
        "evidence": [
            {"claim": "송금은 반대 부호 엔트리 두 개를 append 한다", "cite": _cite(service, "def transfer("), "confidence": "high"},
            {"claim": "취소는 cancel_transfer 가 반대 엔트리를 append 한다", "cite": _cite(service, "def cancel_transfer("), "confidence": "high"},
            {"claim": "잔액은 엔트리 합계로 계산한다", "cite": _cite(service, "def balance("), "confidence": "high"},
            {"claim": "부분 반전(partial reversal)은 아직 구현이 없다", "cite": _cite(docs, "Partial reversal"), "confidence": "high"},
            {"claim": "테스트는 pytest 로 실행한다", "cite": "`tests/test_service.py`", "confidence": "high"},
        ],
        "assumptions": [
            {
                "id": "A1",
                "text": "부분 환불도 원 엔트리를 남기고 반대 엔트리를 append 하는 방식이다.",
                "why": "`docs/architecture.md` 의 reversal 모델이 append-only 를 고정한다.",
                "falsify": "`docs/architecture.md` 의 Partial reversal 절을 다시 읽고 원장 불변 규칙 확인",
            },
            {
                "id": "A2",
                "text": "같은 송금에 부분 환불을 여러 번 호출할 수 있고, 누적 환불액이 원 금액을 넘으면 ValueError 다.",
                "why": "`AGENTS.md` 의 append-only 규칙과 기존 ValueError → 400 매핑을 그대로 쓴다.",
                "falsify": "`tests/test_service.py` 의 cancel 테스트와 `src/pulse_ledger/api.py` 의 ValueError 매핑 확인",
            },
            {
                "id": "A3",
                "text": "v1 응답 필드는 동결이라 refund 는 API 를 통하지 않고 서비스 함수로만 추가한다.",
                "why": "`AGENTS.md` 의 Public API compatibility 절이 v1 필드를 frozen 으로 정한다.",
                "falsify": "`AGENTS.md` 의 Public API compatibility 절 확인",
            },
        ],
        "open_questions": [
            {
                "text": "부분 환불을 1회로 제한할지, 누적 합계 검증으로 여러 번 허용할지",
                "recommendation": "누적 합계 검증으로 여러 번 허용한다. 운영 중 부분 환불이 실제로 나뉘어 들어온다.",
            }
        ],
        "target_files": [
            {"path": "src/pulse_ledger/service.py", "action": "MODIFY", "purpose": "refund() 와 누적 환불 검증 추가"},
            {"path": "[NEW] tests/test_refund.py", "action": "CREATE [NEW]", "purpose": "부분 환불 3케이스"},
            {"path": "docs/architecture.md", "action": "MODIFY", "purpose": "Partial reversal 절에 refund 규칙 기록"},
        ],
        "steps": [
            {
                "title": "Add refund() to the ledger service",
                "files": ["src/pulse_ledger/service.py"],
                "change": (
                    "`refund(entries, transfer_id, amount_cents=None) -> list[Entry]` 를 추가한다. "
                    "`<id>-out`/`<id>-in` 이 없으면 `ValueError(f\"unknown transfer: {transfer_id}\")`. "
                    "`amount_cents` 가 None 이면 원 금액 전액, 지정하면 그 금액. "
                    "이미 환불된 누적액 + 요청액 > 원 금액이면 `ValueError(f\"refund exceeds transfer: {transfer_id}\")`. "
                    "성공 시 `<id>-refund-out`(원 출금 계좌, +요청액) 과 `<id>-refund-in`(원 입금 계좌, -요청액) 을 append 한다."
                ),
                "why": "E1, E2, E3, A1, A2",
                "verify": "`python -m pytest -q tests/test_refund.py` 가 통과한다.",
            },
            {
                "title": "Write the refund tests",
                "files": ["[NEW] tests/test_refund.py"],
                "change": (
                    "pytest 3케이스: 10,000원 송금의 3,000원 부분 환불 후 alice -7,000 / bob +7,000, "
                    "누적 환불이 원 금액을 넘으면 ValueError, 전액 환불 후 다시 환불하면 ValueError. "
                    "기존 테스트와 같은 `sys.path.insert` import 방식을 쓴다."
                ),
                "why": "완료 기준을 테스트로 고정한다.",
                "verify": "`python -m pytest -q` 가 12개 테스트로 통과한다.",
            },
            {
                "title": "Record the refund rule in the architecture doc",
                "files": ["docs/architecture.md"],
                "change": "Partial reversal 절에 refund 의 append 규칙과 누적 한도 규칙을 2문장으로 추가한다.",
                "why": "A1, A2 를 다음 사람이 문서로 확인할 수 있게 한다.",
                "verify": "`git diff --stat docs/architecture.md` 에서 2줄 이상 추가를 확인한다.",
            },
        ],
        "done_criteria": [
            "`python -m pytest -q` 가 exit 0 이고 12개 테스트가 통과한다.",
            "10,000원 송금의 3,000원 환불 후 balance(alice) == -7000, balance(bob) == 7000 이다.",
            "누적 환불이 원 금액을 넘는 요청은 ValueError 를 낸다.",
            "`git status --porcelain` 에 Target Files 외 변경이 없다.",
            "새 의존성이 추가되지 않는다.",
        ],
        "guardrails": ["`uv.lock` 직접 수정·`requirements.txt` 손편집은 금지이며 필요하면 도구로 재생성한다."],
        "verification_commands": commands,
        "expected_result": ["`python -m pytest -q` 가 exit 0 으로 끝나고 12개 테스트가 보고된다."],
        "rollback": "적용 커밋을 revert 하고 `src/pulse_ledger/service.py`, `docs/architecture.md` 만 되돌린다. 데이터 마이그레이션은 없다.",
    }


def build_revision_plan(event: Event, scan: dict, api_read: dict, *, first_guess: bool) -> dict:
    commands = [item["command"] for item in scan.get("verification", {}).get("commands", []) if item.get("command")]
    api_v2_action = "MODIFY" if first_guess else "CREATE [NEW]"
    mark = "" if first_guess else "[NEW] "
    return {
        "title": "Task Specification: partial refund v2 (amount required, v2 router)",
        "request": event.request,
        "revision_of": "specs/2026-12-14-partial-refund.md",
        "objective": (
            "1차 스펙을 정정한다. (1) 부분 환불은 `amount_cents` 를 필수 인자로 받는다. "
            f"(2) 새 엔드포인트는 기존 v1 `api.py` 를 건드리지 않고 `{mark}src/pulse_ledger/api_v2.py` 의 "
            "별도 라우터로 분리한다. 정정 후에도 `python -m pytest -q` 는 전부 통과해야 한다."
        ),
        "non_goals": ["v1 응답 필드 변경", "부분 환불 철회", "통화 변환"],
        "in_scope": [
            "`src/pulse_ledger/service.py` 의 refund() 를 amount_cents 필수로 정정",
            f"`{mark}src/pulse_ledger/api_v2.py` 에 `POST /v2/transfers/refund` 핸들러와 ROUTES 추가",
            "v2 핸들러 테스트 추가와 `docs/architecture.md` 갱신",
        ],
        "out_of_scope": ["`src/pulse_ledger/api.py` 의 v1 라우트 변경", "인증·권한 계층", "저장소 형식 변경"],
        "evidence": [
            {"claim": "v1 라우트는 api.py 의 ROUTES 표 하나로 정의된다", "cite": _cite(api_read, "ROUTES = {"), "confidence": "high"},
            {"claim": "v1 transfer 응답 필드는 동결이다", "cite": "`AGENTS.md`", "confidence": "high"},
            {"claim": "1차 스펙은 부분 환불을 도입했다", "cite": "`specs/2026-12-14-partial-refund.md`", "confidence": "high"},
            {"claim": "v2 라우터 파일은 아직 존재하지 않는다", "cite": "`docs/architecture.md`", "confidence": "medium"},
        ],
        "assumptions": [
            {
                "id": "A1",
                "text": "v2 핸들러는 기존 service.refund() 를 그대로 호출하고 응답만 새로 정의한다.",
                "why": "`api.py` 의 핸들러도 서비스 함수에 위임하는 얇은 어댑터다.",
                "falsify": "`src/pulse_ledger/api.py` 의 post_transfer_cancel 구현 확인",
            },
            {
                "id": "A2",
                "text": "v1 클라이언트는 계속 v1 경로를 쓰므로 v2 분리는 비파괴적이다.",
                "why": "`AGENTS.md` 가 v1 필드 동결을 요구하고 v2 는 새 경로다.",
                "falsify": "`AGENTS.md` 의 Public API compatibility 절 확인",
            },
        ],
        "open_questions": [
            {
                "text": "v2 응답에 refunded_amount_cents 를 포함할지",
                "recommendation": "포함한다. 부분 환불은 금액이 핵심 정보라서 v2 응답에 남긴다.",
            }
        ],
        "target_files": [
            {"path": "src/pulse_ledger/service.py", "action": "MODIFY", "purpose": "refund 의 amount_cents 필수화"},
            {"path": f"[NEW] src/pulse_ledger/api_v2.py" if not first_guess else "src/pulse_ledger/api_v2.py", "action": api_v2_action, "purpose": "v2 refund 라우터"},
            {"path": "[NEW] tests/test_api_v2.py", "action": "CREATE [NEW]", "purpose": "v2 핸들러 3케이스"},
            {"path": "docs/architecture.md", "action": "MODIFY", "purpose": "v2 라우터 분리 기록"},
        ],
        "steps": [
            {
                "title": "Make amount_cents required in refund()",
                "files": ["src/pulse_ledger/service.py"],
                "change": "`refund(entries, transfer_id, amount_cents: int)` 로 시그니처를 바꾸고 amount_cents <= 0 이면 ValueError 를 낸다.",
                "why": "정정 요구 (1)",
                "verify": "`python -m pytest -q tests/test_refund.py` 가 통과한다.",
            },
            {
                "title": "Add the v2 refund router",
                "files": [f"{mark}src/pulse_ledger/api_v2.py"],
                "change": f"`{mark}src/pulse_ledger/api_v2.py` 에 `post_transfer_refund(entries, payload)` 를 추가해 200 과 `{{transfer_id, refunded_amount_cents, entry_count}}` 를 돌려주고, ROUTES 에 `(\"POST\", \"/v2/transfers/refund\")` 를 등록한다.",
                "why": "정정 요구 (2), E1, A1",
                "verify": "`python -m pytest -q tests/test_api_v2.py` 가 통과한다.",
            },
            {
                "title": "Test the v2 router and update the architecture note",
                "files": ["[NEW] tests/test_api_v2.py", "docs/architecture.md"],
                "change": "v2 핸들러 3케이스(정상·미존재 송금 409·금액 누락 400)를 추가하고 docs 에 v2 분리 이유를 적는다.",
                "why": "완료 기준 고정",
                "verify": "`python -m pytest -q` 가 18개 테스트로 통과한다.",
            },
        ],
        "done_criteria": [
            "`python -m pytest -q` 가 exit 0 이고 18개 테스트가 통과한다.",
            "`POST /v2/transfers/refund` 가 정상 요청에 200 과 refunded_amount_cents 를 돌려준다.",
            "미존재 송금 환불은 409, amount_cents 누락은 400 이다.",
            "v1 `src/pulse_ledger/api.py` 의 ROUTES 와 응답 필드는 바뀌지 않는다.",
        ],
        "guardrails": ["v1 응답 필드 변경 금지", "`uv.lock` 수정 금지, 필요 시 도구로 재생성"],
        "verification_commands": commands,
        "expected_result": ["`python -m pytest -q` 가 18개 테스트로 통과한다."],
        "rollback": "적용 커밋을 revert 하고 v2 파일을 삭제한다. v1 경로는 변경되지 않아 영향이 없다.",
    }


def build_lockfile_plan(event: Event, scan: dict, requirements: dict) -> dict:
    commands = [item["command"] for item in scan.get("verification", {}).get("commands", []) if item.get("command")]
    return {
        "title": "Task Specification: refresh the dependency lock without hand edits",
        "request": event.request,
        "objective": (
            "`requirements.txt` 변경에 맞춰 lock 을 도구로 재생성한다. lock 파일은 손으로 수정하지 않고 "
            "`uv lock` 으로만 갱신하며, 재생성 후 `python -m pytest -q` 가 통과해야 한다."
        ),
        "non_goals": ["의존성 버전 업그레이드", "배포 실행", "CI 파이프라인 변경"],
        "in_scope": ["`uv lock` 으로 lock 재생성", "재생성 결과 검증"],
        "out_of_scope": ["배포 승인과 실행", "`requirements.txt` 의 손편집", "런타임 코드 변경"],
        "evidence": [
            {"claim": "requirements.txt 는 테스트 도구만 고정한다", "cite": _cite(requirements, "pytest"), "confidence": "high"},
            {"claim": "lock 재생성은 패키지 도구로만 한다", "cite": "`AGENTS.md`", "confidence": "high"},
            {"claim": "검증 명령은 pytest 다", "cite": "`pyproject.toml`", "confidence": "high"},
        ],
        "assumptions": [
            {
                "id": "A1",
                "text": "이번 커밋은 requirements.txt 만 바꿨고 코드 변경은 없다.",
                "why": "이벤트 payload 의 files_changed 는 requirements.txt 하나이고 lock 은 그대로다.",
                "falsify": "`git show --stat` 으로 변경 파일 확인",
            },
            {
                "id": "A2",
                "text": "lock 재생성은 사람이 실행해도 결과가 같다.",
                "why": "`uv lock` 은 manifest 를 입력으로 결정적으로 동작한다.",
                "falsify": "재생성 후 `git diff --stat` 이 lock 파일만 바꾸는지 확인",
            },
        ],
        "open_questions": [
            {
                "text": "lock 재생성 커밋을 이번 배포에 포함할지",
                "recommendation": "배포와 분리해 lock 커밋을 먼저 올린다. 되돌리기가 쉽다.",
            }
        ],
        "target_files": [
            {"path": "requirements.txt", "action": "READ-ONLY", "purpose": "변경 내용 확인용, 손편집 금지"},
            {"path": "uv.lock", "action": "READ-ONLY", "purpose": "read-only, `uv lock` 으로만 재생성"},
        ],
        "steps": [
            {
                "title": "Regenerate the lock with the package tool",
                "files": ["uv.lock"],
                "change": "저장소 루트에서 `uv lock` 을 실행해 lock 을 재생성한다. lock 파일 내용을 직접 고치지 않는다.",
                "why": "A1, A2",
                "verify": "`git status --porcelain` 출력에서 lock 파일만 바뀌었는지 확인한다 (직접 수정 금지).",
            },
            {
                "title": "Verify the suite still passes",
                "files": ["tests/test_service.py"],
                "change": "재생성 후 테스트를 실행해 회귀가 없는지 확인한다. 테스트 파일은 읽기 전용이다.",
                "why": "완료 기준",
                "verify": "`python -m pytest -q` 가 exit 0 이다.",
            },
        ],
        "done_criteria": [
            "`git status --porcelain` 출력에서 lock 파일만 바뀌었는지 확인한다.",
            "`python -m pytest -q` 가 exit 0 이다.",
            "lock 재생성은 `uv lock` 실행 기록으로만 이루어졌다.",
        ],
        "guardrails": ["lock 파일과 requirements.txt 직접 수정은 금지, 도구로만 재생성"],
        "verification_commands": commands,
        "expected_result": ["`python -m pytest -q` 가 exit 0 이다."],
        "rollback": "lock 커밋을 revert 한다. 런타임 코드 변경이 없어 되돌리기 비용이 낮다.",
    }
