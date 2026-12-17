# Task Specification: partial refund v2 (amount required, v2 router)

> nightshift · specforge 검증 루프 · target: pulse-ledger · generated: 2026-12-17
>
> 이 문서는 저장소 원문과 specforge 스캔 결과에 근거합니다. 각 주장은 `path:line` 근거 또는
> 가정 항목 중 하나로만 표기합니다.
> revision of: `specs/2026-12-14-partial-refund.md` — 이전 스펙을 대체합니다.

## 1. 목표 (Objective)

1차 스펙을 정정한다. (1) 부분 환불은 `amount_cents` 를 필수 인자로 받는다. (2) 새 엔드포인트는 기존 v1 `api.py` 를 건드리지 않고 `[NEW] src/pulse_ledger/api_v2.py` 의 별도 라우터로 분리한다. 정정 후에도 `python -m pytest -q` 는 전부 통과해야 한다.


**정렬된 목표:** 제품 요구를 바로 실행 가능한 스펙으로 바꿔 개발 병목을 줄인다 — 이 작업은 그 목표에 직접 기여합니다.

요청 원문: "@kdkrkwhr 초안 확인했습니다. 두 가지 정정이 필요합니다. (1) 부분 환불은 금액 인자를 필수로 받아야 합니다. (2) API는 기존 api.py가 아니라 신규 v2 라우터로 분리해 주세요." — 표에 적힌 파일 밖은 수정하지 않는다.

**Non-goals**

- v1 응답 필드 변경
- 부분 환불 철회
- 통화 변환

## 2. 근거 (Evidence Ledger)

| # | 주장 | 근거 | 신뢰도 |
|---|---|---|---|
| E1 | v1 라우트는 api.py 의 ROUTES 표 하나로 정의된다 | `src/pulse_ledger/api.py:50` | high |
| E2 | v1 transfer 응답 필드는 동결이다 | `AGENTS.md` | high |
| E3 | 1차 스펙은 부분 환불을 도입했다 | `specs/2026-12-14-partial-refund.md` | high |
| E4 | v2 라우터 파일은 아직 존재하지 않는다 | `docs/architecture.md` | medium |

## 3. 가정과 미확인 (Assumptions)

| ID | 가정 | 안전한 이유 | 반증 방법 |
|---|---|---|---|
| A1 | v2 핸들러는 기존 service.refund() 를 그대로 호출하고 응답만 새로 정의한다. | `api.py` 의 핸들러도 서비스 함수에 위임하는 얇은 어댑터다. | `src/pulse_ledger/api.py` 의 post_transfer_cancel 구현 확인 |
| A2 | v1 클라이언트는 계속 v1 경로를 쓰므로 v2 분리는 비파괴적이다. | `AGENTS.md` 가 v1 필드 동결을 요구하고 v2 는 새 경로다. | `AGENTS.md` 의 Public API compatibility 절 확인 |

**Open questions**

- [ ] v2 응답에 refunded_amount_cents 를 포함할지 — 권고: 포함한다. 부분 환불은 금액이 핵심 정보라서 v2 응답에 남긴다.

## 4. 범위 (Scope)

### In scope

- `src/pulse_ledger/service.py` 의 refund() 를 amount_cents 필수로 정정
- `[NEW] src/pulse_ledger/api_v2.py` 에 `POST /v2/transfers/refund` 핸들러와 ROUTES 추가
- v2 핸들러 테스트 추가와 `docs/architecture.md` 갱신

### Out of scope

- `src/pulse_ledger/api.py` 의 v1 라우트 변경
- 인증·권한 계층
- 저장소 형식 변경

## 5. 변경 대상 파일 (Target Files)

| 파일 | 동작 | 목적 |
|---|---|---|
| ` | s | r | c | / | p | u | l | s | e | _ | l | e | d | g | e | r | / | s | e | r | v | i | c | e | . | p | y | ` |   | | |   | M | O | D | I | F | Y |   | | |   | r | e | f | u | n | d |   | 의 |   | a | m | o | u | n | t | _ | c | e | n | t | s |   | 필 | 수 | 화 |
| ` | [ | N | E | W | ] |   | s | r | c | / | p | u | l | s | e | _ | l | e | d | g | e | r | / | a | p | i | _ | v | 2 | . | p | y | ` |   | | |   | C | R | E | A | T | E |   | [ | N | E | W | ] |   | | |   | v | 2 |   | r | e | f | u | n | d |   | 라 | 우 | 터 |
| ` | [ | N | E | W | ] |   | [ | N | E | W | ] |   | t | e | s | t | s | / | t | e | s | t | _ | a | p | i | _ | v | 2 | . | p | y | ` |   | | |   | C | R | E | A | T | E |   | [ | N | E | W | ] |   | | |   | v | 2 |   | 핸 | 들 | 러 |   | 3 | 케 | 이 | 스 |
| ` | d | o | c | s | / | a | r | c | h | i | t | e | c | t | u | r | e | . | m | d | ` |   | | |   | M | O | D | I | F | Y |   | | |   | v | 2 |   | 라 | 우 | 터 |   | 분 | 리 |   | 기 | 록 |

표에 없는 파일은 수정 범위 밖입니다.

## 6. 구현 단계 (Implementation Steps)

### Step 1 — Make amount_cents required in refund()

- **Files:** `src/pulse_ledger/service.py`
- **Change:** `refund(entries, transfer_id, amount_cents: int)` 로 시그니처를 바꾸고 amount_cents <= 0 이면 ValueError 를 낸다.
- **Why:** 정정 요구 (1)
- **Verify:** `python -m pytest -q tests/test_refund.py` 가 통과한다.
### Step 2 — Add the v2 refund router

- **Files:** `[NEW] src/pulse_ledger/api_v2.py`
- **Change:** `[NEW] src/pulse_ledger/api_v2.py` 에 `post_transfer_refund(entries, payload)` 를 추가해 200 과 `{transfer_id, refunded_amount_cents, entry_count}` 를 돌려주고, ROUTES 에 `("POST", "/v2/transfers/refund")` 를 등록한다.
- **Why:** 정정 요구 (2), E1, A1
- **Verify:** `python -m pytest -q tests/test_api_v2.py` 가 통과한다.
### Step 3 — Test the v2 router and update the architecture note

- **Files:** `[NEW] tests/test_api_v2.py`, `docs/architecture.md`
- **Change:** v2 핸들러 3케이스(정상·미존재 송금 409·금액 누락 400)를 추가하고 docs 에 v2 분리 이유를 적는다.
- **Why:** 완료 기준 고정
- **Verify:** `python -m pytest -q` 가 18개 테스트로 통과한다.

## 7. 가드레일 (Guardrails)

- Never hand-edit dependency lockfiles. Regenerate them with the project's package manager instead.
- Treat binary and generated assets as read-only unless the task explicitly targets them.
- Prefer additive changes; do not delete or rewrite files outside the task's stated scope.
- v1 응답 필드 변경 금지
- `uv.lock` 수정 금지, 필요 시 도구로 재생성

## 8. 검증 (Verification)

### Commands

```bash
python -m unittest discover -s tests -v
python -m pytest -q
```

### Expected result

- `python -m pytest -q` 가 18개 테스트로 통과한다.

## 9. 완료 기준 (Done Criteria)

- [ ] `python -m pytest -q` 가 exit 0 이고 18개 테스트가 통과한다.
- [ ] `POST /v2/transfers/refund` 가 정상 요청에 200 과 refunded_amount_cents 를 돌려준다.
- [ ] 미존재 송금 환불은 409, amount_cents 누락은 400 이다.
- [ ] v1 `src/pulse_ledger/api.py` 의 ROUTES 와 응답 필드는 바뀌지 않는다.

## 10. 롤백 (Rollback)

적용 커밋을 revert 하고 v2 파일을 삭제한다. v1 경로는 변경되지 않아 영향이 없다.

## 11. 인계 메모 (Handoff Notes)

- 표에 없는 파일은 건드리지 않는다.
- 검증 명령은 저장소 루트에서 실행한다.
