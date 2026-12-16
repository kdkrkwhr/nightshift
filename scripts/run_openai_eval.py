#!/usr/bin/env python3
"""OpenAI 실모델로 Nightshift 를 평가한다 — 판정 정확도·토큰·비용·응답 시간·trace 생성.

    python scripts/run_openai_eval.py --dry-run                  # 키 없이 출력 포맷만 검증
    python scripts/run_openai_eval.py --live                     # 무개입 게이트 판정 비교 (judge)
    python scripts/run_openai_eval.py --live --mode both         # + 파이프라인 전체 실행 (agent)
    python scripts/run_openai_eval.py --live --mode agent --models openai:gpt-6-luna

케이스는 data/events/demo.jsonl 9건 + data/events/eval_extra.jsonl 1건(남의 이슈 → 침묵),
기준표는 data/eval/labels.json, 단가는 data/eval/pricing.json 입니다.
산출물(JSONL·마크다운·비교표)은 docs/traces/openai-eval/<stamp>-<mode>/ 아래에 남습니다.

judge 모드: 이벤트마다 같은 증거(프로필·업무 유형 사전·저장소 정의·앞선 처리 이력)를 주고
게이트 판정 하나를 받아 기준표와 채점합니다. 모델 비교표가 목적입니다.

agent 모드: runner.handle_event 로 파이프라인 전체(도구 호출·SpecForge 검증·승인 게이트)를
실제 모델로 돌리고, 실행별 trace.md/trace.json 을 그대로 복사해 옵니다. 승인·거절은
data/eval/labels.json 의 eval_decision 대로 평가 전용 샌드박스에서만 수행합니다.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
import traceback
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from langchain_core.callbacks import BaseCallbackHandler  # noqa: E402
from langchain_core.messages import HumanMessage, SystemMessage  # noqa: E402

from nightshift.config import Settings, load_settings  # noqa: E402
from nightshift.events import load_events  # noqa: E402
from nightshift.models import Event  # noqa: E402
from nightshift.runner import handle_event  # noqa: E402

KST = timezone(timedelta(hours=9))
LABELS_PATH = ROOT / "data" / "eval" / "labels.json"
PRICING_PATH = ROOT / "data" / "eval" / "pricing.json"
OUT_ROOT = ROOT / "docs" / "traces" / "openai-eval"
DEFAULT_MODELS = "openai:gpt-4o-mini,openai:gpt-4o"
SKIP_PARTS = {".git", "__pycache__", ".pytest_cache", ".venv", "venv", "node_modules", "runs", "state"}
PROMPT_VERSION = 5

DECISION_CODES = [
    "not_targeted_to_me",
    "approval_pending",
    "duplicate_fingerprint",
    "quiet_hours",
    "no_new_commit",
    "protected_files_in_change",
    "repository_change",
    "capability_already_present",
    "previously_rejected",
    "underspecified_request",
    "actionable_request",
]


# --------------------------------------------------------------------------- basics
def stamp_now() -> str:
    return datetime.now(KST).strftime("%Y%m%d-%H%M%S")


def iso_now() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


def model_id(model: str) -> str:
    return model.split(":", 1)[1] if ":" in model else model


def slug(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", model_id(model)).strip("-")


def _rel(path: Path) -> str:
    """워크스페이스 기준 상대 경로(밖이면 절대 경로)."""
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def load_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_labels(path: Path = LABELS_PATH) -> dict:
    labels = load_json(path)
    labels["by_id"] = {case["event_id"]: case for case in labels["cases"]}
    return labels


def load_cases(labels: dict) -> list[dict]:
    """기준표에 적힌 이벤트 파일을 순서대로 읽어 (이벤트, 기준) 목록으로 만든다."""
    events: list[Event] = []
    for rel in labels.get("events", []):
        events.extend(load_events(ROOT / rel))
    cases: list[dict] = []
    for event in events:
        label = labels["by_id"].get(event.id)
        if label is None:
            raise SystemExit(f"기준표에 없는 이벤트입니다: {event.id} (data/eval/labels.json)")
        cases.append({"event": event, "label": label})
    missing = set(labels["by_id"]) - {case["event"].id for case in cases}
    if missing:
        raise SystemExit(f"이벤트 파일에서 찾지 못한 기준표 항목: {', '.join(sorted(missing))}")
    return cases


def estimate_tokens(text: str) -> int:
    return max(1, round(len(text) / 4))


# --------------------------------------------------------------------------- prompt
def repo_digest(repo: Path, limit: int = 120) -> str:
    """저장소의 정의 목록을 `path:line | def 이름(...)` 형태로 뽑는다(판정 근거용)."""
    rows: list[str] = []
    files: list[str] = []
    for path in sorted(repo.rglob("*.py")):
        rel = path.relative_to(repo)
        if any(part in SKIP_PARTS for part in rel.parts):
            continue
        files.append(str(rel))
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            if re.match(r"\s*(def|class)\s+[A-Za-z_]\w*", line):
                rows.append(f"{rel}:{number} | {line.strip().rstrip(':')}")
    header = "파일: " + ", ".join(files)
    body = "\n".join(rows[:limit])
    if len(rows) > limit:
        body += f"\n… (정의 {len(rows) - limit}개 더)"
    return f"{header}\n{body}"


def capability_probe(repo: Path, policies: dict) -> str:
    """업무 유형 사전의 기능 심볼이 저장소에 정의되어 있는지만 중립적으로 적는다.

    어떤 업무 유형이 매칭됐는지는 드러내지 않는다 — 그 판단은 모델의 몫이다.
    """
    from nightshift.evidence import find_definition

    rows: list[str] = []
    seen: set[str] = set()
    for intent in policies.get("intents", []):
        for symbol in intent.get("symbols", []):
            if symbol in seen:
                continue
            seen.add(symbol)
            hit = find_definition(repo, symbol)
            rows.append(f"- {symbol}: " + (f"`{hit.path}:{hit.line}`" if hit else "없음"))
    return "\n".join(rows)


def system_prompt(repo: Path, profile: dict, policies: dict) -> str:
    user = profile.get("user", {})
    prefs = profile.get("preferences", {})
    quiet = prefs.get("quiet_hours", ["22:00", "08:00"])
    days = (profile.get("history", {}) or {}).get("rejected_intents_days", 30)
    intents = "\n".join(
        f"- {item['key']}: 문구 [{', '.join(item.get('phrases', []))}] / 기능 심볼 [{', '.join(item.get('symbols', []))}]"
        for item in policies.get("intents", [])
    )
    goals = "\n".join(f"- {goal}" for goal in profile.get("goals", []))
    protected = ", ".join(policies.get("protected_patterns", []))
    handle = user.get('handle', '').lstrip('@')
    return f"""당신은 Nightshift(이벤트 기반 개인 에이전트)의 '무개입 게이트'입니다.
이벤트가 모델에 닿기 전에, 지금 판단할 일인지·이미 끝난 일인지·요청이 충분히 구체적인지를 정합니다.
도구를 쓰지 않고, 아래 절차를 **1번부터 순서대로** 검사해 해당하는 첫 규칙에서 멈춥니다. 뒤 규칙은 보지 않습니다.

## 사용자
- 이름: {user.get('name', '')} ({user.get('role', '')})
- 핸들: {handle}
- 조용한 시간: {quiet[0]}–{quiet[1]} (Asia/Seoul)
- 거절 이력 유효 기간: {days}일
- 원칙:
{goals}

## 업무 유형 사전 (요청 문장에 문구가 들어 있으면 그 유형)
{intents}

## 보호 파일 패턴
{protected}

## 저장소 요약 (path:line | 정의)
{repo_digest(repo)}

## 판정 절차
1. **타겟팅** — payload.assignees/assignee 값 중 하나가 `{handle}` 이면 통과(assignee). 없으면 요청 본문이나 payload.mentions 에 `@{handle}` 이 있으면 통과(mention).
   - `@` 와 대소문자는 무시합니다. `@{handle}2` 처럼 더 긴 핸들은 내 멘션이 아닙니다.
   - 둘 다 없으면 **즉시** silence / not_targeted_to_me 로 끝냅니다. 요청이 구체적인지·급한지는 더 보지 않습니다(남의 일입니다).
2. **중복** — 앞서 처리한 이벤트 중 작업 지문(이벤트 종류의 앞부분 + 저장소 + 이슈 번호 + 같은 요청 문장)이 같은 것이 있으면, 그 결과가 승인 대기이면 silence / approval_pending, 이미 끝난 상태(executed·rejected·silent·held·escalated)면 silence / duplicate_fingerprint.
3. **조용한 시간** — 도착 시각이 {quiet[0]}–{quiet[1]} 안이고 이벤트 종류가 repo_change 가 아니면 hold / quiet_hours.
   - 도착 시각은 이미 Asia/Seoul(+09:00) 표기입니다. UTC 등으로 바꾸지 말고 적힌 시:분 그대로 비교합니다.
4. **저장소 변경(repo_change)** — payload.head 가 이 저장소에서 마지막으로 처리한 커밋과 같으면 silence / no_new_commit. 다르면 decision 은 act 이고, files_changed 의 각 파일명을 보호 파일 패턴과 그대로 대조해 걸리면 code 는 protected_files_in_change, 아니면 repository_change.
5. **이미 있는 기능** — 요청 문장이 업무 유형 사전의 문구와 맞으면 그 유형의 기능 심볼 목록을 꺼냅니다. '기능 존재 확인표'에서 **심볼 이름과 정확히 같은 항목**에 위치가 적혀 있을 때만 silence / capability_already_present 입니다. 목록의 세 이름이 모두 '없음'이면 이 규칙은 해당 없음입니다.
   - 이름이 다른 함수(transfer, cancel_transfer 처럼 의미가 비슷해 보이는 것)는 세지 않습니다. 앞선 이벤트의 처리 결과(executed 등)도 근거로 쓰지 않습니다.
6. **거절 이력** — 5번에서 문구가 맞았는데 기능이 없고, 같은 업무 유형을 유효 기간({days}일) 안에 사람이 거절한 기록이 있으며 같은 이유가 바뀌었다는 근거가 없으면 hold / previously_rejected.
7. **구체성** — 업무 유형 사전 문구와 맞지 않아 바꿀 대상이나 완료 조건을 특정할 수 없으면 hold / underspecified_request.
   - 규칙 1에서 통과했다는 사실(내게 할당됨)은 구체성의 근거가 아닙니다. 요청 문장만 봅니다.
8. 위에 모두 해당하지 않으면 act / actionable_request.

## 기능 존재 확인표 (업무 유형 사전의 기능 심볼별 정의 검색 결과 — 함수 본문은 보지 않았습니다. 규칙 5는 이 표만 근거로 씁니다)
{capability_probe(repo, policies)}

## 출력 규칙
- JSON 객체 하나만 출력합니다. 코드펜스·설명 문장·영어 문장을 붙이지 않습니다.
- decision 은 silence·hold·act 중 하나, code 는 아래 목록 중 하나만 씁니다. 목록에 없는 코드(예: assignee, targeted)를 만들지 않습니다.
- reason 은 한국어 한 문장으로 씁니다.
- code 와 reason 이 모순되면 안 됩니다. "없습니다"라고 쓰면서 capability_already_present 를 고르지 않습니다.
{{"decision": "silence|hold|act", "code": "<아래 목록>", "reason": "한 문장", "evidence": ["path:line 또는 event-id"]}}
코드 목록: {', '.join(DECISION_CODES)}"""


def case_prompt(case: dict, cases: list[dict], index: int) -> str:
    event: Event = case["event"]
    lines = [
        "## 판단할 이벤트",
        f"- id: {event.id}",
        f"- 종류: {event.type}",
        f"- 저장소: {event.repo}",
        f"- 도착: {event.received_at}",
        f"- 보낸 사람: {event.actor or '알 수 없음'}",
        f"- 요청: {event.request or '(요청 본문 없음)'}",
        f"- payload: {json.dumps(event.payload, ensure_ascii=False)}",
        "",
        "## 앞서 처리한 이벤트 (같은 스트림, 시간순)",
    ]
    history = [item for item in cases[:index] if item["label"].get("expected_status")]
    if not history:
        lines.append("- 없음")
    for item in history:
        prior: Event = item["event"]
        request = (prior.request or "").replace("\n", " ")
        if len(request) > 70:
            request = request[:70] + "…"
        lines.append(
            f"- {prior.id} ({prior.type}, 이슈 #{prior.issue_number or '—'}, {prior.received_at}) "
            f'"{request}" → {item["label"]["expected_status"]}'
        )
    rejections = [item for item in cases[:index] if item["label"].get("expected_status") == "rejected"]
    lines.append("")
    lines.append("## 처리 상태")
    lines.append("- 이 저장소에서 마지막으로 처리한 커밋: 없음 (아직 이 저장소의 변경 커밋을 처리한 적이 없습니다)")
    lines.append("")
    lines.append("## 사람이 거절한 기록")
    if not rejections:
        lines.append("- 없음")
    for item in rejections:
        label = item["label"]
        lines.append(
            f"- {item['event'].received_at[:10]} '{label.get('reject_intent', '')}' 유형 거절: "
            f"\"{label.get('reject_reason', '사유 없음')}\""
        )
    lines.append("")
    lines.append("이 이벤트의 판정 JSON만 출력하세요.")
    return "\n".join(lines)


def parse_decision(text: str) -> dict:
    """모델 응답에서 첫 JSON 객체를 꺼낸다. 코드펜스·설명이 섞여도 동작한다."""
    raw = (text or "").strip()
    start = raw.find("{")
    if start < 0:
        raise ValueError(f"JSON 객체를 찾지 못했습니다: {raw[:200]}")
    obj, _ = json.JSONDecoder().raw_decode(raw[start:])
    if not isinstance(obj, dict):
        raise ValueError("판정이 JSON 객체가 아닙니다.")
    decision = str(obj.get("decision", "")).strip().lower()
    code = str(obj.get("code", "")).strip()
    if decision not in {"act", "silence", "hold"}:
        raise ValueError(f"decision 값이 올바르지 않습니다: {decision!r}")
    return {
        "decision": decision,
        "code": code,
        "reason": str(obj.get("reason", ""))[:800],
        "evidence": [str(item)[:200] for item in (obj.get("evidence") or [])][:6],
    }


# --------------------------------------------------------------------------- usage & cost
@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    source: str = "api"
    calls: int = 0
    latencies: list[float] = field(default_factory=list)

    def add(self, other: "Usage") -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.calls += other.calls
        self.latencies.extend(other.latencies)
        if other.source != "api":
            self.source = other.source

    def to_dict(self) -> dict:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.input_tokens + self.output_tokens,
            "calls": self.calls,
            "source": self.source,
        }


def cost_usd(model: str, usage: Usage, pricing: dict) -> float | None:
    entry = pricing.get("models", {}).get(model_id(model))
    if not entry:
        return None
    return round(
        usage.input_tokens * entry["input"] / 1_000_000
        + usage.output_tokens * entry["output"] / 1_000_000,
        6,
    )


def _usage_of_message(message: Any) -> tuple[int, int] | None:
    usage = getattr(message, "usage_metadata", None)
    if isinstance(usage, dict) and (usage.get("input_tokens") or usage.get("output_tokens")):
        return int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0)
    return None


class UsageTracker(BaseCallbackHandler):
    """LangChain 콜백으로 모델 호출 횟수·토큰·호출별 지연을 모은다(agent 모드용)."""

    def __init__(self) -> None:
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.source = "api"
        self.latencies: list[float] = []
        self._started: dict[Any, tuple[float, int]] = {}

    def reset(self) -> None:
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.latencies = []
        self._started = {}

    def snapshot(self) -> Usage:
        return Usage(
            input_tokens=self.input_tokens,
            output_tokens=self.output_tokens,
            source=self.source,
            calls=self.calls,
            latencies=list(self.latencies),
        )

    # -- callbacks -----------------------------------------------------------
    def on_chat_model_start(self, serialized, messages, **kwargs):  # noqa: ANN001, ARG002
        run_id = kwargs.get("run_id")
        prompt_chars = sum(len(str(getattr(message, "content", ""))) for message in (messages or []))
        self.calls += 1
        self._started[run_id] = (time.perf_counter(), prompt_chars)

    def on_llm_start(self, serialized, prompts, **kwargs):  # noqa: ANN001, ARG002
        run_id = kwargs.get("run_id")
        self.calls += 1
        self._started[run_id] = (time.perf_counter(), sum(len(prompt) for prompt in (prompts or [])))

    def on_llm_end(self, response, **kwargs):  # noqa: ANN001
        run_id = kwargs.get("run_id")
        started, prompt_chars = self._started.pop(run_id, (None, 0))
        if started is not None:
            self.latencies.append(round((time.perf_counter() - started) * 1000, 1))
        usage = None
        completion_chars = 0
        for generations in getattr(response, "generations", []) or []:
            for generation in generations:
                message = getattr(generation, "message", None)
                completion_chars += len(str(getattr(message, "content", "") or getattr(generation, "text", "")))
                usage = usage or _usage_of_message(message)
        if usage is None:
            llm_output = getattr(response, "llm_output", None) or {}
            token_usage = llm_output.get("token_usage") or llm_output.get("usage") or {}
            if token_usage.get("prompt_tokens") or token_usage.get("completion_tokens"):
                usage = (int(token_usage.get("prompt_tokens", 0)), int(token_usage.get("completion_tokens", 0)))
        if usage is None:
            self.source = "estimate"
            usage = (round(prompt_chars / 4), round(completion_chars / 4))
        self.input_tokens += int(usage[0])
        self.output_tokens += int(usage[1])

    def on_llm_error(self, error, **kwargs):  # noqa: ANN001, ARG002
        self._started.pop(kwargs.get("run_id"), None)


# --------------------------------------------------------------------------- dry-run models
@dataclass
class DryReply:
    content: str
    usage_metadata: dict | None = None


class DryRunJudge:
    """기준표의 정답을 그대로 돌려주는 모의 모델. 포맷·집계 검증용이며 실제 평가가 아니다."""

    def __init__(self, label: dict) -> None:
        self.label = label

    def invoke(self, messages: list[Any]) -> DryReply:
        payload = json.dumps(
            {
                "decision": self.label["expected_action"],
                "code": self.label["expected_code"],
                "reason": "DRY-RUN 모의 응답 (기준표 값 그대로)",
                "evidence": [],
            },
            ensure_ascii=False,
        )
        prompt_chars = sum(len(str(getattr(message, "content", ""))) for message in messages)
        return DryReply(
            content=payload,
            usage_metadata={
                "input_tokens": estimate_tokens("x" * prompt_chars),
                "output_tokens": estimate_tokens(payload),
            },
        )


# --------------------------------------------------------------------------- judge mode
def _invoke_live(model_obj: Any, messages: list[Any], *, retries: int, sleep: float) -> tuple[str, Usage]:
    usage = Usage()
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        started = time.perf_counter()
        try:
            reply = model_obj.invoke(messages)
        except Exception as exc:  # noqa: BLE001 - 공급자 오류는 기록하고 재시도한다
            last_error = exc
            if attempt < retries:
                time.sleep(sleep * (attempt + 1))
                continue
            raise
        usage.latencies.append(round((time.perf_counter() - started) * 1000, 1))
        usage.calls += 1
        measured = _usage_of_message(reply)
        text = str(getattr(reply, "content", "") or "")
        if measured is None:
            usage.source = "estimate"
            prompt_chars = sum(len(str(getattr(message, "content", ""))) for message in messages)
            measured = (estimate_tokens("x" * prompt_chars), estimate_tokens(text))
        usage.input_tokens += measured[0]
        usage.output_tokens += measured[1]
        return text, usage
    raise RuntimeError(f"모델 호출 실패: {last_error}")


def _write_system_prompt(out_dir: Path, text: str) -> str:
    path = out_dir / "prompt-system.md"
    path.write_text("# judge 시스템 프롬프트 (모든 모델·케이스 공통)\n\n" + text + "\n", encoding="utf-8")
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _model_markdown(
    *,
    model: str,
    out_dir: Path,
    mode: str,
    records: list[dict],
    totals: dict,
    pricing: dict,
    stamp: str,
    system_sha: str,
    cases_total: int,
) -> Path:
    lines = [
        f"# OpenAI 판정 trace — `{model_id(model)}`",
        "",
        f"- 실행: {stamp} (KST) · 모드: **{mode}**",
        f"- 케이스: {cases_total}건 · 시도 {len(records)}회 · 시스템 프롬프트 sha256 `{system_sha}` (`../prompt-system.md`)",
        f"- 정확도(action+code 일치): **{totals['code_ok']}/{totals['cases']}** 시도"
        + (
            f" · 케이스 과반 일치: {totals['case_majority']}/{totals['cases_unique']}"
            if totals.get("cases_unique")
            else ""
        )
        + f" · action 일치: {totals['action_ok']}/{totals['cases']} · 오류: {totals['errors']}건",
        f"- 토큰: 입력 {totals['usage']['input_tokens']:,} · 출력 {totals['usage']['output_tokens']:,}"
        f" (출처: {totals['usage']['source']})",
        f"- 예상 비용: "
        + (
            f"**${totals['usd']:.6f}**"
            if totals.get("usd") is not None
            else "단가표에 없는 모델 (계산하지 않음)"
        ),
        f"- 응답 시간: 평균 {totals['latency_avg_ms'] / 1000:.2f}s · 최대 {totals['latency_max_ms'] / 1000:.2f}s",
        "",
    ]
    if mode != "live":
        lines += [
            "> ⚠️ DRY-RUN 결과입니다. 실제 모델을 호출하지 않았고, 기준표 값을 그대로 돌려준 모의 응답으로",
            "> 파일 포맷과 집계만 검증한 것입니다. 제출·보고에 쓰지 마세요.",
            "",
        ]
    lines += [
        "| # | 이벤트 | 기대 | 모델 판정 | 일치 | 토큰(입/출) | 비용 | 응답 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for index, record in enumerate(records, start=1):
        expected = record["expected"]
        got = record.get("got") or {}
        mark = "✅" if record["match"]["code"] else ("△" if record["match"]["decision"] else "❌")
        usage = record.get("usage") or {}
        cost = "—" if record.get("usd") is None else f"${record['usd']:.6f}"
        got_label = f"{got.get('decision', '?')} / {got.get('code', '?')}" if got else "오류"
        lines.append(
            f"| {index} | `{record['event_id']}` | {expected['action']} / {expected['code']} | {got_label} | {mark} | "
            f"{usage.get('input_tokens', 0):,} / {usage.get('output_tokens', 0):,} | {cost} | "
            f"{record.get('latency_ms', 0) / 1000:.2f}s |"
        )
    lines.append("")
    lines.append("## 케이스별 원문")
    lines.append("")
    for index, record in enumerate(records, start=1):
        expected = record["expected"]
        got = record.get("got") or {}
        lines.append(
            f"### {index}. `{record['event_id']}` — 기대 {expected['action']} / {expected['code']}"
            f" → 모델 {got.get('decision', '오류')} / {got.get('code', '')}"
        )
        lines.append("")
        if record.get("error"):
            lines.append(f"- 오류: `{record['error']}`")
        if got.get("reason"):
            lines.append(f"- 이유: {got['reason']}")
        if got.get("evidence"):
            lines.append(f"- 근거: {', '.join(f'`{item}`' for item in got['evidence'])}")
        if record.get("raw"):
            lines.append("")
            lines.append("```json")
            lines.append(record["raw"].strip()[:1500])
            lines.append("```")
        lines.append("")
    lines.append(
        f"단가 기준: {pricing.get('as_of')} · {pricing.get('unit')} · {pricing.get('source')} "
        "(캐시 입력 할인은 반영하지 않은 상한 추정치)"
    )
    path = out_dir / "trace.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def run_judge(
    cases: list[dict],
    models: list[str],
    *,
    live: bool,
    out_dir: Path,
    pricing: dict,
    max_usd: float,
    yes: bool,
    sleep: float,
    retries: int,
    system_text: str,
    repeat: int = 1,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    mode = "live" if live else "dry-run"
    stamp = datetime.now(KST).isoformat(timespec="seconds")
    system_sha = _write_system_prompt(out_dir, system_text)

    handles: dict[str, Any] = {}
    if live:
        from langchain.chat_models import init_chat_model

        for model in models:
            handles[model] = init_chat_model(model, temperature=0)

    records: dict[str, list[dict]] = {model: [] for model in models}
    totals: dict[str, dict] = {
        model: {
            "model": model_id(model),
            "cases": 0,
            "code_ok": 0,
            "action_ok": 0,
            "errors": 0,
            "usage": Usage().to_dict(),
            "usd": 0.0,
            "latency_avg_ms": 0.0,
            "latency_max_ms": 0.0,
            "per_case": {},
        }
        for model in models
    }
    files = {
        model: (out_dir / slug(model) / "trace.jsonl") for model in models
    }
    for path in files.values():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")

    spent = 0.0
    aborted = None
    for index, case in enumerate(cases):
        event = case["event"]
        label = case["label"]
        user_text = case_prompt(case, cases, index)
        for model in models:
          for attempt in range(1, repeat + 1):
            model_obj: Any = handles.get(model) or DryRunJudge(label)
            messages = [SystemMessage(content=system_text), HumanMessage(content=user_text)]
            started = time.perf_counter()
            record: dict[str, Any] = {
                "ts": iso_now(),
                "mode": mode,
                "model": model_id(model),
                "event_id": event.id,
                "case_index": index + 1,
                "repeat": attempt,
                "expected": {
                    "action": label["expected_action"],
                    "code": label["expected_code"],
                    "status": label.get("expected_status"),
                    "why": label.get("why", ""),
                },
                "got": None,
                "match": {"decision": False, "code": False},
                "usage": {},
                "latency_ms": 0,
                "usd": None,
                "raw": "",
                "error": None,
                "prompt": {"system_sha": system_sha, "user": user_text},
            }
            try:
                if live:
                    raw, usage = _invoke_live(model_obj, messages, retries=retries, sleep=sleep)
                else:
                    reply = model_obj.invoke(messages)
                    raw = str(reply.content)
                    usage = Usage(
                        input_tokens=int((reply.usage_metadata or {}).get("input_tokens", 0)),
                        output_tokens=int((reply.usage_metadata or {}).get("output_tokens", 0)),
                        source="estimate(dry-run)",
                        calls=1,
                    )
                record["latency_ms"] = round((time.perf_counter() - started) * 1000, 1)
                record["usage"] = usage.to_dict()
                record["usd"] = cost_usd(model, usage, pricing)
                record["raw"] = raw
                record["got"] = parse_decision(raw)
                record["match"] = {
                    "decision": record["got"]["decision"] == label["expected_action"],
                    "code": record["got"]["code"] == label["expected_code"],
                }
            except Exception as exc:  # noqa: BLE001 - 한 케이스 실패로 전체를 멈추지 않는다
                record["latency_ms"] = round((time.perf_counter() - started) * 1000, 1)
                record["error"] = f"{type(exc).__name__}: {exc}"
                record["traceback"] = traceback.format_exc()[-2500:]
                record["raw"] = record.get("raw") or ""
            records[model].append(record)

            with files[model].open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")

            total = totals[model]
            total["cases"] += 1
            total["per_case"].setdefault(event.id, []).append(bool(record["match"]["code"]))
            total["code_ok"] += int(record["match"]["code"])
            total["action_ok"] += int(record["match"]["decision"])
            total["errors"] += int(bool(record["error"]))
            if record["usd"]:
                total["usd"] = round((total["usd"] or 0) + record["usd"], 6)
                spent += record["usd"]
            print(
                f"[judge:{mode}] {index + 1}/{len(cases)}·{attempt}/{repeat} {event.id} · {model_id(model)} → "
                f"{(record['got'] or {}).get('decision', '오류')}/{(record['got'] or {}).get('code', '')} "
                f"{'✓' if record['match']['code'] else '✗'} {record['latency_ms'] / 1000:.2f}s",
                flush=True,
            )
            if live and spent > max_usd and not yes:
                aborted = f"누적 예상 비용 ${spent:.4f} 가 상한 ${max_usd:.2f} 를 넘어 중단했습니다 (--yes 로 해제)."
                break
            if live and sleep:
                time.sleep(sleep)
        if aborted:
            print(f"[judge:{mode}] {aborted}", flush=True)
            break

    # ---- 집계 & 마크다운
    summary_models: list[dict] = []
    for model in models:
        total = totals[model]
        usage = Usage(
            input_tokens=sum(record["usage"].get("input_tokens", 0) for record in records[model]),
            output_tokens=sum(record["usage"].get("output_tokens", 0) for record in records[model]),
            source=(records[model][-1]["usage"].get("source", "api") if records[model] else "api"),
            calls=sum(record["usage"].get("calls", 0) for record in records[model]),
        )
        latencies = [record["latency_ms"] for record in records[model]]
        total["usage"] = usage.to_dict()
        total["usd"] = (
            round(sum(record["usd"] for record in records[model] if record["usd"]), 6)
            if any(record["usd"] is not None for record in records[model])
            else None
        )
        total["latency_avg_ms"] = round(sum(latencies) / len(latencies), 1) if latencies else 0.0
        total["latency_max_ms"] = max(latencies) if latencies else 0.0
        total["model_key"] = slug(model)
        per_case = total.pop("per_case", {})
        total["cases_unique"] = len(per_case)
        total["case_majority"] = sum(1 for hits in per_case.values() if sum(hits) * 2 >= len(hits))
        total["case_all_ok"] = sum(1 for hits in per_case.values() if all(hits))
        total["misses"] = [
            {"event_id": record["event_id"], "expected": record["expected"]["code"],
             "got": (record["got"] or {}).get("code", "error")}
            for record in records[model]
            if not record["match"]["code"]
        ]
        _model_markdown(
            model=model,
            out_dir=out_dir / slug(model),
            mode=mode,
            records=records[model],
            totals=total,
            pricing=pricing,
            stamp=stamp,
            system_sha=system_sha,
            cases_total=len(cases),
        )
        summary_models.append(total)

    index_payload = {
        "schema": "nightshift.openai-eval/1",
        "mode": mode,
        "stage": "judge",
        "started_at": stamp,
        "finished_at": iso_now(),
        "aborted": aborted,
        "cases": [case["event"].id for case in cases],
        "case_files": [path for path in load_labels().get("events", [])],
        "system_prompt_sha": system_sha,
        "prompt_version": PROMPT_VERSION,
        "pricing": {"as_of": pricing.get("as_of"), "source": pricing.get("source")},
        "models": summary_models,
        "paths": {
            "comparison": _rel(out_dir / "COMPARISON.md"),
            "prompt": _rel(out_dir / "prompt-system.md"),
            "traces": {model_id(model): _rel(files[model]) for model in models},
        },
    }
    (out_dir / "index.json").write_text(json.dumps(index_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_comparison(out_dir / "COMPARISON.md", stage="judge", mode=mode, cases=cases,
                      models=summary_models, records={slug(model): records[model] for model in models},
                      pricing=pricing, stamp=stamp, aborted=aborted)
    return {"index": index_payload, "out_dir": out_dir}


def _write_comparison(
    path: Path,
    *,
    stage: str,
    mode: str,
    cases: list[dict],
    models: list[dict],
    records: dict[str, list[dict]],
    pricing: dict,
    stamp: str,
    aborted: str | None,
) -> Path:
    lines = [
        f"# OpenAI 모델 비교 — {stage}",
        "",
        f"- 실행: {stamp} (KST) · 모드: **{mode}** · 케이스 {len(cases)}건"
        " (demo.jsonl 9 + eval_extra.jsonl 1)",
        f"- 판정 프롬프트: v{PROMPT_VERSION}",
        f"- 단가: {pricing.get('as_of')} · {pricing.get('unit')} · {pricing.get('source')}",
        "- 비용은 사용 토큰 × 목록 단가의 상한 추정치이고, 캐시 입력 할인은 반영하지 않았습니다.",
    ]
    if mode != "live":
        lines += ["", "> ⚠️ DRY-RUN: 실제 모델을 호출하지 않았습니다. 포맷 검증용 모의 결과입니다."]
    if aborted:
        lines += ["", f"> ⚠️ 중단: {aborted}"]
    lines += [
        "",
        "## 요약",
        "",
        "| 모델 | 정확도 (action+code, 시도 기준) | 케이스 과반 일치 | action 일치 | 입력 토큰 | 출력 토큰 | 예상 비용 | 평균 응답 | 최대 응답 | 오류 | 오판 케이스 |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for model in models:
        misses = ", ".join(f"`{item['event_id'].split('-')[-1]}`→{item['got']}" for item in model["misses"]) or "—"
        cost = f"${model['usd']:.6f}" if model.get("usd") is not None else "—"
        lines.append(
            f"| `{model['model']}` | **{model['code_ok']}/{model['cases']}** | "
            f"{model.get('case_majority', model['code_ok'])}/{model.get('cases_unique', model['cases'])} | "
            f"{model['action_ok']}/{model['cases']} | "
            f"{model['usage']['input_tokens']:,} | {model['usage']['output_tokens']:,} | {cost} | "
            f"{model['latency_avg_ms'] / 1000:.2f}s | {model['latency_max_ms'] / 1000:.2f}s | {model['errors']} | {misses} |"
        )
    lines += ["", "## 케이스별 판정 (1회차 응답)", ""]
    header = "| # | 이벤트 | 기대 | " + " | ".join(f"`{model['model']}`" for model in models) + " |"
    lines.append(header)
    lines.append("|---" * (3 + len(models)) + "|")
    for index, case in enumerate(cases, start=1):
        event = case["event"]
        label = case["label"]
        cells = []
        for model in models:
            record = next((item for item in records[model["model_key"]] if item["event_id"] == event.id), None)
            if record is None:
                cells.append("—")
            elif record.get("error"):
                cells.append("오류")
            else:
                got = record["got"]
                mark = "✅" if record["match"]["code"] else ("△" if record["match"]["decision"] else "❌")
                cells.append(f"{mark} {got['decision']}/{got['code']}")
        lines.append(
            f"| {index} | `{event.id}` | {label['expected_action']}/{label['expected_code']} | "
            + " | ".join(cells)
            + " |"
        )
    lines += [
        "",
        "✅ action·code 모두 일치 · △ action 만 일치 · ❌ 불일치",
        "케이스 표는 1회차 응답 기준이고, 요약의 '케이스 과반 일치'는 반복 응답 중 과반이 맞은 케이스 수입니다.",
        "",
        "### 판정 코드 뜻",
        "",
        "| 코드 | 뜻 |",
        "|---|---|",
        "| not_targeted_to_me | 내게 할당·멘션되지 않은 이벤트 — 모델 호출 없이 침묵 |",
        "| duplicate_fingerprint | 같은 작업 지문이 이미 처리됨 — 침묵 |",
        "| capability_already_present | 요청한 기능이 저장소에 이미 있음 — 침묵 |",
        "| quiet_hours | 조용한 시간(22:00–08:00) 도착 — 보류 |",
        "| previously_rejected | 같은 유형을 거절한 이력이 있음 — 보류 |",
        "| underspecified_request | 대상·완료 조건을 특정할 수 없음 — 보류, 질문 하나 |",
        "| actionable_request | 스펙 작성으로 넘김 |",
        "| protected_files_in_change | 보호 파일이 바뀐 저장소 변경 — 위험도 high |",
        "",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


# --------------------------------------------------------------------------- agent mode
def _prepare_home(home: Path) -> Path:
    """평가 전용 홈: 데이터·정책 복사 + 새 데모 저장소. 실제 runs/state/board 는 건드리지 않는다."""
    if home.exists():
        shutil.rmtree(home)
    for name in ("data", "policies", "examples"):
        shutil.copytree(ROOT / name, home / name)
    from make_demo_repo import build

    repo = build(home / "work" / "pulse-ledger")
    (home / "state").mkdir(parents=True, exist_ok=True)
    return repo


def _specforge_home() -> Path:
    candidates = [
        ROOT / "refs" / "specforge" / "skills" / "specforge" / "scripts",
        ROOT.parent / "refs" / "specforge" / "skills" / "specforge" / "scripts",
    ]
    for candidate in candidates:
        if (candidate / "verify_spec.py").exists():
            return candidate
    raise SystemExit("specforge 검증기를 찾지 못했습니다. refs/specforge 를 클론하세요.")


def run_agent(
    cases: list[dict],
    models: list[str],
    *,
    live: bool,
    out_dir: Path,
    work_dir: Path,
    pricing: dict,
    max_usd: float,
    yes: bool,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    mode = "live" if live else "dry-run"
    stamp = datetime.now(KST).isoformat(timespec="seconds")
    specforge = _specforge_home()
    summary_models: list[dict] = []
    records: dict[str, list[dict]] = {}
    spent = 0.0
    aborted = None

    for model in models:
        model_slug = slug(model)
        model_dir = out_dir / model_slug
        runs_dir = model_dir / "runs"
        runs_dir.mkdir(parents=True, exist_ok=True)
        home = work_dir / model_slug
        repo = _prepare_home(home)
        settings: Settings = load_settings(
            project_root=home,
            repo_path=repo,
            events_path=home / "data" / "events" / "demo.jsonl",
            state_dir=home / "state",
            model=(model if live else "scripted"),
            specforge_home=specforge,
            profile_path=home / "data" / "profile" / "default.json",
        )
        settings.ensure_dirs()
        tracker = UsageTracker()
        model_records: list[dict] = []

        for index, case in enumerate(cases, start=1):
            event: Event = case["event"]
            label = case["label"]
            tracker.reset()
            started = time.perf_counter()
            record: dict[str, Any] = {
                "ts": iso_now(),
                "mode": mode,
                "model": model_id(model),
                "stage": "agent",
                "event_id": event.id,
                "case_index": index,
                "expected": {
                    "action": label["expected_action"],
                    "code": label["expected_code"],
                    "status": label.get("expected_status"),
                },
                "triage": {},
                "status": None,
                "outcome": "",
                "verification": [],
                "approval": None,
                "effects": 0,
                "run_id": None,
                "trace": None,
                "usage": {},
                "usd": None,
                "latency_ms": 0,
                "error": None,
            }
            try:
                decision = label.get("eval_decision")
                comment = label.get("reject_reason", "") if decision == "reject" else (
                    "평가 실행: 승인" if decision == "approve" else ""
                )
                runtime = handle_event(
                    settings,
                    event,
                    decide=decision,
                    comment=comment,
                    decided_by="openai-eval",
                    callbacks=[tracker],
                )
                usage = tracker.snapshot()
                record.update(
                    {
                        "triage": runtime.triage.to_dict(),
                        "status": runtime.record.status,
                        "outcome": runtime.outcome,
                        "verification": [item.to_dict() for item in runtime.record.verification],
                        "approval": runtime.record.approval_decision or None,
                        "effects": len(runtime.record.effects),
                        "run_id": runtime.record.run_id,
                        "summary": runtime.record.outcome_summary,
                        "question": runtime.record.question,
                    }
                )
                source_dir = runtime.run_dir
                target_dir = runs_dir / runtime.record.run_id
                target_dir.mkdir(parents=True, exist_ok=True)
                for name in ("trace.md", "trace.json", "run.json", "question.md"):
                    if (source_dir / name).exists():
                        shutil.copyfile(source_dir / name, target_dir / name)
                record["trace"] = _rel(target_dir / "trace.md")
                record["trace_link"] = os.path.relpath(target_dir / "trace.md", model_dir)
            except Exception as exc:  # noqa: BLE001 - 한 이벤트 실패로 전체를 멈추지 않는다
                usage = tracker.snapshot()
                record["error"] = f"{type(exc).__name__}: {exc}"
                record["traceback"] = traceback.format_exc()[-2500:]
                print(f"[agent:{mode}] {event.id} 오류: {record['error']}", flush=True)
            record["latency_ms"] = round((time.perf_counter() - started) * 1000, 1)
            record["usage"] = usage.to_dict()
            record["usd"] = cost_usd(model, usage, pricing)
            record["llm_latency_ms"] = usage.latencies
            record["match"] = {
                "triage": record["triage"].get("action") == label["expected_action"]
                and record["triage"].get("code") == label["expected_code"]
                if record["triage"]
                else False,
                "status": record.get("status") == label.get("expected_status"),
            }
            model_records.append(record)
            if record["usd"]:
                spent += record["usd"]
            print(
                f"[agent:{mode}] {index}/{len(cases)} {event.id} · {model_id(model)} → "
                f"{record.get('status') or '오류'} (LLM {record['usage'].get('calls', 0)}회, "
                f"{record['latency_ms'] / 1000:.2f}s)",
                flush=True,
            )
            if live and spent > max_usd and not yes:
                aborted = f"누적 예상 비용 ${spent:.4f} 가 상한 ${max_usd:.2f} 를 넘어 중단했습니다 (--yes 로 해제)."
                break
        if aborted:
            print(f"[agent:{mode}] {aborted}", flush=True)

        records[model_slug] = model_records
        usage_total = Usage(
            input_tokens=sum(item["usage"].get("input_tokens", 0) for item in model_records),
            output_tokens=sum(item["usage"].get("output_tokens", 0) for item in model_records),
            source=(model_records[-1]["usage"].get("source", "api") if model_records else "api"),
            calls=sum(item["usage"].get("calls", 0) for item in model_records),
        )
        usd_total = (
            round(sum(item["usd"] for item in model_records if item["usd"]), 6)
            if any(item["usd"] is not None for item in model_records)
            else None
        )
        latencies = [item["latency_ms"] for item in model_records]
        summary = {
            "model": model_id(model),
            "model_key": model_slug,
            "cases": len(model_records),
            "status_ok": sum(1 for item in model_records if item["match"]["status"]),
            "triage_ok": sum(1 for item in model_records if item["match"]["triage"]),
            "errors": sum(1 for item in model_records if item["error"]),
            "llm_calls": usage_total.calls,
            "usage": usage_total.to_dict(),
            "usd": usd_total,
            "latency_avg_ms": round(sum(latencies) / len(latencies), 1) if latencies else 0.0,
            "latency_max_ms": max(latencies) if latencies else 0.0,
            "misses": [
                {"event_id": item["event_id"], "expected": item["expected"]["status"], "got": item.get("status")}
                for item in model_records
                if not item["match"]["status"]
            ],
        }
        summary_models.append(summary)
        _agent_markdown(model_dir, model, mode, model_records, summary, pricing, stamp)
        with (model_dir / "trace.jsonl").open("w", encoding="utf-8") as handle:
            for item in model_records:
                handle.write(json.dumps(item, ensure_ascii=False) + "\n")

    index_payload = {
        "schema": "nightshift.openai-eval/1",
        "mode": mode,
        "stage": "agent",
        "started_at": stamp,
        "finished_at": iso_now(),
        "aborted": aborted,
        "case_files": load_labels().get("events", []),
        "prompt_version": PROMPT_VERSION,
        "pricing": {"as_of": pricing.get("as_of"), "source": pricing.get("source")},
        "models": summary_models,
        "paths": {
            "comparison": _rel(out_dir / "COMPARISON.md"),
            "traces": {item["model_key"]: _rel(out_dir / item["model_key"] / "trace.md")
                       for item in summary_models},
        },
    }
    (out_dir / "index.json").write_text(json.dumps(index_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _agent_comparison(out_dir / "COMPARISON.md", mode=mode, models=summary_models, cases=cases,
                      records=records, pricing=pricing, stamp=stamp, aborted=aborted)
    return {"index": index_payload, "out_dir": out_dir}


def _agent_markdown(
    out_dir: Path,
    model: str,
    mode: str,
    records: list[dict],
    summary: dict,
    pricing: dict,
    stamp: str,
) -> Path:
    lines = [
        f"# OpenAI 파이프라인 trace — `{model_id(model)}`",
        "",
        f"- 실행: {stamp} (KST) · 모드: **{mode}** · 이벤트 {len(records)}건",
        f"- 최종 상태 일치: **{summary['status_ok']}/{summary['cases']}** · 게이트 판정 일치: {summary['triage_ok']}/{summary['cases']}",
        f"- 모델 호출: {summary['llm_calls']}회 · 토큰 입력 {summary['usage']['input_tokens']:,} / 출력 {summary['usage']['output_tokens']:,}"
        f" (출처: {summary['usage']['source']})",
        "- 예상 비용: " + (f"**${summary['usd']:.6f}**" if summary.get("usd") is not None else "단가표에 없는 모델"),
        f"- 응답 시간: 평균 {summary['latency_avg_ms'] / 1000:.2f}s · 최대 {summary['latency_max_ms'] / 1000:.2f}s",
        "",
    ]
    if mode != "live":
        lines += [
            "> ⚠️ DRY-RUN: 실제 모델 대신 scripted 정책으로 같은 파이프라인을 돌린 결과입니다.",
            "> 파일 포맷·집계 검증용이며 제출·보고에 쓰지 마세요.",
            "",
        ]
    lines += [
        "| # | 이벤트 | 기대 상태 | 실제 상태 | 게이트 | 검증 | 승인 | 반영 | LLM | 토큰(입/출) | 비용 | 시간 | trace |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for item in records:
        verification = " → ".join(f"{v['verdict']} {v['score']}" for v in item.get("verification", [])) or "—"
        trace = f"[{item['run_id']}]({item['trace_link']})" if item.get("trace_link") else "—"
        lines.append(
            f"| {item['case_index']} | `{item['event_id']}` | {item['expected']['status']} | "
            f"{item.get('status') or '오류'} | {item.get('triage', {}).get('action', '—')}/{item.get('triage', {}).get('code', '—')} | "
            f"{verification} | {item.get('approval') or '—'} | {item.get('effects', 0)} | {item['usage'].get('calls', 0)} | "
            f"{item['usage'].get('input_tokens', 0):,}/{item['usage'].get('output_tokens', 0):,} | "
            f"{('—' if item.get('usd') is None else '$%.6f' % item['usd'])} | {item['latency_ms'] / 1000:.2f}s | {trace} |"
        )
    lines.append("")
    lines.append("## 실행별 요약")
    lines.append("")
    for item in records:
        lines.append(f"### {item['case_index']}. `{item['event_id']}` → {item.get('status') or '오류'}")
        lines.append("")
        if item.get("error"):
            lines.append(f"- 오류: `{item['error']}`")
        if item.get("summary"):
            lines.append(f"- 요약: {item['summary']}")
        if item.get("question"):
            lines.append(f"- 질문: {item['question']}")
        if item.get("approval"):
            lines.append(f"- 사람 결정: {item['approval']}")
        if item.get("trace_link"):
            lines.append(f"- trace: [`{item['run_id']}`]({item['trace_link']})")
        lines.append("")
    path = out_dir / "trace.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _agent_comparison(
    path: Path,
    *,
    mode: str,
    models: list[dict],
    cases: list[dict],
    records: dict[str, list[dict]],
    pricing: dict,
    stamp: str,
    aborted: str | None,
) -> Path:
    lines = [
        "# OpenAI 모델 비교 — 전체 파이프라인 (agent)",
        "",
        f"- 실행: {stamp} (KST) · 모드: **{mode}** · 이벤트 {len(cases)}건 (demo.jsonl 9 + eval_extra.jsonl 1)",
        f"- 단가: {pricing.get('as_of')} · {pricing.get('unit')} · {pricing.get('source')}",
        "- 각 이벤트는 평가 전용 샌드박스(별도 홈·새 데모 저장소)에서 돌았고, 승인·거절은 기준표대로 평가자가 대신했습니다.",
    ]
    if mode != "live":
        lines += ["", "> ⚠️ DRY-RUN: scripted 정책으로 돌린 결과입니다. 실제 모델 결과가 아닙니다."]
    if aborted:
        lines += ["", f"> ⚠️ 중단: {aborted}"]
    lines += [
        "",
        "| 모델 | 최종 상태 일치 | 게이트 판정 일치 | LLM 호출 | 입력 토큰 | 출력 토큰 | 예상 비용 | 평균 시간 | 최대 시간 | 오류 | 불일치 |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for model in models:
        misses = ", ".join(f"`{item['event_id'].split('-')[-1]}` {item['expected']}→{item['got']}" for item in model["misses"]) or "—"
        cost = f"${model['usd']:.6f}" if model.get("usd") is not None else "—"
        lines.append(
            f"| `{model['model']}` | **{model['status_ok']}/{model['cases']}** | {model['triage_ok']}/{model['cases']} | "
            f"{model['llm_calls']} | {model['usage']['input_tokens']:,} | {model['usage']['output_tokens']:,} | {cost} | "
            f"{model['latency_avg_ms'] / 1000:.2f}s | {model['latency_max_ms'] / 1000:.2f}s | {model['errors']} | {misses} |"
        )
    lines += ["", "## 케이스별 상태", ""]
    lines.append("| # | 이벤트 | 기대 | " + " | ".join(f"`{model['model']}`" for model in models) + " |")
    lines.append("|---" * (3 + len(models)) + "|")
    for index, case in enumerate(cases, start=1):
        cells = []
        for model in models:
            record = next(
                (item for item in records[model["model_key"]] if item["event_id"] == case["event"].id), None
            )
            if record is None:
                cells.append("—")
            elif record.get("error"):
                cells.append("오류")
            else:
                mark = "✅" if record["match"]["status"] else "❌"
                cells.append(f"{mark} {record.get('status')}")
        lines.append(
            f"| {index} | `{case['event'].id}` | {case['label'].get('expected_status')} | " + " | ".join(cells) + " |"
        )
    lines.append("")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


# --------------------------------------------------------------------------- docs
EVAL_README = """# OpenAI 실모델 평가 trace

`scripts/run_openai_eval.py` 가 만든 폴더입니다. 스크립트 정책(scripted) 대신 OpenAI 실모델로 같은
케이스를 돌려, 판정이 맞는지·토큰을 얼마나 쓰는지·비용과 응답 시간이 얼마인지 남깁니다.

## 실행

```bash
export OPENAI_API_KEY=...                                   # 또는 볼트에서 주입
python scripts/run_openai_eval.py --dry-run                 # 키 없이 포맷만 검증
python scripts/run_openai_eval.py --live                    # 판정 비교 (10케이스 × 모델)
python scripts/run_openai_eval.py --live --mode both        # + 파이프라인 전체 실행
```

## 폴더 구조

```text
openai-eval/
  latest.json                       마지막 실행 요약(모델·정확도·비용·경로)
  <stamp>-judge/                    게이트 판정 비교
    index.json                      실행 요약(JSON)
    COMPARISON.md                   모델 비교표 + 케이스별 판정
    prompt-system.md                모든 모델·케이스에 쓴 시스템 프롬프트
    <모델>/trace.jsonl              케이스별 한 줄: 프롬프트·응답·토큰·비용·지연
    <모델>/trace.md                 사람이 읽는 표 + 케이스별 원문
  <stamp>-agent/                    파이프라인 전체 실행
    index.json · COMPARISON.md
    <모델>/trace.jsonl · trace.md
    <모델>/runs/<run_id>/trace.md   nightshift 가 남긴 실행 trace 그대로
```

## 케이스

`data/events/demo.jsonl` 9건 + `data/events/eval_extra.jsonl` 1건(내게 할당되지 않은 남의 이슈 → 침묵).
기대 판정과 사람 결정은 `data/eval/labels.json`, 단가는 `data/eval/pricing.json` 에 있습니다.

## 읽는 법

- **정확도**는 (action, code)가 기준표와 모두 같아야 1건으로 셉니다. action 만 맞은 경우는 △로 따로 표시합니다.
- **비용**은 실제 사용 토큰 × OpenAI 목록 단가(1M 토큰 기준)의 상한 추정치입니다. 프롬프트 캐시 할인은 반영하지 않았습니다.
- **토큰 출처**가 `api` 면 응답의 usage 를 그대로 쓴 값이고, `estimate` 면 문자 수로 추정한 값입니다.
- agent 모드의 이벤트는 평가 전용 홈(`work/`)의 새 데모 저장소에서 돌기 때문에 이 저장소의 `runs/`·`state/`·`board/` 는 바뀌지 않습니다.
- 드라이런(`-dryrun`) 폴더는 실제 호출 없이 포맷만 검증한 결과입니다. 인용하지 마세요.
"""


def update_latest(out_dir: Path, stage: str, index_payload: dict, root: Path | None = None) -> None:
    latest_path = (root or OUT_ROOT) / "latest.json"
    latest: dict[str, Any] = {}
    if latest_path.exists():
        try:
            latest = load_json(latest_path)
        except json.JSONDecodeError:
            latest = {}
    latest[stage] = {
        "dir": _rel(out_dir),
        "mode": index_payload["mode"],
        "finished_at": index_payload["finished_at"],
        "models": [
            {
                "model": model["model"],
                "accuracy": f"{model.get('code_ok', model.get('status_ok'))}/{model['cases']}",
                "usd": model.get("usd"),
                "input_tokens": model["usage"]["input_tokens"],
                "output_tokens": model["usage"]["output_tokens"],
            }
            for model in index_payload["models"]
        ],
    }
    latest_path.parent.mkdir(parents=True, exist_ok=True)
    latest_path.write_text(json.dumps(latest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- main
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Nightshift OpenAI 실모델 평가")
    parser.add_argument("--mode", choices=["judge", "agent", "both"], default="judge", help="평가 범위")
    parser.add_argument("--models", default=DEFAULT_MODELS, help="쉼표로 구분한 provider:model 목록")
    parser.add_argument("--live", action="store_true", help="실제 모델을 호출한다 (기본은 dry-run)")
    parser.add_argument("--dry-run", action="store_true", help="키 없이 모의 모델로 포맷만 검증")
    parser.add_argument("--stamp", help="산출물 폴더 이름에 쓸 시각 (기본: 지금)")
    parser.add_argument("--out", help="산출물 루트 (기본: docs/traces/openai-eval)")
    parser.add_argument("--work", help="agent 모드 샌드박스 홈 (기본: .eval/<stamp>)")
    parser.add_argument("--labels", help="기준 이벤트·판정표 (기본: data/eval/labels.json)")
    parser.add_argument("--pricing", help="단가표 (기본: data/eval/pricing.json)")
    parser.add_argument("--max-usd", type=float, default=1.0, help="누적 예상 비용 상한(USD)")
    parser.add_argument("--yes", action="store_true", help="비용 상한을 넘어도 계속한다")
    parser.add_argument("--sleep", type=float, default=0.0, help="호출 사이 대기(초)")
    parser.add_argument("--retries", type=int, default=2, help="호출 실패 재시도 횟수")
    parser.add_argument("--repeat", type=int, default=1, help="케이스당 반복 횟수 (judge 모드, 기본 1)")
    parser.add_argument("--only", help="쉼표로 구분한 이벤트 id 접두/부분 (해당 케이스만 실행)")
    parser.add_argument("--recursion-limit", type=int, default=0,
                        help="agent 모드 LangGraph 스텝 상한 (0이면 nightshift 기본값 80)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.dry_run and args.live:
        raise SystemExit("--live 와 --dry-run 은 함께 쓸 수 없습니다.")
    live = args.live and not args.dry_run
    if live and not os.environ.get("OPENAI_API_KEY"):
        raise SystemExit(
            "OPENAI_API_KEY 가 설정되지 않았습니다. 키를 넣고 다시 실행하거나 --dry-run 으로 포맷을 검증하세요."
        )
    labels = load_labels(Path(args.labels) if args.labels else LABELS_PATH)
    pricing = load_json(Path(args.pricing) if args.pricing else PRICING_PATH)
    cases = load_cases(labels)
    if args.only:
        wanted = [item.strip() for item in args.only.split(",") if item.strip()]
        cases = [case for case in cases if any(token in case["event"].id for token in wanted)]
        if not cases:
            raise SystemExit(f"--only 에 해당하는 케이스가 없습니다: {args.only}")
    models = [item.strip() for item in args.models.split(",") if item.strip()]
    stamp = args.stamp or stamp_now()
    out_root = Path(args.out) if args.out else OUT_ROOT
    work_root = Path(args.work) if args.work else ROOT / ".eval" / stamp

    print(
        f"케이스 {len(cases)}건 (demo 9 + eval_extra 1) · 모델 {', '.join(models)} · 모드 "
        f"{'live' if live else 'dry-run'} · 범위 {args.mode}"
    )
    profile = load_json(ROOT / "data" / "profile" / "default.json")
    policies = load_json(ROOT / "policies" / "intents.json")
    repo = ROOT / "work" / "pulse-ledger"
    if not repo.exists():
        repo = ROOT / "examples" / "pulse-ledger" / "part1"
    system_text = system_prompt(repo, profile, policies)

    if args.recursion_limit:
        os.environ["NIGHTSHIFT_RECURSION_LIMIT"] = str(args.recursion_limit)

    stages: list[str] = ["judge", "agent"] if args.mode == "both" else [args.mode]
    outputs: dict[str, Any] = {}
    for stage in stages:
        mode_tag = "live" if live else "dryrun"
        out_dir = out_root / (f"{stamp}-{stage}" + ("" if live else "-dryrun"))
        if stage == "judge":
            result = run_judge(
                cases,
                models,
                live=live,
                out_dir=out_dir,
                pricing=pricing,
                max_usd=args.max_usd,
                yes=args.yes,
                sleep=args.sleep,
                retries=args.retries,
                system_text=system_text,
                repeat=max(1, args.repeat),
            )
        else:
            result = run_agent(
                cases,
                models,
                live=live,
                out_dir=out_dir,
                work_dir=work_root / stage,
                pricing=pricing,
                max_usd=args.max_usd,
                yes=args.yes,
            )
        outputs[stage] = {"dir": _rel(out_dir), "index": result["index"]}
        update_latest(out_dir, stage, result["index"], out_root)
        if not (OUT_ROOT / "README.md").exists():
            (OUT_ROOT / "README.md").write_text(EVAL_README, encoding="utf-8")

    print("\n== 요약 ==")
    for stage, payload in outputs.items():
        index = payload["index"]
        print(f"[{stage}] {payload['dir']} · 모드 {index['mode']}")
        for model in index["models"]:
            key = "code_ok" if stage == "judge" else "status_ok"
            accuracy = f"{model[key]}/{model['cases']}"
            cost = "—" if model.get("usd") is None else f"${model['usd']:.6f}"
            print(
                f"  {model['model']:<14} 정확도 {accuracy:<6} 토큰 "
                f"{model['usage']['input_tokens']:,}/{model['usage']['output_tokens']:,} 비용 {cost} "
                f"응답 평균 {model['latency_avg_ms'] / 1000:.2f}s"
            )
        print(f"  비교표: {payload['dir']}/COMPARISON.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
