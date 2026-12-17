# 제출 요건 대응표: Nightshift

**GitHub 이슈와 `@멘션`을 받는 실무·리드 개발자의 아침 30분(이슈 확인, 코드 탐색, 스펙 작성)을 검증된 결과물 `승인` 1분으로 줄여 주는 에이전트입니다.**

| 항목 | 값 |
|---|---|
| 대회 | 2026 LangChain Personal Agent Hackathon (LangChain KR 주최, AIFactory 주관) |
| 작품명 | **Nightshift** |
| 팀명 | **kdkrkwhr** |
| 저장소 | https://github.com/kdkrkwhr/nightshift |
| 고정 커밋 | tag [`submission-v4`](../../tree/submission-v4) (main의 제출 시점 커밋) |
| 제출 마감 | 2026-12-21(월) 20:00 KST |

누구의 어떤 수고를 줄이나: 매일 저장소 알림을 눈으로 훑어 "이게 내 일인가"를 따지고, 내 일이면 코드를 열어 스펙 초안을 쓰고 검증하던 백엔드 엔지니어(팀 리더 김동기)의 아침 30분입니다. Nightshift는 내게 걸리지 않은 알림을 모델 호출 전에 버리고, 남은 일만 저장소 원문 근거가 붙은 스펙, PR 본문, 아침 요약으로 만들어 `승인`만 남깁니다. 내 체크아웃에 바로 붙이는 명령은 §3과 README "내 저장소에 붙이기"에 있고, 실제 모델로 같은 10건을 돌린 비교 기록은 §6에 첨부했습니다.

이 문서는 대회가 요구한 **제출물 5가지**가 저장소 어디에 있는지를 한 장으로 정리한 것입니다. AIFactory 제출 폼은 파일 1개 업로드와 비공개 메모 500자만 받으므로, 이 문서, 설명서 PDF, 데모 영상, 실행 기록을 함께 묶어 제출합니다.

## 1. 10쪽 설명서: 작품명, 팀명, 해결하는 문제와 사용 전후

| 무엇 | 어디 |
|---|---|
| 제출용 PDF (**6쪽**) | [`docs/Nightshift_설명서_kdkrkwhr.pdf`](Nightshift_설명서_kdkrkwhr.pdf) |
| 원본(수정 가능) | [`docs/DESIGN.md`](DESIGN.md) |
| 작품명·팀명 표기 | README 첫머리, 이 문서, PDF 1쪽 머리글과 각 페이지 꼬리글 |
| 타겟 사용자와 문제 (§0, §1), 사용 전후 (§2 "하루") | `docs/DESIGN.md` §0, §1, §2 |
| 아키텍처 그림 | `docs/DESIGN.md` §3 (그림 1, `docs/assets/architecture-detailed.png`) |

## 2. 3분 이내 영상: 사용자와 문제, 정상 작동, 중복·정정·거절 중 한 장면, 결과

| 무엇 | 어디 |
|---|---|
| 촬영 시나리오(장면, 대사, 소요 시간) | [`docs/DEMO_SCRIPT.md`](DEMO_SCRIPT.md) |
| 장면 1 사용자와 문제 | 이벤트 001 (09:05 이슈)부터 스펙 PASS, 승인 대기까지 |
| 장면 2 정상 작동 | 다른 프로세스에서 `approve`를 실행해 스펙 적용, 카드 NS-001, PR 초안(dry_run) 생성 |
| 장면 3 중복·정정·거절 중 한 장면 | **정정**(이벤트 003: FAIL 88에서 PASS 100) 또는 **거절**(이벤트 004: 효과 0건) 또는 **중복 침묵**(이벤트 007) |
| 장면 4 결과 | `runs/<run_id>/trace.md`, `docs/TRACES.md`, `MORNING_BRIEF.md`, 보드 카드 |
| 영상 파일 | [`docs/Nightshift_데모_kdkrkwhr.mp4`](Nightshift_데모_kdkrkwhr.mp4). 2분 40초, 1280×720, H.264/AAC, 6.1MB (제출 ZIP에도 같은 파일 첨부) |

## 3. 소스 저장소의 고정 커밋, README, 예제 데이터, 실행 방법

| 무엇 | 어디 |
|---|---|
| 고정 커밋 | tag `submission-v4` (아래 "재현" 절차로 그대로 재현) |
| README (문제, 동작 방식, 아침에 바로 쓰는 결과물, 아키텍처, 빠른 시작, 내 저장소에 붙이기, 실행 결과, 구성, 안전 경계, 문서) | [`README.md`](../README.md) |
| 예제 이벤트 9건 | `data/events/demo.jsonl` (+ `data/inbox/` 첨부, `data/decisions/demo.json`) |
| 사용자 프로필 2종 | `data/profile/default.json`, `data/profile/compact.json` |
| 재현 스크립트 | `scripts/demo.sh`, `scripts/make_demo_repo.py` |
| 테스트 | `tests/` (59개), CI `.github/workflows/tests.yml` |

```bash
# 재현 (약 1분)
python3 -m venv .venv && source .venv/bin/activate && pip install -e .
git clone --depth 1 https://github.com/kdkrkwhr/specforge.git refs/specforge
bash scripts/demo.sh                     # 데모 저장소 생성, 9개 이벤트 재생, TRACES.md와 MORNING_BRIEF.md 생성
python -m pytest -q                      # 59 passed
python -m nightshift.cli run evt-2026-12-14-001 && python -m nightshift.cli approve evt-2026-12-14-001
cat MORNING_BRIEF.md && ls outbox/pr-*.md

# 내 저장소에 바로 붙이기 (데모 저장소 대신)
python -m nightshift.cli --repo ~/dev/my-app --events my-events.jsonl run evt-my-001
python -m nightshift.cli --repo ~/dev/my-app --events my-events.jsonl approve evt-my-001 --comment "진행"
```

## 4. 핵심 실행 기록 5건 이상: 행동, 침묵, 보류, 승인 거절

| 무엇 | 어디 |
|---|---|
| **9건 상세 trace** (실행별 `trace.md`와 `trace.json`) | [`docs/traces/`](traces/README.md) |
| 요약 표 9건 | [`docs/TRACES.md`](TRACES.md) |
| 아침 요약 예시 | `docs/samples/artifacts/morning-brief-sample.md` |
| PR 본문 예시 | `docs/samples/artifacts/pr-body-sample.md` |

| # | 사례 | 결과 | 게이트 근거 |
|---|---|---|---|
| 1 | 부분 환불 이슈 | **행동**(승인 후 실행) | act / actionable_request, PASS 100 |
| 2 | 송금 취소 API 문의 | **침묵**(모델 호출 0) | silence / capability_already_present (`service.py:52`) |
| 3 | 스펙 정정 코멘트 | **행동 + 검증 루프** | FAIL 88에서 PASS 100 |
| 4 | 동료 스펙 초안 | **승인 거절**(효과 0건) | act, 사용자가 reject |
| 5 | "정산 로직 개선" | **보류 + 질문 1개** | hold / underspecified_request |
| 6 | requirements 변경 커밋 | **보류**(권한 밖) | act / protected_files_in_change |
| 7 | 같은 이슈 웹훅 재전송 | **침묵** | silence / duplicate_fingerprint |
| 8 | 밤 23:10 스키마 재검토 | **보류**(모델 호출 0) | hold / quiet_hours (선호) |
| 9 | 다음 날 같은 유형 재요청 | **보류**(거절 이력 인용) | hold / previously_rejected |

## 5. Deep Agents가 수행한 단계, 기존 자산과 새로 구현한 범위, 알려진 한계

**Deep Agents가 실제로 수행한 단계** (`create_deep_agent` 그래프 안, `docs/DESIGN.md` §4, §7, §9)

1. 읽기 도구로 근거 수집: `repo_scan`, `repo_read`(줄번호), `repo_grep`, `repo_git_log`, `history_read`(이전 실행), `board_read`
2. 판단해 `draft_spec`으로 스펙 작성. 렌더러가 형식, 가드레일, 검증 명령을 보장
3. `verify_spec`으로 SpecForge 검증. 실패 목록을 읽고 고쳐 최대 3회 재시도
4. 승인 필요 도구(`apply_spec`, `publish_card`, `prepare_pull_request`)에서 **interrupt**로 정지
5. 승인 또는 거절 후 `Command(resume=...)`로 이어서 실행하거나 무변화 종료
6. `finish`로 결과, 다음 행동, 질문 보고. trace와 `MORNING_BRIEF.md`에 기록

**기존 자산 (직접 만들어 이미 쓰던 것)**

| 자산 | 쓰임 |
|---|---|
| [SpecForge](https://github.com/kdkrkwhr/specforge) | 스펙 스캔과 검증기 원본을 **그대로 실행**(수정 없음). 판정 기준을 새로 만들지 않음 |
| [Agent Hub](https://github.com/kdkrkwhr/agent-hub) | 칸반 카드와 작업지시서 스키마를 그대로 따름 |

**새로 구현한 범위**

| 영역 | 내용 |
|---|---|
| Deep Agents 그래프 | `create_deep_agent` + `SqliteSaver` 체크포인터 + `FilesystemBackend(staging)` + `interrupt_on` 승인 3도구 |
| 본인 타겟팅 | 프로필 핸들 기준 `assignee == me` / `@mention` 판정. 아닌 이벤트는 `not_targeted_to_me`로 모델 호출 전에 끝냄 |
| 무개입 게이트 | 중복 지문, 기존 기능, 새 커밋 없음, 범위 불명, 보호 파일 판정 (모델 호출 전) |
| 개인화 | 선호(조용한 시간, 검증 모드, 스펙 상세, 기본 레인), 이력(거절 학습), 목표가 행동을 바꿈 |
| 이벤트 모델 | JSONL 스트림, 지문(fingerprint), 상태 원장 |
| 검증 루프 | SpecForge 실행 래퍼와 실패 피드백 기반 재작성 |
| 산출물 브리지 | 스펙 렌더러, Agent Hub 보드와 카드, PR 초안과 PR 본문(`outbox/pr-*.json`, `outbox/pr-*.md`), 아침 요약(`MORNING_BRIEF.md`) |
| 로컬 저장소 연결 | `--repo`와 `--events`로 임의의 로컬 Git 저장소에서 실행하고 스펙 `.md`와 PR 본문 `.md` 생성. `tests/test_deliverables.py`로 검증 |
| 재현성 | 시뮬레이션 정책(스크립트)과 실제 모델 교체 지점, 59개 테스트, CI |
| 실모델 평가 | 같은 10건을 OpenAI 실모델로 돌려 판정, 토큰, 비용, 지연을 비교하는 평가 스크립트와 실행 기록 |

### 5.1 바로 쓸 수 있는 결과물

| 결과물 | 경로 | 쓰임 |
|---|---|---|
| 아침 요약 | `MORNING_BRIEF.md` | 처리 건수, 승인 대기, 침묵·보류 사유, 생성된 스펙과 PR 경로를 한 장으로 |
| 스펙 | `runs/<run_id>/staging/specs/*.md`, 승인 후 대상 저장소 `specs/*.md` | SpecForge `PASS 100/100`을 받은 작업 스펙 |
| PR 본문 | `outbox/pr-<run_id>.md` | GitHub PR 본문에 바로 붙여넣거나 `gh pr create --body-file`에 전달 |
| PR 초안 | `outbox/pr-<run_id>.json` | 제목, 브랜치, 파일 목록, `dry_run: true` |
| 보드 카드 | `board/cards/NS-xxx.md` | Agent Hub 칸반 작업지시서 |
| 실행 기록 | `runs/<run_id>/trace.md` | 판단, 도구 호출, 검증 시도, 승인 근거 |

**알려진 한계**

- GitHub 실제 push와 PR 생성 없음(의도적): PR은 `outbox/pr-*.json`과 `.md` 초안(`dry_run: true`)
- Agent Hub는 파일 보드로 연결(실서비스 엔드포인트 연동은 `bridge/agenthub.py` 페이로드 교체 지점)
- 이벤트는 재생 스트림(웹훅 리스너는 같은 형식으로 append만 하면 됨)
- 시뮬레이션 모드의 판단은 시나리오별 스크립트 정책이며, 실제 추론 품질은 `NIGHTSHIFT_MODEL`로 모델을 붙였을 때의 이야기

## 6. 보강 자료: 실제 모델로 돌린 비교 기록 (2026-12-16)

판단 정확성을 숫자로 보이기 위해, 같은 10건(데모 9건과 내게 할당되지 않은 남의 이슈 1건)을 OpenAI 실모델로 돌린 기록을 함께 넣었습니다. 판정을 모델에게 그대로 맡긴 경우와 게이트를 코드로 두고 통과한 일만 모델에 넘긴 경우를 나란히 쟀습니다.

| 무엇 | 어디 |
|---|---|
| 비교표, 해석, 프롬프트 회차 | [`docs/OPENAI_EVAL.md`](OPENAI_EVAL.md) |
| 원본 trace 71개 파일(JSONL, 마크다운, 실행별 runs) | [`docs/traces/openai-eval/`](traces/openai-eval/README.md) |
| 평가 스크립트와 테스트 | `scripts/run_openai_eval.py`, `tests/test_openai_eval.py` (10개) |
| 기준표와 단가 | `data/eval/labels.json`, `data/eval/pricing.json` |

| 항목 | 결정적 게이트(현재 구조) | gpt-4o | gpt-4o-mini |
|---|---|---|---|
| 게이트 판정 일치 (10건 과반) | **10/10** | 7/10 | 5/10 |
| 게이트 판정 일치 (30회 시도) | 30/30 | 20/30 | 14/30 |
| 파이프라인 최종 상태 일치 | 10/10 (시뮬레이션 9건 기준) | **7/10** | 6/10 |
| 모델 호출 없이 끝난 케이스 | 5건 | 5건 (토큰 0) | 5건 (토큰 0) |
| 예상 비용 (파이프라인 전체) | $0 | $0.670 | $0.041 |

gpt-4o는 001·003에서 스펙 `PASS 100`을 받아 승인까지 끝냈고, 두 모델 모두 남의 이슈, 중복, 기존 기능, 조용한 시간, 거절 이력 5건은 모델 호출 없이 끝냈습니다. 최종 산출물 두 폴더의 비용 합계는 **$0.92**입니다(2026-12-16 가격표 기준 상한, 캐시 할인 미반영).
