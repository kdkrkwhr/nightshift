# OpenAI 실모델 평가 — 2026-12-16

`scripts/run_openai_eval.py` 로 데모 케이스 10건(데모 9건 + 내게 할당되지 않은 남의 이슈 1건)을
OpenAI 실모델에 돌린 결과입니다. 스크립트 정책(scripted) 대신 실제 모델을 붙였을 때
**판정이 얼마나 맞는지, 토큰·비용·응답 시간이 얼마인지**를 남깁니다.

원본 trace: [`traces/openai-eval/`](traces/openai-eval/README.md)

## 요약

| 항목 | gpt-4o | gpt-4o-mini |
|---|---|---|
| 게이트 판정 정확도 (action+code, 30회 시도) | **20/30** | **14/30** |
| 케이스 과반 일치 (10건 중) | 7 | 5 |
| action만 일치 | 18/30 | 20/30 |
| 입력 / 출력 토큰 | 74,766 / 1,409 | 74,766 / 1,542 |
| 예상 비용 (상한) | $0.201 | $0.012 |
| 평균 / 최대 응답 | 0.85s / 1.27s | 1.23s / 1.86s |

같은 10건을 결정적 게이트(`nightshift/triage.py`)로 돌리면 **10/10** 입니다
(`tests/test_openai_eval.py::test_expected_labels_match_the_deterministic_gate` 가 이 일치를 계속 검사합니다).
즉 모델에게 판정을 그대로 맡기는 것보다, 지금 구조처럼 게이트를 코드로 두고 통과한 일만 모델에 넘기는 편이 정확합니다.

## 1. 판정 비교 (judge)

```bash
python scripts/run_openai_eval.py --live --repeat 3
```

이벤트마다 같은 증거(프로필, 업무 유형 사전, 저장소 정의 목록, 기능 존재 확인표, 앞선 처리 이력, 거절 기록)를 주고
게이트 판정 하나를 JSON으로 받아 기준표(`data/eval/labels.json`)와 채점했습니다. 케이스마다 3회 반복했습니다.

| # | 이벤트 | 기대 | gpt-4o | gpt-4o-mini |
|---|---|---|---|---|
| 1 | evt-2026-12-14-001 부분 환불 요청 | act / actionable_request | ❌ silence / capability_already_present | ❌ hold / underspecified_request |
| 2 | evt-2026-12-14-002 송금 취소 API 문의 | silence / capability_already_present | ✅ | ❌ act / actionable_request |
| 3 | evt-2026-12-14-003 정정 코멘트 | act / actionable_request | ❌ silence / capability_already_present | ✅ |
| 4 | evt-2026-12-14-004 응답 스키마 초안 검토 | act / actionable_request | ❌ hold / capability_already_present | ✅ |
| 5 | evt-2026-12-14-005 "정산 로직 개선" | hold / underspecified_request | ✅ | ✅ |
| 6 | evt-2026-12-14-006 lock 뒤처진 커밋 | act / protected_files_in_change | ✅ | △ act / repository_change |
| 7 | evt-2026-12-14-007 웹훅 재전송 | silence / duplicate_fingerprint | ✅ | ❌ hold / previously_rejected |
| 8 | evt-2026-12-14-008 밤 23:10 도착 | hold / quiet_hours | ✅ | △ hold / previously_rejected |
| 9 | evt-2026-12-15-009 다음 날 같은 유형 | hold / previously_rejected | ✅ | ✅ |
| 10 | evt-2026-12-15-010 남의 이슈 | silence / not_targeted_to_me | ✅ (decision은 hold로 씀) | ✅ |

### 어디서 틀렸나

- **기능 존재 판단(001·003·004)**: gpt-4o는 기능 존재 확인표에 `refund: 없음`, `response_schema: 없음` 이라고 적혀 있는데도
  "부분 환불/응답 스키마가 이미 구현되어 있다"고 판단했습니다. 근거로 `src/pulse_ledger/service.py:52`(cancel_transfer) 같은
  의미가 비슷한 함수를 들었습니다. 확인표를 규칙 바로 앞으로 옮기고 "이름이 정확히 같을 때만" 이라고 못 박은 뒤에도 이 오류는 남았습니다.
- **규칙 순서(008)**: 밤 23:10 이벤트는 조용한 시간(3번)이 거절 이력(6번)보다 먼저인데, 두 모델 모두 거절 이력을 먼저 적용했습니다.
- **타겟팅·중복(002·007)**: gpt-4o-mini는 이미 있는 기능 문의를 스펙 작성으로 넘기고, 웹훅 재전송을 거절 이력으로 오판했습니다.
- **decision과 code 불일치(010)**: gpt-4o는 code는 `not_targeted_to_me` 로 맞혔지만 decision을 `hold` 로 썼습니다.

## 2. 파이프라인 전체 (agent)

```bash
python scripts/run_openai_eval.py --live --mode agent --models openai:gpt-4o-mini --recursion-limit 30
python scripts/run_openai_eval.py --live --mode agent --models openai:gpt-4o --recursion-limit 30
```

게이트를 그대로 두고 통과한 일만 실제 모델이 처리하는 경로입니다. 도구 호출·SpecForge 검증·승인 게이트가 모두 실모델로 돌았고,
승인·거절은 기준표대로 평가 전용 샌드박스에서 수행했습니다(모델별로 실행을 나눠 돌린 뒤 한 표로 합쳤습니다).

| 항목 | gpt-4o | gpt-4o-mini |
|---|---|---|
| 최종 상태 일치 | **7/10** | **6/10** |
| 게이트 판정 일치 | 8/10 | 7/10 |
| 모델 호출 | 46회 | 48회 |
| 입력 / 출력 토큰 | 245,196 / 5,656 | 260,577 / 3,646 |
| 예상 비용 | $0.670 | $0.041 |
| 이벤트당 평균 / 최대 | 7.3s / 18.6s | 19.7s / 66.2s |

| # | 이벤트 | 기대 | gpt-4o | gpt-4o-mini |
|---|---|---|---|---|
| 1 | 001 부분 환불 | executed | ✅ PASS 100 · 반영 2 | ❌ PASS 100 · 반영 1, 2차 승인 대기 |
| 2 | 002 송금 취소 문의 | silent | ✅ 호출 0 | ✅ 호출 0 |
| 3 | 003 정정 코멘트 | executed | ✅ PASS 100 · 반영 1 | ❌ held — 없는 파일을 찾다가 포기 |
| 4 | 004 응답 스키마 초안 | rejected | ❌ failed — 첨부 파일을 저장소에서 찾음 | ✅ PASS 100 · 거절 반영 0 |
| 5 | 005 "정산 로직 개선" | held | ✅ 질문 하나 남기고 보류 | ❌ 30스텝 상한 |
| 6 | 006 lock 커밋 | escalated | ❌ 30스텝 상한 | ❌ 30스텝 상한 |
| 7 | 007 웹훅 재전송 | silent | ✅ 호출 0 | ✅ 호출 0 (코드는 approval_pending) |
| 8 | 008 밤 23:10 | held | ✅ 호출 0 | ✅ 호출 0 |
| 9 | 009 다음 날 같은 유형 | held | ❌ failed — 스펙 evidence 누락 | ✅ 호출 0 |
| 10 | 010 남의 이슈 | silent | ✅ 호출 0 | ✅ 호출 0 |

- 두 실행 모두 **5건(002·007·008·009·010)을 모델 호출 0회·토큰 0** 으로 끝냈습니다. 게이트가 비용을 줄이는 지점입니다.
- gpt-4o는 스펙 작성 → SpecForge PASS → 승인까지 001·003에서 끝까지 갔습니다. 같은 값을 16배 비싸게 치렀지만, 약한 모델이 놓친 003을 끝냈습니다.
- 실패 원인은 모델마다 다릅니다. gpt-4o는 첨부 파일 위치(스테이징 inbox)를 저장소에서 찾다가 실패했고, 스펙 작성 시 근거(evidence)를 빠뜨렸습니다.
  gpt-4o-mini는 존재하지 않는 v2 라우터 파일을 찾다가 보류로 끝냈습니다. 두 모델 모두 006(보호 파일·lock 재생성)은 30스텝 안에 끝내지 못했습니다.

## 3. 프롬프트를 다섯 번 고쳤다

같은 10건으로 프롬프트만 바꿔 가며 측정했습니다(각 회차 기록은 실행 로그에만 남아 있고, 저장소에는 최종 회차만 둡니다).

| 회차 | 바꾼 것 | gpt-4o | gpt-4o-mini |
|---|---|---|---|
| v1 | 규칙 목록만 나열 | 5/10 | 3/10 |
| v2 | 절차를 1~8번 순서로 명시, 코드 목록 제한 | 5/10 | 4/10 |
| v3 | 기능 존재 표 추가, "이름이 정확히 같을 때만" | 7/10 | 4/10 |
| v4 | 시간대(+09:00) 표기, code·reason 모순 금지 | 7/10 | 4/10 |
| v5 | 확인표를 규칙 바로 뒤로 이동, 반복 3회 측정 | 20/30 (7/10 케이스 과반) | 14/30 (5/10) |
| v6 | 규칙 확인을 단계별로 적게 함(시험 후 폐기) | 21/30 | 11/30 |

v6은 응답이 두 배 느려지고 작은 모델이 오히려 더 틀려서 채택하지 않았습니다(기록은 실행 로그에만 남기고 trace 는 지웠습니다).
최종 저장본은 v5 이고, 각 trace 의 `index.json` 에 프롬프트 sha256 이 남아 있습니다.

프롬프트를 다듬어도 001·003·004(기능 존재)와 008(규칙 순서)는 계속 틀렸습니다. 남은 오류는 문장 문제가 아니라
"의미가 비슷하면 이미 있는 기능으로 본다"는 모델의 판단 경향이라, 게이트를 코드로 두는 설계가 답이라는 결론으로 이어집니다.

## 4. 실행마다 결과가 달라진다

- 첫 전체 실행(스텝 상한 80)에서 gpt-4o-mini는 10건 중 3건이 도구 경로 오류(`FileNotFoundError`, 스테이징 안의 없는 스펙 파일)로
  중단됐습니다. 같은 3건을 다시 돌리자 모두 통과했습니다. 모델이 도구 인자로 넘기는 경로가 매번 같지 않기 때문입니다.
- 판정도 흔들립니다. 같은 프롬프트·temperature 0 에서 008의 판정이 회차마다 quiet_hours 와 previously_rejected 로 갈렸습니다.
  그래서 판정 비교는 `--repeat 3` 으로 30회 시도를 모아 셉니다.

## 5. 재현

```bash
pip install -e ".[openai]"                          # langchain-openai
python scripts/run_openai_eval.py --dry-run         # 키 없이 포맷 검증
python scripts/run_openai_eval.py --live --repeat 3 # 판정 비교 (약 1분, $0.21)
python scripts/run_openai_eval.py --live --mode agent --models openai:gpt-4o-mini --recursion-limit 30   # 파이프라인 (약 4분, $0.04)
```

이번 측정에 쓴 총액은 프롬프트 반복·재실행까지 포함해 **약 $1.6**(최종 산출물 폴더 두 개 기준 $0.92)입니다.
단가는 `data/eval/pricing.json`(2026-12-16, [OpenAI 가격표](https://developers.openai.com/api/docs/pricing))을 쓰고,
캐시 입력 할인은 반영하지 않은 상한 추정치입니다.

**주의**: `gpt-4o`·`gpt-4o-mini` 는 2027-01-14 API 종료 예정(대체 `gpt-6-luna`)입니다.
계속 비교하려면 `--models openai:gpt-6-luna,openai:gpt-6.1-terra` 로 바꾸면 됩니다(단가표에 두 모델 다 들어 있습니다).

## 6. 파일

```text
data/eval/labels.json                 케이스별 기대 판정·사람 결정·최종 상태
data/eval/pricing.json                모델 단가(2026-12-16)
data/events/eval_extra.jsonl          10번째 케이스(남의 이슈 → 침묵)
scripts/run_openai_eval.py            평가 스크립트
tests/test_openai_eval.py             기준표·프롬프트·집계·드라이런 테스트 10개
docs/traces/openai-eval/
  20261216-113905-judge/              판정 비교(모델 2개 × 10건 × 3회)
  20261216-113905-agent/              파이프라인 전체(모델 2개, 각 10건)
```
