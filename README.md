# 🌙 Nightshift

**나에게 할당되거나(`assignee == me`) `@멘션`으로 걸린 이슈만 골라, 밤새 스펙까지 만들어 두는 개인 에이전트입니다.** 판단은 LangChain Deep Agents 가 하고, 손발은 제가 쓰던 SpecForge 검증기와 Agent Hub 작업지시서를 그대로 붙였습니다.

[![tests](https://github.com/kdkrkwhr/nightshift/actions/workflows/tests.yml/badge.svg)](https://github.com/kdkrkwhr/nightshift/actions/workflows/tests.yml)
[![python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)

2026 LangChain Personal Agent Hackathon 출품작 · 작품명 **Nightshift** · 팀 **kdkrkwhr** · [저장소](https://github.com/kdkrkwhr/nightshift)

**English**: Nightshift is a personal agent for the work that is actually yours. It watches a JSONL event
stream (what a webhook appends) and keeps only the events where `assignee == me` or I am `@mentioned`;
everything else is dropped before a model is called. For the ones that are mine, a LangChain Deep Agent
reads the real repository, drafts a task spec, loops it through the SpecForge verifier until it passes,
prepares an Agent Hub work order, and stops for human approval before anything outside its sandbox
changes. It never pushes: the PR step is a dry-run draft.

---

![Nightshift 아키텍처: Event → Triage gate → Deep Agent → Human approval, 모든 실행은 Trace 로 기록](docs/assets/architecture.png)

*이벤트가 무개입 게이트로 들어가고, 그 첫 관문이 본인 타겟팅(`assignee == me` / `@mention`)입니다. 통과한 요청은 Deep Agent 가 스펙을 쓰고 SpecForge 검증을 통과한 뒤, 사람이 승인하기 전에는 저장소·보드·PR 초안이 바뀌지 않습니다. 모든 실행은 Trace 로 남습니다.*

## The problem

에이전트에게 일을 맡기려면 매번 채팅을 열어 상황을 설명해야 합니다. 그런데 내 일은 묻지 않아도 도착합니다.
동료가 나에게 할당한 이슈, 나를 부르는 코멘트, 다른 에이전트가 넘긴 스펙 초안입니다.
저장소 이벤트 스트림에는 내 일이 아닌 것도 같이 흐르고, 남의 이슈까지 처리하는 에이전트는 알림이 아니라 소음입니다.

채팅 에이전트는 이 지점에서 실패합니다. 없는 파일을 인용한 스펙을 쓰고, 검증 없이 완료라고 보고하고,
사람이 보지 않은 변경을 저장소에 반영합니다. Nightshift 는 **내 일의 범위를 먼저 자르고**, 그다음 세 가지를 구조로 막습니다.

## How it works

1. **나에게 걸린 것만 봅니다.** 첫 관문은 본인 타겟팅입니다. `data/profile/default.json` 의 `user.handle`(`@kdkrkwhr`)과 이벤트를 비교해, `payload.assignees`/`assignee` 에 내 핸들이 있으면 `assignee == me`, 요청 본문이나 `payload.mentions` 에 `@내핸들` 이 있으면 `@mention` 으로 통과시킵니다. 둘 다 아니면 모델을 부르지 않고 `silence(not_targeted_to_me)` 로 끝냅니다.
2. **묻지 않아도 시작합니다.** 통과한 이벤트는 무개입 게이트가 중복, 이미 있는 기능, 범위 불명, 조용한 시간, 거절 이력을 모델 호출 전에 판정합니다.
3. **근거 없이는 쓰지 않습니다.** 스펙의 모든 주장은 저장소 원문 `path:line` 이거나 반증 방법이 적힌 가정이고, SpecForge 검증기가 `PASS` 를 줄 때까지(최대 3회) 고칩니다.
4. **바깥은 승인 후에만 건드립니다.** `apply_spec`, `publish_card`, `prepare_pull_request` 는 LangGraph `interrupt` 로 멈춥니다. 승인은 몇 시간 뒤 다른 프로세스에서 해도 `SqliteSaver` 체크포인트로 이어집니다.
5. **아무것도 push 하지 않습니다.** PR 은 `dry_run: true` 초안이고, 브랜치 생성과 push 코드는 저장소에 없습니다.

```python
# src/nightshift/triage.py — 모델을 부르기 전에 내 일인지부터 본다
handle = my_handle(profile)                  # "@kdkrkwhr" → "kdkrkwhr"
if handle and not targeting(event, handle):
    return TriageResult(action="silence", code="not_targeted_to_me", reason=…)
```

`targeting()` 은 `@` 와 대소문자를 무시하고(`@KimDongGi` == `kimdonggi`), `@kdkrkwhr2` 처럼 다른 핸들은 멘션으로 치지 않습니다. 핸들을 비워 두면 이 필터는 꺼지고 모든 이벤트를 상대로 판단합니다. 통과한 실행의 trace 에는 `대상: 나에게 걸린 이벤트 (assignee)` 처럼 근거가 남습니다.

## Architecture

읽기 도구 6개(`repo_scan`, `repo_read`, `repo_grep`, `repo_git_log`, `history_read`, `board_read`)로 원문과 이전 실행 상태를 조회하고, 스펙 작성과 검증 루프를 거쳐 Agent Hub 카드와 PR 초안까지 만듭니다. 도구 구성과 게이트 판정·승인 배치까지 담은 상세 아키텍처는 [`docs/DESIGN.md`](docs/DESIGN.md) §3, 게이트 규칙 표는 §5에 있습니다.

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -e .
git clone --depth 1 https://github.com/kdkrkwhr/specforge.git refs/specforge   # 검증기 원본
bash scripts/demo.sh                                                           # 9개 이벤트 전체 재생
```

데모는 대상 저장소 `work/pulse-ledger` 를 만들고 9개 이벤트를 재생합니다. 9개 모두 김동기 님에게 할당되거나 멘션된 이벤트이고, 승인과 거절은 `run` 프로세스가 끝난 뒤 `approve`·`reject` 를 따로 실행해 이어 붙이므로 사람이 개입하는 지점이 그대로 드러납니다. 테스트는 `python -m pytest -q` 로 54개가 돕니다.

판단 주체만 실제 모델로 바꾸려면 환경변수를 줍니다. 도구, 검증기, 승인 게이트, trace 는 그대로입니다.

```bash
export NIGHTSHIFT_MODEL=anthropic:claude-sonnet-4-5
export ANTHROPIC_API_KEY=...
python -m nightshift.cli setup --reset
python -m nightshift.cli run evt-2026-12-14-001     # 사람 승인 대기에서 멈춥니다
python -m nightshift.cli approve evt-2026-12-14-001
```

## See it work

정정 이벤트 하나를 그대로 가져왔습니다([`docs/traces/run-20261214-175915-003/trace.md`](docs/traces/run-20261214-175915-003/trace.md)).

```text
verify_spec   attempt 1 → {"verdict": "FAIL", "score": 88, "error_count": 1}   # 없는 경로 4개
repo_grep     "api_v2|v2" → {"count": 0, "hits": []}
verify_spec   attempt 2 → {"verdict": "PASS", "score": 100, "error_count": 0}
interrupt     사람 승인 대기: apply_spec, publish_card, prepare_pull_request
decision      approve → 스펙 v2 적용 · 카드 NS-002 · PR 초안(dry_run)
```

이 기록은 본인 타겟팅을 넣기 전에 찍은 실행본이라, 지금 코드로 같은 요청을 돌리면 첫 줄에 게이트 판정이 한 줄 더 붙습니다. 이벤트 003 은 나를 `@kdkrkwhr` 로 부른 코멘트라 `대상: 나에게 걸린 이벤트 (mention)` 으로 통과합니다.

거절은 다음 요청까지 바꿉니다. 이벤트 004 는 승인 대기 끝에 사람이 거절해 반영이 0건이었고, 다음 날
같은 유형(이벤트 009)은 그 기록을 인용해 스펙을 다시 만들지 않고 보류했습니다. 이미 구현된 기능을 묻는
이벤트 002 는 모델 호출 없이 침묵했습니다(`work/pulse-ledger/src/pulse_ledger/service.py:52`). 9건 전체는
[`docs/TRACES.md`](docs/TRACES.md) 와 [`docs/traces/`](docs/traces/README.md) 에 있습니다.

### 실제 모델로 돌린 기록

`scripts/run_openai_eval.py` 는 같은 10건(데모 9건 + 내게 할당되지 않은 남의 이슈 1건)을 OpenAI 실모델로 돌려
판정 정확도·토큰·비용·응답 시간을 비교하고, `docs/traces/openai-eval/` 에 JSONL·마크다운 trace 를 남깁니다.

```bash
python scripts/run_openai_eval.py --dry-run                                      # 키 없이 포맷 검증
python scripts/run_openai_eval.py --live --repeat 3                              # 판정 비교
export NIGHTSHIFT_RECURSION_LIMIT=30                                             # 선택: 스텝 상한
python scripts/run_openai_eval.py --live --mode agent --models openai:gpt-4o-mini
```

2026-12-16 측정에서 판정을 모델에 그대로 맡기면 케이스 과반 기준 gpt-4o 7/10, gpt-4o-mini 5/10 이었고,
같은 10건을 결정적 게이트로 돌리면 10/10 입니다. 파이프라인 전체를 실모델로 돌린 실행에서는 두 모델 모두 10건 중 5건을
게이트가 모델 호출 없이(토큰 0) 끝냈고, 스펙 작성·SpecForge 검증·승인 게이트는 gpt-4o 7/10, gpt-4o-mini 6/10 에서 그대로 동작했습니다.
케이스별 표와 해석은 [`docs/OPENAI_EVAL.md`](docs/OPENAI_EVAL.md) 에 있습니다.

## Project layout

```text
src/nightshift/
  triage.py, profile.py              본인 타겟팅(assignee == me / @mention), 무개입 게이트, 프로필 로딩
  events.py                          JSONL 이벤트 스트림·작업 지문
  agent/build.py, policy.py          create_deep_agent(...), 샌드박스·승인 게이트·정책
  tools.py                           읽기 6 · 작성 2 · 승인 필요 3 · finish 1
  runner.py                          targeting → triage → 그래프 실행 → interrupt → 승인 resume → trace
data/, examples/, scripts/           예제 이벤트·프로필, 데모 대상 저장소, 데모 재생 스크립트
docs/                                DESIGN.md · SUBMISSION.md · DEMO_SCRIPT.md · traces/ · samples/
tests/                               54개 테스트
```

## Safety & limits

| 경계 | 내용 |
|---|---|
| 내 일이 아니면 시작하지 않습니다 | 프로필 핸들에 할당·멘션되지 않은 이벤트는 모델을 부르지 않고 `not_targeted_to_me` 로 끝납니다. 남의 이슈를 대신 판단하지 않습니다. |
| 모델은 저장소를 읽기만 합니다 | 읽기 도구는 `safe_path()` 로 저장소 밖 경로와 `.git` 을 거부하고, 쓰기는 실행별 스테이징 디렉터리에만 합니다. |
| 바깥 반영은 승인 후입니다 | `apply_spec`, `publish_card`, `prepare_pull_request` 는 `interrupt_on` 등록 도구라 `Command(resume=...)` 없이는 진행하지 않습니다. |
| 검증 없이는 인계하지 않습니다 | `apply_spec` 이 SpecForge `PASS` 기록을 확인하고, 없으면 도구가 거절합니다. |
| push 하지 않습니다 | PR 은 `outbox/pr-*.json` 초안뿐입니다. lock 이나 `requirements` 를 직접 고치는 지시는 검증기가 FAIL 로 막습니다. |
| 시뮬레이션 모드의 한계 | 기본 실행은 정해진 정책이 도구를 재생합니다. 실제 추론 품질은 `NIGHTSHIFT_MODEL` 로 모델을 붙였을 때의 이야기이고, 이 저장소는 그 교체 지점을 제공합니다. |

Agent Hub 는 카드 스키마와 파일 보드로 연결했습니다. 실제 배포에서는 `bridge/agenthub.py` 의 페이로드를 Agent Hub 파이프라인 엔드포인트로 보내면 됩니다.

## Docs & license

설계와 배경은 [`docs/DESIGN.md`](docs/DESIGN.md), 제출용 요약본은 PDF [`docs/Nightshift_설명서_kdkrkwhr.pdf`](docs/Nightshift_설명서_kdkrkwhr.pdf) 에 있습니다. 2분 40초 데모 영상은 [`docs/Nightshift_데모_kdkrkwhr.mp4`](docs/Nightshift_데모_kdkrkwhr.mp4) 이고, 제출물 5가지가 어디 있는지는 [`docs/SUBMISSION.md`](docs/SUBMISSION.md), 3분 데모 시나리오는 [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md), 산출물 예시는 [`docs/samples/`](docs/samples/README.md) 에 정리했습니다.

크레딧은 제가 만든 두 도구에서 왔습니다. [SpecForge](https://github.com/kdkrkwhr/specforge) 는 스캔과 검증기 원본(MIT)이고, [Agent Hub](https://github.com/kdkrkwhr/agent-hub) 는 칸반과 작업지시서 모델입니다. 판단 엔진은 [LangChain Deep Agents](https://docs.langchain.com/oss/python/deepagents) 와 [LangGraph](https://langchain-ai.github.io/langgraph/) 입니다.

MIT License © 2026 kdkrkwhr
