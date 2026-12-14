# Task Specification: shrink the transfer response schema

> specforge · REPO_DOCS mode · target: pulse-ledger · generated: 2026-12-14
>
> Source of truth: `AGENTS.md` (public API rules) and `docs/architecture.md` (API adapter).

## 1. Objective

Reduce the `POST /transfers` response to two fields, `transfer_id` and `amount_cents`, so mobile
clients stop depending on echo-back fields. After this task, `src/pulse_ledger/api.py` returns only
those two keys and `tests/test_api.py` asserts the smaller shape.

**Non-goals**

- Changing the cancel or balance endpoints.
- Changing how entries are stored.

## 2. Evidence Ledger

| # | Claim | Evidence | Confidence |
|---|---|---|---|
| E1 | The transfer handler echoes five request fields | `src/pulse_ledger/api.py` (`post_transfer`) | high |
| E2 | Tests assert the echoed fields | `tests/test_api.py` (`test_post_transfer_returns_frozen_fields`) | high |
| E3 | The architecture note describes the adapter as a thin map | `docs/architecture.md` (`## API adapter`) | high |

## 3. Assumptions & Unknowns

| ID | Assumption | Why it is safe | How to falsify |
|---|---|---|---|
| A1 | Mobile clients read only `transfer_id` and `amount_cents` | Two client teams confirmed it in the issue thread | grep the mobile client for `body["destination"]` |
| A2 | No internal job reads the echoed fields | Only the HTTP adapter touches the response | grep the repository for `entry_count` |

**Open questions**

- [ ] Should v1 keep `source` and `destination` for one release? Recommendation: no, the schema is
      consumed by two first-party clients only — owner: platform lead.

## 4. Scope

### In scope

- `src/pulse_ledger/api.py` response shape for `POST /transfers`.
- `tests/test_api.py` assertions for the new shape.
- `docs/architecture.md` note about the v1 field list.

### Out of scope

- Cancel and balance endpoints.
- Store format or entry model changes.

## 5. 변경 대상 파일 (Target Files)

| 파일 | 동작 | 목적 |
|---|---|---|
| `src/pulse_ledger/api.py` | MODIFY | transfer 응답을 두 필드로 축소 |
| `tests/test_api.py` | MODIFY | 새 응답 형태 검증 |
| `docs/architecture.md` | MODIFY | v1 필드 목록 갱신 |

## 6. 구현 단계 (Implementation Steps)

### Step 1 — Shrink the response

- **Files:** `src/pulse_ledger/api.py`
- **Change:** `post_transfer` returns `{"transfer_id": ..., "amount_cents": ...}` only.
- **Why:** E1
- **Verify:** `python -m pytest -q tests/test_api.py` passes.

### Step 2 — Update the assertions

- **Files:** `tests/test_api.py`
- **Change:** `test_post_transfer_returns_frozen_fields` asserts the exact two-key response.
- **Why:** E2
- **Verify:** `python -m pytest -q` passes with 9 tests.

## 7. 가드레일 (Guardrails)

- Never hand-edit dependency lockfiles. Regenerate them with the package manager.
- Do not modify files outside the Target Files table.

## 8. 검증 (Verification)

### Commands

```bash
python -m pytest -q
```

### Expected result

- Exit code 0 with 9 tests passing.

## 9. 완료 기준 (Done Criteria)

- [ ] `python -m pytest -q` exits 0 with 9 tests passing.
- [ ] `POST /transfers` returns exactly `transfer_id` and `amount_cents`.
- [ ] `docs/architecture.md` lists the new response fields.

## 10. 롤백 (Rollback)

Revert the commit; the previous two functions are restored from `main`.

## 11. 인계 메모 (Handoff Notes)

- Mobile clients must ship before this merges.
