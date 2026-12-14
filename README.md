# 🌙 Nightshift

> **2026 LangChain Personal Agent Hackathon 출품작**
> - 작품명: **Nightshift**
> - 팀명: **kdkrkwhr**

**저장소 이벤트를 대신 처리하는 개인 에이전트** — LangChain **Deep Agents** 를 판단 엔진으로,
제가 만든 **SpecForge**(스펙 검증기)와 **Agent Hub**(칸반·작업지시서)를 손발로 붙였습니다.

> **English** — Nightshift is a personal agent that handles repository events (issues, commits,
> teammate spec drafts) without being asked. A LangChain Deep Agent reads the actual repository,
> drafts a task spec, loops it through my SpecForge verifier until it passes, prepares an Agent Hub
> work order, and stops for human approval before anything outside its sandbox changes. Nothing is
> pushed: the PR step is an explicit dry-run draft. Runs offline with a scripted policy, or with a
> real model by setting `NIGHTSHIFT_MODEL`.

```
이벤트 도착 → 무개입 게이트 → Deep Agent(읽기 → 스펙 → 검증 루프) → 사람 승인 → 외부 반영 → Trace
              (침묵/보류)                                    (승인/거절)
```

---

## 1. 왜 또 하나의 챗봇이 아닌가

에이전트에게 일을 맡기려면 매번 채팅을 열어 상황을 설명해야 합니다. 그런데 실제 업무는
**묻지 않아도 도착합니다** — 동료의 이슈, 움직이는 커밋, 다른 에이전트가 만든 스펙 초안.
Nightshift 는 그 지점을 맡습니다.

- **묻지 않아도 시작한다.** 이벤트(이슈·커밋·스펙 초안)를 받으면 스스로 판단을 시작합니다.
- **근거 없이 쓰지 않는다.** 스펙의 모든 주장은 저장소 원문 `path:line` 이거나, 반증 방법이 적힌 가정입니다.
- **통과 못 하면 넘기지 않는다.** 제가 쓰던 SpecForge 검증기를 그대로 돌려 `PASS` 를 받아야 인계합니다(최대 3회).
- **바깥은 제가 정한다.** 저장소·보드·PR 은 승인 후에만. 승인은 나중에, 다른 프로세스에서 해도 이어집니다.

## 2. 심사 요건 대응

| 요건 | 구현 | 확인 위치 |
|---|---|---|
| 핵심 작업에 **LangChain Deep Agents** + 읽기 도구 1개 이상 | `create_deep_agent()` 로 그래프 구성, 도구 12개 중 6개가 읽기 전용(`repo_scan`, `repo_read`, `repo_grep`, `repo_git_log`, `history_read`, `board_read`) — 원문과 **이전 실행 상태**를 조회 | `src/nightshift/agent/build.py`, `src/nightshift/tools.py` |
| **이벤트 1개 이상 수신** | JSONL 이벤트 스트림 재생(웹훅 리스너가 append 하는 형식). 9개 이벤트, 이슈·코멘트·커밋·스펙 초안·웹훅 재전송·야간 도착 | `data/events/demo.jsonl`, `src/nightshift/events.py` |
| **바로 쓸 수 있는 결과물** | SpecForge 검증 100/100 스펙 + Agent Hub 작업지시서 카드 + PR 초안(dry-run) | `runs/*/staging/specs/*.md`, `board/cards/*.md`, `outbox/*.json` |
| **무개입 · 승인 후 실행 · 승인 거절** | 무개입 2건(중복·기존 기능), 승인 2건(실행 완료), 거절 1건(반영 0), 보류 2건(질문/권한 밖) | 아래 표, `docs/samples/` |
| **핵심 실행 기록 5건 이상 + 상세 Trace** | 9건. 실행마다 `trace.json`(전체 메시지·도구 인자·검증 결과·승인·sha256 변화) + `trace.md` | `runs/<run_id>/trace.*`, `docs/TRACES.md` |
| **개인화 (선호·이력·목표)** | 프로필이 **실행 여부·카드 레인·스펙 상세·검증 모드**를 바꾸고, 거절이 이력으로 바뀌어 다음 유사 요청을 보류. 목표는 스펙에 표시 | §4, `data/profile/*.json`, `src/nightshift/profile.py` |
| **제출물 초안** | README, 예제 데이터, 재현 스크립트(`scripts/demo.sh`), 설명서 [`docs/DESIGN.md`](docs/DESIGN.md) 와 PDF [`docs/Nightshift_설명서_kdkrkwhr.pdf`](docs/Nightshift_설명서_kdkrkwhr.pdf) (5쪽), **제출 요건 대응표 [`docs/SUBMISSION.md`](docs/SUBMISSION.md)**, 3분 데모 시나리오(`docs/DEMO_SCRIPT.md`) | 이 저장소 |

## 3. 실제 실행 기록 (9건, 전부 이 저장소에서 재현 가능)

실행별 상세 trace 는 [`docs/traces/`](docs/traces/README.md) 에 9건 모두 들어 있습니다(도구 인자·결과, 검증 시도, 승인 결정, sha256 변화).
아래는 그중 어떤 사례가 있는지 보여 주는 표입니다.

| # | 이벤트 | 게이트 판단 | 결과 | 검증 | 외부 반영 |
|---|---|---|---|---|---|
| 1 | 이슈: 부분 환불 요청 | act / 실행 가능 | **승인 → 실행** | PASS 100 | 스펙 적용, 카드 NS-001, PR 초안 |
| 2 | 이슈: 송금 취소 API 문의 | silence / **이미 구현됨** (`service.py:52`) | **침묵** (모델 호출 0) | — | 없음 |
| 3 | 코멘트: 스펙 정정 요구 | act / 실행 가능 | **승인 → 실행** | **FAIL 88 → PASS 100** | 스펙 v2 적용, 카드 NS-002 |
| 4 | 동료 스펙 초안 도착 | act / 검토 필요 | **승인 거절** (+이력 학습) | PASS 100 | **없음** (보드·저장소 불변) |
| 5 | 이슈: "정산 로직 개선" | hold / **범위 불명** | **보류** + 질문 1개 | — | 없음 |
| 6 | 커밋: requirements 변경 | act / **보호 파일 포함(위험 high)** | **보류(권한 밖)** | PASS 100 | 없음 |
| 7 | 같은 이슈 재전송(웹훅 재시도) | silence / **중복 지문** → run 1 | **침묵** | — | 없음 |
| 8 | 밤 23:10 도착한 스키마 재검토 | hold / **조용한 시간** (선호) | **보류** (모델 호출 0) | — | 없음 |
| 9 | 다음 날 같은 유형 재요청 | hold / **거절 이력** (run 4 인용) | **보류** (모델 호출 0) | — | 없음 |

승인은 데모에서도 매번 **별도 프로세스**에서 일어납니다(`run` → 프로세스 종료 → `approve`).
그래서 "몇 시간 뒤 승인"도 실제로 이어집니다 — 상태는 Python 메모리가 아니라 LangGraph
`SqliteSaver` 체크포인트에 있습니다.

## 4. 개인화 — 선호 · 이력 · 목표

`data/profile/default.json` 은 김동기 님의 설정입니다. 같은 이벤트도 이 파일이 바뀌면 다르게 동작합니다.

| 무엇 | 어떻게 행동이 바뀌나 |
|---|---|
| **선호** `quiet_hours` | 22:00–08:00 에 도착한 요청은 모델을 부르지 않고 대기열로 보냅니다 (이벤트 8) |
| **선호** `spec_detail: compact` | 가정 2개·Open questions 생략으로 더 짧은 스펙 |
| **선호** `default_lane` / `assignee` | 승인 후 카드가 `planned`/`coding-agent` 대신 `inbox`/`codex` 로 |
| **선호** `verify_mode` | `strict`(경고도 실패) ↔ `plain` |
| **이력** | 거절한 유형은 같은 이유가 바뀌기 전까지 다시 준비하지 않습니다 (이벤트 4 → 이벤트 9) |
| **목표** | 스펙 첫머리에 "정렬된 목표"로 표시 |

```bash
# 같은 이벤트, 다른 프로필 — 밤에 도착해도 바로 진행하고, 카드는 인박스로, 스펙은 짧게
PYTHONPATH=src python3 -m nightshift.cli --profile data/profile/compact.json run evt-2026-12-14-008
```

거절이 이력이 되는 지점은 `state/ledger.json` 의 `learned_rejections` 입니다. 이벤트 9 의 게이트 근거에
"2026-12-14 에 거절 (run …, 사유: …)" 가 그대로 인용됩니다.

## 5. 빠른 시작

```bash
# 0) 의존성
python3 -m venv .venv && source .venv/bin/activate
pip install -e .              # 또는: pip install -r requirements.txt && export PYTHONPATH=src

# 1) 검증기 원본(SpecForge) 클론 — Nightshift 는 이 스크립트를 그대로 실행합니다
git clone --depth 1 https://github.com/kdkrkwhr/specforge.git refs/specforge

# 2) 데모 대상 저장소 생성 + 9개 이벤트 전체 재생
bash scripts/demo.sh

# 또는 한 번에 (한 프로세스, 결정 JSON 사용)
python -m nightshift.cli run --all --decisions data/decisions/demo.json
```

`demo.sh` 가 만드는 것:

```
work/pulse-ledger/specs/2026-12-14-partial-refund.md      ← 승인 후 적용된 스펙
work/pulse-ledger/specs/2026-12-14-partial-refund-v2.md   ← 정정 반영 스펙(FAIL→PASS)
board/board.json, board/cards/NS-001.md, NS-002.md        ← Agent Hub 작업지시서
outbox/pr-run-*.json                                      ← PR 초안 (dry_run: true, push 없음)
runs/<run_id>/trace.md, trace.json                        ← 실행 기록 + 상세 trace
docs/TRACES.md                                            ← 7건 요약 표
```

## 6. 실제 LLM 으로 돌리기

도구·검증기·승인 게이트·trace 는 그대로 두고 "판단하는 주체"만 바꿉니다.

```bash
export NIGHTSHIFT_MODEL=anthropic:claude-sonnet-4-5
export ANTHROPIC_API_KEY=...
python -m nightshift.cli setup --reset
python -m nightshift.cli run evt-2026-12-14-001        # 사람 승인 대기에서 멈춤
python -m nightshift.cli approve evt-2026-12-14-001    # 이어서 실행
```

LangSmith 추적도 환경변수만으로 켜집니다: `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`,
`LANGSMITH_PROJECT=nightshift-hackathon`. (키가 없어도 아래 trace 는 항상 남습니다.)

## 7. 구조

```
src/nightshift/
  triage.py            무개입 게이트: 중복/기존 기능/범위 불명/조용한 시간/거절 이력을 모델 호출 전에 판정
  profile.py           사용자 프로필(선호·목표·이력 창) 로딩과 조용한 시간 판정
  events.py            JSONL 이벤트 스트림, 지문(fingerprint) 계산
  agent/build.py       create_deep_agent(...) — 도구·샌드박스·승인 게이트·체크포인터
  agent/policy.py      시뮬레이션 모드의 스크립트 정책(도구 결과에 반응)
  agent/model.py       scripted ↔ 실제 모델(init_chat_model) 전환
  tools.py             읽기 6 · 작성 2 · 승인 필요 3 · finish 1
  authoring/spec.py    SpecForge 형식 스펙 렌더러(가드레일·검증 명령은 스캔에서 가져옴)
  bridge/specforge.py  scan_context.py / verify_spec.py 실행 래퍼
  bridge/agenthub.py   칸반 보드(JSON + 카드 md), 카드 스키마는 Agent Hub 작업 모델을 따름
  runner.py            triage → 그래프 실행 → interrupt → 승인 resume → trace
  trace.py, report.py  상세 trace(JSON/MD)와 요약 표
data/events, data/inbox, data/decisions   예제 이벤트·첨부·사람 결정
data/profile/default.json, compact.json    사용자 개인 설정 두 가지(같은 이벤트, 다른 결과)
examples/pulse-ledger                     데모 대상 저장소(파트별 커밋으로 git 이력 생성)
scripts/make_demo_repo.py, scripts/demo.sh
docs/DESIGN.md, docs/DEMO_SCRIPT.md, docs/TRACES.md, docs/samples/
tests/                                   34개 테스트
```

## 8. 안전 경계

| 경계 | 어떻게 |
|---|---|
| 모델은 저장소를 **읽기만** 한다 | 읽기 도구는 `safe_path()` 로 저장소 밖 경로·`.git`·lock 외부를 거부. 쓰기 도구는 실행별 스테이징 디렉터리(`FilesystemBackend`)에만 쓴다 |
| 바깥 반영은 **승인 후** | `apply_spec`·`publish_card`·`prepare_pull_request` 는 `interrupt_on` 등록 → LangGraph `interrupt` 로 정지, `Command(resume=...)` 로만 진행 |
| 검증 없이는 인계 불가 | `apply_spec` 이 `PASS` 기록을 확인. 없으면 도구가 거절 |
| **push 하지 않는다** | PR 은 `outbox/pr-*.json` 초안(`dry_run: true`)뿐. 브랜치 생성·push 코드가 없다 |
| 보호 파일 | 스펙에 lock/`requirements` 직접 수정 지시가 있으면 검증기가 FAIL. lock 은 `uv lock` 경로만 제안 |
| 무개입 | 중복·기존 기능·범위 불명은 모델을 부르지 않거나(침묵) 질문 하나만 남긴다(보류) |

## 9. 검증

```bash
python -m pytest -q          # 34 passed
python -m nightshift.cli doctor
```

테스트는 임시 워크스페이스에서 데모 저장소를 새로 만들어 9개 이벤트를 순서대로 재생하고,
승인/거절 분기와 "거절 시 저장소·보드가 변하지 않음"까지 검사합니다.

## 10. 한계

- 시뮬레이션 모드는 **정해진 정책**이 도구 호출을 재생합니다(검증기 결과에 반응해 스스로 고칩니다).
  실제 추론 품질은 `NIGHTSHIFT_MODEL` 로 모델을 붙였을 때의 이야기이고, 이 저장소는 그 교체 지점을 제공합니다.
- Agent Hub 는 카드 스키마와 파일 보드로 연결했습니다. 실제 배포에서는 `bridge/agenthub.py` 의
  페이로드를 Agent Hub 파이프라인 엔드포인트로 보내면 됩니다.
- GitHub push·PR 생성은 의도적으로 넣지 않았습니다(승인 이후에도 사람이 실행).

## 11. 크레딧

- **팀명 kdkrkwhr** · **작품명 Nightshift** — 2026 LangChain Personal Agent Hackathon 출품작

- [SpecForge](https://github.com/kdkrkwhr/specforge) — 스캔·검증기 원본(MIT)
- [Agent Hub](https://github.com/kdkrkwhr/agent-hub) — 칸반/작업지시서 모델
- [LangChain Deep Agents](https://docs.langchain.com/oss/python/deepagents) · [LangGraph](https://langchain-ai.github.io/langgraph/)

MIT License.
