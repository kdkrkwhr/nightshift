# Task Specification: partial refund v2 (amount required, v2 router)

- 이벤트: `evt-2026-12-14-003`
- 실행(run): `run-20261214-175915-003`
- 스펙: `specs/2026-12-14-partial-refund-v2.md`
- 검증: **PASS 100/100** (specforge)
- 위험도: **low**
- 담당: 다음 코딩 에이전트 (Claude Code / Codex / Cursor)

## 목표

1차 스펙을 정정한다. (1) 부분 환불은 `amount_cents` 를 필수 인자로 받는다. (2) 새 엔드포인트는 기존 v1 `api.py` 를 건드리지 않고 `[NEW] src/pulse_ledger/api_v2.py` 의 별도 라우터로 분리한다. 정정 후에도 `python -m pytest -q` 는 전부 통과해야 한다.

## 대상 파일

- `src/pulse_ledger/service.py` — MODIFY: refund 의 amount_cents 필수화
- `src/pulse_ledger/api_v2.py` — CREATE [NEW]: v2 refund 라우터
- `[NEW] tests/test_api_v2.py` — CREATE [NEW]: v2 핸들러 3케이스
- `docs/architecture.md` — MODIFY: v2 라우터 분리 기록

## 구현 순서

1. Make amount_cents required in refund() — `refund(entries, transfer_id, amount_cents: int)` 로 시그니처를 바꾸고 amount_cents <= 0 이면 ValueError 를 낸다.
2. Add the v2 refund router — `[NEW] src/pulse_ledger/api_v2.py` 에 `post_transfer_refund(entries, payload)` 를 추가해 200 과 `{transfer_id, refunded_amount_cents, entry_count}` 를 돌려주고, ROUTES 에 `("POST", "/v2/transfers/refund")` 를 등록한다.
3. Test the v2 router and update the architecture note — v2 핸들러 3케이스(정상·미존재 송금 409·금액 누락 400)를 추가하고 docs 에 v2 분리 이유를 적는다.

## 검증

```bash
python -m unittest discover -s tests -v
python -m pytest -q
```

## 완료 기준

- [ ] `python -m pytest -q` 가 exit 0 이고 18개 테스트가 통과한다.
- [ ] `POST /v2/transfers/refund` 가 정상 요청에 200 과 refunded_amount_cents 를 돌려준다.
- [ ] 미존재 송금 환불은 409, amount_cents 누락은 400 이다.
- [ ] v1 `src/pulse_ledger/api.py` 의 ROUTES 와 응답 필드는 바뀌지 않는다.

## 확인이 필요한 항목

- v2 응답에 refunded_amount_cents 를 포함할지 (권고: 포함한다. 부분 환불은 금액이 핵심 정보라서 v2 응답에 남긴다.)

## 롤백

적용 커밋을 revert 하고 v2 파일을 삭제한다. v1 경로는 변경되지 않아 영향이 없다.
