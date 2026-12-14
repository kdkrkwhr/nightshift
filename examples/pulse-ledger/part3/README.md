# pulse-ledger

Append-only double-entry ledger used by the pulse product team for internal transfers.

- Every amount is an **integer KRW cent** (`amount_cents`). There is no float money anywhere.
- A transfer appends two entries, `<id>-out` and `<id>-in`. Nothing is ever mutated or deleted.
- A cancel appends two opposite entries (`<id>-cancel-out`, `<id>-cancel-in`).
- Balances are derived by summing entries; they are never stored.

## Layout

```
src/pulse_ledger/models.py    Entry / Transfer dataclasses
src/pulse_ledger/service.py   transfer, cancel_transfer, balance
src/pulse_ledger/store.py     JSON file persistence
src/pulse_ledger/api.py       thin HTTP adapter (dict in / dict out)
tests/                        pytest suite
docs/architecture.md          entry, reversal and API adapter design
AGENTS.md                     binding rules for human and agent changes
```

## Run the API adapter locally

```bash
PYTHONPATH=src python3 -c "from pulse_ledger import api; print(api.ROUTES)"
```

## Development

```bash
python -m pytest -q
```
