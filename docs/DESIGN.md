# Nightshift — 설계 문서 (초안, 10쪽 이내)

> 2026 LangChain Personal Agent Hackathon 출품용 — **작품명: Nightshift**, **팀명: kdkrkwhr**.
> 이 문서는 "무엇을, 왜 이렇게 만들었는지"만 적습니다.
> 실행 방법과 결과 표는 `README.md`, 3분 시연은 `docs/DEMO_SCRIPT.md` 에 있습니다.

## 0. 한 줄 요약

이슈·커밋·스펙 초안 같은 **저장소 이벤트**가 도착하면, LangChain **Deep Agent** 가 저장소 원문을
읽고 → **SpecForge** 검증기를 통과하는 작업 스펙을 만들고 → **Agent Hub** 칸반에 작업지시서를
준비한 뒤 → **바깥을 바꾸는 모든 행동 앞에서 사람 승인을 기다리는** 개인 에이전트.

## 1. 문제 정의

에이전트에게 일을 맡기는 비용은 "일"이 아니라 "설명"에서 발생한다. 매번 채팅을 열어
"어느 저장소의 어떤 파일이 문제이고, 무엇을 검증해야 하는지"를 다시 말해야 한다. 한편 실제
작업은 묻지 않아도 도착한다 — 동료가 이슈를 올리고, CI 가 커밋을 밀고, 다른 에이전트가 스펙
초안을 보낸다.

그래서 이 프로젝트의 목표는 "더 똑똑한 채팅"이 아니라 **문지방이 낮은 대신 경계가 분명한 실행자**다.

- 묻지 않아도 시작한다 (이벤트 구동).
- 근거 없이 쓰지 않는다 (저장소 원문 + 검증기).
- 사람 손이 필요한 지점을 정확히 안다 (승인 게이트, 무개입, 보류).

## 2. 사용자 시나리오 — 하루

1. 09:05 동료가 이슈를 올린다: "부분 환불 기능이 필요합니다".
2. Nightshift 가 저장소를 읽고(`service.py`, `docs/architecture.md`) 부분 반전이 없다는 근거를 찾아
   스펙을 쓴다. SpecForge 검증 `PASS 100/100`. 저장소·보드·PR 초안 반영 직전에서 멈춘다.
3. 17:40 사용자가 퇴근길에 승인한다. **다른 프로세스**에서 실행이 이어져 스펙이 적용되고
   Agent Hub 카드 NS-001 이 생긴다. PR 은 초안(dry_run)만 남는다.
4. 11:12 같은 이슈에 정정 코멘트가 온다: 금액 인자 필수, v2 라우터 분리. Nightshift 가 1차 스펙을
   읽고 수정하지만, 첫 초안은 없는 파일 `api_v2.py` 를 수정 대상으로 적는다. 검증기가 `FAIL 88/100`
   으로 잡고, 에이전트는 그 실패 목록을 근거로 `[NEW]` 를 붙여 `PASS 100/100` 으로 고친다.
5. 13:40 동료가 응답 스키마를 줄이는 스펙 초안을 보낸다. 형식 검증은 통과하지만 `AGENTS.md` 의
   v1 필드 동결 규칙과 충돌한다. 에이전트는 그 사실을 카드 메모에 적고 승인을 요청한다. 사용자는
   **거절**하고, 저장소·보드에는 아무 변화가 없다.
6. 15:02 "정산 로직 좀 개선해 주세요" — 범위를 특정할 수 없으므로 추측 대신 질문 하나만 남긴다.
7. 16:20 requirements 만 바뀐 커밋 — 보호 파일이 걸린 변경이라 스펙만 준비하고 **배포는 권한 밖**으로
   보류한다.
8. 16:44 같은 이슈가 웹훅 재시도로 다시 온다 — 같은 지문이므로 **모델을 부르지 않고** 침묵한다.
9. 23:10 응답 스키마 재검토 요청이 밤에 도착한다. 프로필의 조용한 시간(22:00–08:00)이라 **모델 호출 없이
   보류**하고 대기열로 넘긴다.
10. 다음 날 09:20 다른 사람이 같은 유형을 다시 올린다. 사용자가 어제 거절한 유형이라는 **이력** 때문에
    스펙을 다시 만들지 않고, 거절 사유를 인용해 한 번 더 확인한다.

## 3. 아키텍처

```
 event stream (JSONL / webhook)
        │
        ▼
 ┌─────────────────────┐   silence / hold  ┌──────────────────────────┐
 │ triage (무개입 게이트)│──────────────────▶│ trace 기록 후 종료        │
 └─────────┬───────────┘                   └──────────────────────────┘
           │ act
           ▼
 ┌─────────────────────────────────────────────────────────────────────┐
 │ Deep Agent (create_deep_agent)                                      │
 │  ├ 읽기 도구: repo_scan·repo_read·repo_grep·repo_git_log·            │
 │  │            history_read(이전 실행)·board_read                     │
 │  ├ 작성 도구: draft_spec → staging, verify_spec(SpecForge)           │
 │  └ 승인 필요: apply_spec·publish_card·prepare_pull_request          │
 │                                                                     │
 │  FilesystemBackend(staging)  ·  SqliteSaver(checkpoint)             │
 │  HumanInTheLoopMiddleware(interrupt_on=승인 필요 도구)               │
 └─────────┬───────────────────────────────────────────────────────────┘
           │ interrupt(승인 요청)
           ▼
   approve / reject  ──(Command.resume)──▶ 실행 재개 또는 무변화 종료
           │
           ▼
   effects(sha256 전/후) + trace.json/md
```

핵심은 **경계가 코드 구조에 새겨져 있다**는 점이다. 모델은 저장소를 읽을 수 있지만 쓸 수 없고,
쓸 수 있는 곳은 실행별 스테이징뿐이며, 바깥 세 개의 도구는 그래프가 인터럽트 없이는 실행하지 않는다.

## 4. 왜 Deep Agents 인가

| 필요한 것 | Deep Agents 가 주는 것 | 이 프로젝트에서의 사용 |
|---|---|---|
| 도구를 골라 스스로 여러 턴 도는 루프 | `create_deep_agent(model, tools=...)` | 12개 도구(읽기 6 / 작성 2 / 승인 3 / 선언 1)를 한 그래프로 |
| 사람 승인 지점 | `interrupt_on={"apply_spec": {...}}` + 체크포인터 | 승인 3개 도구를 배치로 한 번에 멈춤, `Command(resume={"decisions":[...]})` 로 재개 |
| 실행 격리 | `FilesystemBackend(root_dir=staging)` | 초안·스펙은 스테이징에만. 밖은 승인 후 |
| 재시작 가능성 | LangGraph 체크포인트(Sqlite) | 승인은 몇 시간 뒤, 다른 프로세스에서 |
| 서브에이전트·압축·todo 등 미들웨어 | 기본 제공 | 이번 범위에서는 직접 쓰지 않고, 서브에이전트로 확장 가능(§15) |

대안(직접 LangGraph StateGraph 작성)과 비교했을 때, 이 프로젝트가 필요로 하는 것의 대부분이
이미 미들웨어로 존재했습니다. 특히 승인 인터럽트와 파일시스템 백엔드가 그대로 "경계"가 되어
주었기 때문에, 남는 복잡도를 검증 루프와 이벤트 게이트에 쓸 수 있었습니다.

## 5. 무개입 게이트 — 모델을 부르기 전에 결정한다

에이전트의 비용은 토큰만이 아니라 **불필요한 행동**이다. 그래서 판단을 두 층으로 나눴습니다.

| 규칙 | 판단 | 근거 |
|---|---|---|
| R1 중복 지문 | silence `duplicate_fingerprint` / `approval_pending` | `fingerprint = hash(종류, 저장소, 이슈번호, 정규화 요청문)` — 웹훅 재전송은 id 가 달라도 같은 지문 |
| R2 이미 있는 기능 | silence `capability_already_present` | 의도 사전(`policies/intents.json`)의 심볼을 저장소에서 `def`/`class` 로 탐색, 찾으면 `path:line` 을 근거로 남김 |
| R3 새 커밋 없음 | silence `no_new_commit` | 마지막으로 처리한 head 와 비교 |
| R4 범위 불명 | hold `underspecified_request` | 의도 매칭 실패 → 모델을 "질문 생성기"로만 사용 |
| R5 보호 파일 포함 | act + `risk=high` | `files_changed` 가 lock/`requirements`/`.env` 패턴과 일치 |

R1~R3 은 **모델 호출 없이** 끝나고, 그 사실도 trace 에 근거와 함께 남습니다. 무개입은 "아무것도
안 함"이 아니라 "안 하기로 한 판단"입니다.

## 6. 개인화 — 선호·이력·목표가 행동을 바꾼다

같은 이벤트라도 사용자가 누구냐에 따라 결과가 달라져야 합니다. `data/profile/*.json` 의 세 가지가
게이트·스펙·보드에 직접 연결됩니다.

| 축 | 값 | 바뀌는 행동 |
|---|---|---|
| 선호 `quiet_hours` | `["22:00","08:00"]` | 그 시간에 도착한 요청은 모델을 부르지 않고 보류 → 다음 근무 시간 대기열 |
| 선호 `verify_mode` | `strict` / `plain` | 검증기 실행 모드(경고를 실패로 볼지) |
| 선호 `spec_detail` | `standard` / `compact` | compact 는 가정 2개·Open questions 생략 → 더 짧고 빠른 스펙 |
| 선호 `default_lane` / `assignee` | `planned`/`coding-agent` 또는 `inbox`/`codex` | 승인 후 카드가 들어갈 레인과 담당자 |
| 이력 `rejected_intents_days` | 30일 | 사용자가 거절한 유형은 같은 이유가 바뀌기 전까지 다시 준비하지 않음 |
| 목표 `goals` | 문장 목록 | 스펙 첫머리에 "정렬된 목표"로 표시(무관한 작업이면 표시 안 함) |

**이력이 실제로 행동을 바꾸는 장면:** 이벤트 004(응답 스키마 축소)를 사용자가 거절하면, 그 결정이
`state/ledger.json` 의 `learned_rejections` 에 사유와 함께 남습니다. 다음 날 이벤트 009 로 같은 유형의
요청이 다른 사람에게서 다시 오면, 에이전트는 스펙을 다시 만들지 않고 **거절 사유와 그 실행 id 를 인용해**
보류합니다. 사용자가 "RFC 가 나왔다" 같은 새 근거를 주면 그때 다시 준비합니다.

**선호가 실제로 행동을 바꾸는 장면:** 밤 23:10 에 도착한 이벤트 008 은 조용한 시간 규칙으로
모델 호출 없이 보류됩니다. 같은 요청을 `--profile data/profile/compact.json` 으로 실행하면 조용한 시간
규칙이 꺼져 있고, 카드는 `inbox`/`codex` 로 가며, 스펙은 compact 형식(가정 2개, Open questions 없음)으로
나옵니다 — 검증은 여전히 통과합니다(테스트 `test_compact_profile_changes_card_lane_assignee_and_spec_detail`).

## 7. 검증 루프 — 이미 믿는 검증기를 그대로 쓴다

에이전트가 스펙을 잘 쓰는지 판단하는 일을 새로 만들지 않았습니다. 제가 이미 쓰던
[SpecForge](https://github.com/kdkrkwhr/specforge) 의 `scan_context.py` / `verify_spec.py` 를
**그대로 실행**합니다(`bridge/specforge.py`). 그래서 여기서 `PASS` 한 스펙은 CLI 에서도 `PASS` 입니다.

루프:

1. `repo_scan()` — 스택·문서 상태·검증 명령·가드레일·최근 커밋.
2. 읽기 도구로 근거 수집 (`repo_read` 는 실제 파일을 줄번호와 함께, `repo_grep` 은 정의를 찾음).
3. `draft_spec(plan_json)` — 에이전트가 **판단**(목표·범위·대상 파일·단계·완료 기준)하고,
   렌더러가 **형식**(섹션·가드레일 복사·검증 명령·체크리스트)을 보장.
4. `verify_spec()` — `--strict`. 실패하면 실패 목록(`missing_paths` 포함)을 돌려주고 에이전트가 고친다.
5. 최대 3회. 3회 안에 `PASS` 가 안 나오면 **인계하지 않고** `failed` 로 끝낸다.

실측 사례(이벤트 003): 첫 초안이 없는 `src/pulse_ledger/api_v2.py` 를 MODIFY 로 적어
`FAIL 88/100`(path-existence 3건). 검증기가 알려준 경로에 `[NEW]` 를 붙여 재작성 → `PASS 100/100`.
검증기 자체는 손대지 않습니다(체커를 고쳐 통과시키는 것은 이 프로젝트의 금지 사항).

## 8. 승인 설계 — "바깥"을 세 도구로 좁힌다

| 도구 | 바꾸는 것 | 승인 | 비고 |
|---|---|---|---|
| `apply_spec` | 대상 저장소 `specs/` (또는 `docs/`) | 필요 | `PASS` 기록 없으면 도구가 거절, 경로도 `specs/`·`docs/` 만 |
| `publish_card` | Agent Hub 보드 | 필요 | 카드 + 작업지시서 md |
| `prepare_pull_request` | outbox 초안 | 필요 | `dry_run: true`, push 없음 |

세 도구는 한 턴에 함께 호출되어 **하나의 배치 인터럽트**로 멈춥니다. 승인 응답은
`{"decisions": [{"type": "approve"}, ...]}` 로 도구별로 전달되고, 거절이면 LangGraph 가 도구 실행
자체를 막습니다. 그 결과는 `ToolMessage("User rejected ... with reason: ...")` 로 대화에 남고,
에이전트는 그 사실을 `finish` 로 보고합니다. **거절 시 저장소·보드·outbox 는 바이트 단위로 변하지
않습니다**(테스트 `test_04_rejection_leaves_no_trace_in_the_repo` 가 sha 비교로 검사).

승인은 프로세스 경계를 넘습니다. `runs/<run_id>/run.json`(이벤트·계획·스테이징 경로)과
`state/checkpoints.sqlite` 만 있으면 새 프로세스가 같은 그래프를 재구성해 `Command(resume=...)` 로
이어서 실행합니다. 그래서 "아침에 올라온 승인 요청을 저녁에 승인"이 실제로 동작합니다.

## 9. 도구 목록

| 구분 | 도구 | 반환 |
|---|---|---|
| 읽기 | `repo_scan` | 스택·문서 상태·검증 명령·가드레일·최근 커밋 |
| 읽기 | `repo_read(path, start, end)` | 실제 파일 내용(줄번호) |
| 읽기 | `repo_grep(pattern, glob)` | `path:line` 목록 |
| 읽기 | `repo_git_log(limit)` | 최근 커밋 |
| 읽기 | `history_read(limit)` | 이전 실행·적용된 스펙·이전 지문 상태 (**이전 상태 조회**) |
| 읽기 | `board_read()` | 칸반 카드(중복 카드 판단) |
| 작성 | `draft_spec(plan_json, filename)` | 검증 대상 스펙(스테이징) |
| 작성 | `verify_spec(spec_path, strict)` | 판정·점수·실패 목록·남은 예산 |
| 승인 | `apply_spec` / `publish_card` / `prepare_pull_request` | 효과 기록(sha256 전/후) |
| 선언 | `finish(outcome, summary, next_action, question)` | executed / escalated / held / failed |

## 10. 이벤트·상태 모델

- 이벤트: `id, type, repo, received_at, actor, request, payload`. `type` 은
  `issue_opened / issue_comment / spec_draft / repo_change`.
- 지문: 종류(밑줄 앞부분)·저장소·이슈번호·정규화 요청문의 해시. 재전송과 실제 새 작업을 구분한다.
- 상태 원장(`state/ledger.json`): 지문별 {run, 상태}, 저장소별 마지막 head, 최근 실행 목록.
- 실행 상태: `awaiting_approval → executed | rejected`, 또는 `silent | held | escalated | failed`.

## 11. Trace — 심사위원이 읽을 수 있는 실행 기록

실행마다 두 파일을 남깁니다.

- `trace.json`: 이벤트, 게이트 판단(근거 포함), 전체 메시지(도구 인자·결과 원문), 검증 시도별
  판정·점수·실패 항목, 승인 요청/결정/사유/결정자, 효과별 `sha256_before → sha256_after`, 산출물 경로.
- `trace.md`: 같은 내용을 표로. 7건 모음은 `docs/TRACES.md`(`nightshift report` 가 생성).

LangSmith 를 쓰려면 환경변수만 켜면 됩니다(`LANGSMITH_TRACING`, `LANGSMITH_API_KEY`). 키가 없어도
trace 는 항상 남으므로, 심사 환경에서 네트워크 없이 재현됩니다.

## 12. 권한·안전 모델

- **읽기**: `safe_path()` 가 저장소 밖 경로, `.git`, 캐시 디렉터리를 거부. 읽기 도구에는 쓰기 코드가 없다.
- **쓰기**: `FilesystemBackend(root_dir=staging)` — 실행별 디렉터리. 여기서 만든 스펙만 승인 대상이 된다.
- **바깥**: 승인 3도구. `apply_spec` 은 `PASS` 없으면 거절, 쓸 수 있는 경로도 화이트리스트.
- **push 없음**: PR 은 초안 JSON. 브랜치 생성·push·merge 코드가 저장소에 존재하지 않는다.
- **보호 파일**: 스펙에서 lock/`requirements` 를 직접 고치라는 문장은 검증기가 FAIL 시킨다. lock 은
  `uv lock` 같은 도구 경로만 제안하고, 그 문장에는 "읽기 전용/금지"를 함께 적도록 렌더러가 강제한다.

## 13. 시뮬레이션 모드와 실제 모델 — 교체 지점 하나

API 키 없이도 전체 파이프라인(도구 루프·검증·인터럽트·체크포인트)이 돌아야 심사와 재현이 가능합니다.
그래서 "판단"을 `ScriptedPolicy` 로 분리했습니다.

- 정책은 **Python 메모리가 아니라 대화 기록**에서 상태를 읽습니다(도구 결과 몇 번째인지, 마지막 검증
  판정이 무엇인지). 그래서 승인 뒤 새 프로세스에서도 올바른 지점에서 이어집니다.
- 검증 실패 시 **검증기 출력을 읽고** 계획을 고칩니다(`missing_paths` → `[NEW]`). 즉 실패→수정 루프는
  장면이 아니라 실제 반응입니다.
- `NIGHTSHIFT_MODEL=anthropic:claude-sonnet-4-5` 로 바꾸면 같은 도구·검증기·게이트에 실제 모델이 붙습니다.
  교체 지점은 `agent/model.py` 한 파일입니다.

## 14. 실험 결과 (요약)

9개 이벤트, 9개 실행: **executed 2 / rejected 1 / silent 2 / held 3 / escalated 1**.
승인 2건은 모두 별도 프로세스에서 이뤄졌고, 거절 1건은 효과 0건, 검증 루프는 1회 `FAIL 88 → PASS 100`.
`python -m pytest -q` 34개 통과(게이트 규칙, 개인화, 스펙 렌더+실검증, 도구 권한, e2e 9건, 재시작).

관찰:

- 무개입 게이트가 없으면 9건 중 5건(중복·기존 기능·범위 불명·조용한 시간·거절 이력)이 불필요한 모델
  실행이 된다. 그중 2건은 모델을 아예 부르지 않고, 3건은 판단 근거만 남기고 끝난다.
- 승인 배치를 도구 1개씩 쪼개면 사용자가 3번 눌러야 한다. 3개를 한 번에 묶는 편이 실제 승인 피로가 낮다.
- 검증 실패 메시지를 그대로 다시 넣는 것이, "고쳐 줘"보다 정확했다(경로 오류 3건을 한 번에 교정).
- 같은 프로필을 바꾸면 같은 이벤트의 결과가 달라진다(밤 → 보류, compact → 인박스·짧은 스펙). 개인화가
  문구가 아니라 경로·산출물·실행 여부를 바꾼다.

## 15. 한계와 다음 단계

- **한계**: GitHub 실제 push/PR 없음(의도), Agent Hub 는 파일 보드로 대체, 이벤트는 재생 스트림
  (웹훅 리스너는 `events.py` 형식에 append 만 하면 됨), 시뮬레이션 정책은 시나리오별로 고정.
- **다음 단계**
  1. Deep Agents 서브에이전트로 "리뷰 에이전트"와 "구현 에이전트"를 분리(스펙 검토와 구현을 다른 권한으로).
  2. 장기 기억(`memory=`)에 저장소별 가드레일·과거 거절 사유를 넣어 같은 실수를 반복하지 않기.
  3. 승인 UI(칸반 카드에서 approve/reject)와 Slack 알림 연결.
  4. LangSmith 평가셋으로 "스펙이 검증을 통과하는 비율"과 "불필요 실행 비율"을 지표화.
