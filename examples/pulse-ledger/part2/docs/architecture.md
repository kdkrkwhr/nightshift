# pulse-ledger architecture

## Entry model

The ledger is a single append-only list of `Entry` records. Each record has a signed
`amount_cents` and belongs to one account. Two entries make a transfer:

```
tr-0001-out  alice  -10000
tr-0001-in   bob    +10000
```

`balance(entries, account)` sums the account's entries. There is no stored running total, so a
balance can never drift from the entries that produced it.

## Reversal model

`cancel_transfer(entries, transfer_id)` appends the opposite pair:

```
tr-0001-cancel-out  alice  +10000
tr-0001-cancel-in   bob    -10000
```

The original pair stays in the list, which keeps the audit trail intact. A second cancel of the
same transfer raises `ValueError` because `tr-0001-cancel-out` already exists.

## What does not exist yet

- Partial reversal. `cancel_transfer()` reverses the full amount of the transfer. There is no
  `amount_cents` argument and no partial-refund entry pair.
- A v2 router. `src/pulse_ledger/api.py` holds a single `ROUTES` table for v1.

## API adapter

`api.py` maps request dicts to `(status, body)` tuples. It imports no web framework; the deployment
supplies the router. Response fields for v1 are frozen (see `AGENTS.md`).

## Verification

```bash
python -m pytest -q
```

The suite covers append-only transfer, reversal, double-cancel rejection, the frozen transfer
response fields and the 409 mapping for an unknown transfer.
