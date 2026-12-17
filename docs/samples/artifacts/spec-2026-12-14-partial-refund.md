# Task Specification: partial refund for pulse-ledger

> nightshift · specforge 검증 루프 · target: pulse-ledger · generated: 2026-12-17
>
> 이 문서는 저장소 원문과 specforge 스캔 결과에 근거합니다. 각 주장은 `path:line` 근거 또는
> 가정 항목 중 하나로만 표기합니다.

## 1. 목표 (Objective)

운영자가 한 건의 송금 중 일부 금액만 되돌릴 수 있게 한다. 작업 후 `service.refund(entries, transfer_id, amount_cents)` 는 원 송금의 반대 방향 엔트리 `<id>-refund-out` / `<id>-refund-in` 을 금액만큼 append 하고, 원 엔트리는 그대로 둔다. `amount_cents` 를 생략하면 전액 환불이며 기존 `cancel_transfer` 와 같은 잔액 결과를 낸다.


**정렬된 목표:** 제품 요구를 바로 실행 가능한 스펙으로 바꿔 개발 병목을 줄인다 — 이 작업은 그 목표에 직접 기여합니다.

요청 원문: "부분 환불 기능이 필요합니다. 송금 전체가 아니라 일부 금액만 되돌릴 수 있어야 하고, 원 거래 기록은 그대로 남아야 합니다." — 표에 적힌 파일 밖은 수정하지 않는다.

**Non-goals**

- v2 API 라우터 분리
- 통화 변환
- DB 영속화 변경

## 2. 근거 (Evidence Ledger)

| # | 주장 | 근거 | 신뢰도 |
|---|---|---|---|
| E1 | 송금은 반대 부호 엔트리 두 개를 append 한다 | `src/pulse_ledger/service.py:20` | high |
| E2 | 취소는 cancel_transfer 가 반대 엔트리를 append 한다 | `src/pulse_ledger/service.py:52` | high |
| E3 | 잔액은 엔트리 합계로 계산한다 | `src/pulse_ledger/service.py:78` | high |
| E4 | 부분 반전(partial reversal)은 아직 구현이 없다 | `docs/architecture.md:30` | high |
| E5 | 테스트는 pytest 로 실행한다 | `tests/test_service.py` | high |

## 3. 가정과 미확인 (Assumptions)

| ID | 가정 | 안전한 이유 | 반증 방법 |
|---|---|---|---|
| A1 | 부분 환불도 원 엔트리를 남기고 반대 엔트리를 append 하는 방식이다. | `docs/architecture.md` 의 reversal 모델이 append-only 를 고정한다. | `docs/architecture.md` 의 Partial reversal 절을 다시 읽고 원장 불변 규칙 확인 |
| A2 | 같은 송금에 부분 환불을 여러 번 호출할 수 있고, 누적 환불액이 원 금액을 넘으면 ValueError 다. | `AGENTS.md` 의 append-only 규칙과 기존 ValueError → 400 매핑을 그대로 쓴다. | `tests/test_service.py` 의 cancel 테스트와 `src/pulse_ledger/api.py` 의 ValueError 매핑 확인 |
| A3 | v1 응답 필드는 동결이라 refund 는 API 를 통하지 않고 서비스 함수로만 추가한다. | `AGENTS.md` 의 Public API compatibility 절이 v1 필드를 frozen 으로 정한다. | `AGENTS.md` 의 Public API compatibility 절 확인 |

**Open questions**

- [ ] 부분 환불을 1회로 제한할지, 누적 합계 검증으로 여러 번 허용할지 — 권고: 누적 합계 검증으로 여러 번 허용한다. 운영 중 부분 환불이 실제로 나뉘어 들어온다.

## 4. 범위 (Scope)

### In scope

- `src/pulse_ledger/service.py` 에 refund() 와 누적 환불 금액 검증 추가
- 부분 환불·누적 초과·중복 전액 환불 테스트 추가
- `docs/architecture.md` 의 Partial reversal 절에 refund 규칙 기록

### Out of scope

- `src/pulse_ledger/api.py` 의 v1 응답 필드 변경
- 정산 리포트, 통화 변환, 저장소 형식 변경

## 5. 변경 대상 파일 (Target Files)

| 파일 | 동작 | 목적 |
|---|---|---|
| ` | s | r | c | / | p | u | l | s | e | _ | l | e | d | g | e | r | / | s | e | r | v | i | c | e | . | p | y | ` |   | | |   | M | O | D | I | F | Y |   | | |   | r | e | f | u | n | d | ( | ) |   | 와 |   | 누 | 적 |   | 환 | 불 |   | 검 | 증 |   | 추 | 가 |
| ` | [ | N | E | W | ] |   | [ | N | E | W | ] |   | t | e | s | t | s | / | t | e | s | t | _ | r | e | f | u | n | d | . | p | y | ` |   | | |   | C | R | E | A | T | E |   | [ | N | E | W | ] |   | | |   | 부 | 분 |   | 환 | 불 |   | 3 | 케 | 이 | 스 |
| ` | d | o | c | s | / | a | r | c | h | i | t | e | c | t | u | r | e | . | m | d | ` |   | | |   | M | O | D | I | F | Y |   | | |   | P | a | r | t | i | a | l |   | r | e | v | e | r | s | a | l |   | 절 | 에 |   | r | e | f | u | n | d |   | 규 | 칙 |   | 기 | 록 |

표에 없는 파일은 수정 범위 밖입니다.

## 6. 구현 단계 (Implementation Steps)

### Step 1 — Add refund() to the ledger service

- **Files:** `src/pulse_ledger/service.py`
- **Change:** `refund(entries, transfer_id, amount_cents=None) -> list[Entry]` 를 추가한다. `<id>-out`/`<id>-in` 이 없으면 `ValueError(f"unknown transfer: {transfer_id}")`. `amount_cents` 가 None 이면 원 금액 전액, 지정하면 그 금액. 이미 환불된 누적액 + 요청액 > 원 금액이면 `ValueError(f"refund exceeds transfer: {transfer_id}")`. 성공 시 `<id>-refund-out`(원 출금 계좌, +요청액) 과 `<id>-refund-in`(원 입금 계좌, -요청액) 을 append 한다.
- **Why:** E1, E2, E3, A1, A2
- **Verify:** `python -m pytest -q tests/test_refund.py` 가 통과한다.
### Step 2 — Write the refund tests

- **Files:** `[NEW] tests/test_refund.py`
- **Change:** pytest 3케이스: 10,000원 송금의 3,000원 부분 환불 후 alice -7,000 / bob +7,000, 누적 환불이 원 금액을 넘으면 ValueError, 전액 환불 후 다시 환불하면 ValueError. 기존 테스트와 같은 `sys.path.insert` import 방식을 쓴다.
- **Why:** 완료 기준을 테스트로 고정한다.
- **Verify:** `python -m pytest -q` 가 12개 테스트로 통과한다.
### Step 3 — Record the refund rule in the architecture doc

- **Files:** `docs/architecture.md`
- **Change:** Partial reversal 절에 refund 의 append 규칙과 누적 한도 규칙을 2문장으로 추가한다.
- **Why:** A1, A2 를 다음 사람이 문서로 확인할 수 있게 한다.
- **Verify:** `git diff --stat docs/architecture.md` 에서 2줄 이상 추가를 확인한다.

## 7. 가드레일 (Guardrails)

- Never hand-edit dependency lockfiles. Regenerate them with the project's package manager instead.
- Treat binary and generated assets as read-only unless the task explicitly targets them.
- Prefer additive changes; do not delete or rewrite files outside the task's stated scope.
- `uv.lock` 직접 수정·`requirements.txt` 손편집은 금지이며 필요하면 도구로 재생성한다.

## 8. 검증 (Verification)

### Commands

```bash
python -m unittest discover -s tests -v
python -m pytest -q
```

### Expected result

- `python -m pytest -q` 가 exit 0 으로 끝나고 12개 테스트가 보고된다.

## 9. 완료 기준 (Done Criteria)

- [ ] `python -m pytest -q` 가 exit 0 이고 12개 테스트가 통과한다.
- [ ] 10,000원 송금의 3,000원 환불 후 balance(alice) == -7000, balance(bob) == 7000 이다.
- [ ] 누적 환불이 원 금액을 넘는 요청은 ValueError 를 낸다.
- [ ] `git status --porcelain` 에 Target Files 외 변경이 없다.
- [ ] 새 의존성이 추가되지 않는다.

## 10. 롤백 (Rollback)

적용 커밋을 revert 하고 `src/pulse_ledger/service.py`, `docs/architecture.md` 만 되돌린다. 데이터 마이그레이션은 없다.

## 11. 인계 메모 (Handoff Notes)

- 표에 없는 파일은 건드리지 않는다.
- 검증 명령은 저장소 루트에서 실행한다.
