# Agent rules — pulse-ledger

These rules are binding for any human or agent change in this repository.

## Public API compatibility

`POST /transfers` returns exactly `transfer_id`, `source`, `destination`, `amount_cents`,
`currency` (and `entry_count`). These v1 fields are frozen: removing, renaming or retyping one is a
breaking change and needs an approved RFC in `docs/rfcs/` first. New fields are additive only and
must be documented in `docs/architecture.md`.

`POST /transfers/cancel` and `GET /accounts/{account}/balance` follow the same rule.

## Money

All monetary amounts are integer KRW cents (`amount_cents`). Never introduce floats, `Decimal`
rounding, or a currency conversion in the ledger core.

## Append-only ledger

Entries are immutable. A correction, cancellation or refund appends new entries; it never edits or
deletes an existing entry. `balance()` stays derived, never stored.

## Dependencies and locks

Never hand-edit `requirements.txt` or a lock file. Regenerate the lock with the project tool
(`uv lock`) and commit the regenerated file together with its manifest change.

## Tests

`python -m pytest -q` must stay green. Do not weaken an existing assertion in
`tests/test_service.py` or `tests/test_api.py` to make a change pass; add a new test instead.

## Scope

Do not reformat unrelated code, reorder imports, or rename public functions as part of a feature
change.
