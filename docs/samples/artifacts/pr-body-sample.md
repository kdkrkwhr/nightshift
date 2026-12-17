## 요약

부분 환불 스펙과 작업지시서입니다. v1 응답 필드는 동결 유지했습니다.

## 목표

운영자가 한 건의 송금 중 일부 금액만 되돌릴 수 있게 한다. 작업 후 `service.refund(entries, transfer_id, amount_cents)` 는 원 송금의 반대 방향 엔트리 `<id>-refund-out` / `<id>-refund-in` 을 금액만큼 append 하고, 원 엔트리는 그대로 둔다. `amount_cents` 를 생략하면 전액 환불이며 기존 `cancel_transfer` 와 같은 잔액 결과를 낸다.

## 스펙

- 스펙 파일: `specs/2026-12-14-partial-refund.md`
- SpecForge 검증: **PASS 100/100**
- 위험도: low

## 바뀌는 파일

- `specs/2026-12-14-partial-refund.md`

## 구현 순서

1. **Add refund() to the ledger service**
   `refund(entries, transfer_id, amount_cents=None) -> list[Entry]` 를 추가한다. `<id>-out`/`<id>-in` 이 없으면 `ValueError(f"unknown transfer: {transfer_id}")`. `amount_cents` 가 None 이면 원 금액 전액, 지정하면 그 금액. 이미 환불된 누적액 + 요청액 > 원 금액이면 `ValueError(f"refund exceeds transfer: {transfer_id}")`. 성공 시 `<id>-refund-out`(원 출금 계좌, +요청액) 과 `<id>-refund-in`(원 입금 계좌, -요청액) 을 append 한다.
   - 확인: `python -m pytest -q tests/test_refund.py` 가 통과한다.
2. **Write the refund tests**
   pytest 3케이스: 10,000원 송금의 3,000원 부분 환불 후 alice -7,000 / bob +7,000, 누적 환불이 원 금액을 넘으면 ValueError, 전액 환불 후 다시 환불하면 ValueError. 기존 테스트와 같은 `sys.path.insert` import 방식을 쓴다.
   - 확인: `python -m pytest -q` 가 12개 테스트로 통과한다.
3. **Record the refund rule in the architecture doc**
   Partial reversal 절에 refund 의 append 규칙과 누적 한도 규칙을 2문장으로 추가한다.
   - 확인: `git diff --stat docs/architecture.md` 에서 2줄 이상 추가를 확인한다.

## 검증

```bash
python -m unittest discover -s tests -v
python -m pytest -q
```

## 완료 기준

- [ ] `python -m pytest -q` 가 exit 0 이고 12개 테스트가 통과한다.
- [ ] 10,000원 송금의 3,000원 환불 후 balance(alice) == -7000, balance(bob) == 7000 이다.
- [ ] 누적 환불이 원 금액을 넘는 요청은 ValueError 를 낸다.
- [ ] `git status --porcelain` 에 Target Files 외 변경이 없다.
- [ ] 새 의존성이 추가되지 않는다.

## 확인이 필요한 항목

- 부분 환불을 1회로 제한할지, 누적 합계 검증으로 여러 번 허용할지 (권고: 누적 합계 검증으로 여러 번 허용한다. 운영 중 부분 환불이 실제로 나뉘어 들어온다.)

## 실행 정보

- 제목: [nightshift] 부분 환불 기능이 필요합니다. 송금 전체가 아니라 일부 금액만 되돌릴 수 있어야 하고, 원 거래 기록은 그대
- 이벤트: `evt-2026-12-14-001`
- 실행: `run-20261217-093936-001`
- 브랜치: `nightshift/run-20261217-093936-001` (base `main`)
- 이 설명은 Nightshift 가 만든 dry-run 초안입니다. 브랜치 생성과 push 는 하지 않았습니다.
