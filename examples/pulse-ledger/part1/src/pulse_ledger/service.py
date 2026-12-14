"""Ledger operations. Pure functions: an entry list in, a new entry list out.

The ledger is append-only. `transfer()` adds two entries; `cancel_transfer()` adds
two opposite entries. `balance()` derives the current amount from the whole list,
so no running total is ever stored.
"""

from __future__ import annotations

from .models import Entry


def _find(entries: list[Entry], entry_id: str) -> Entry | None:
    for entry in entries:
        if entry.entry_id == entry_id:
            return entry
    return None


def transfer(
    entries: list[Entry],
    source: str,
    destination: str,
    amount_cents: int,
    transfer_id: str,
) -> list[Entry]:
    """Move `amount_cents` from `source` to `destination` by appending two entries."""
    if amount_cents <= 0:
        raise ValueError("amount_cents must be positive")
    if source == destination:
        raise ValueError("source and destination must differ")
    if _find(entries, f"{transfer_id}-out") is not None:
        raise ValueError(f"duplicate transfer id: {transfer_id}")

    return [
        *entries,
        Entry(
            entry_id=f"{transfer_id}-out",
            account=source,
            amount_cents=-amount_cents,
            memo=f"transfer {transfer_id} to {destination}",
        ),
        Entry(
            entry_id=f"{transfer_id}-in",
            account=destination,
            amount_cents=amount_cents,
            memo=f"transfer {transfer_id} from {source}",
        ),
    ]


def cancel_transfer(entries: list[Entry], transfer_id: str) -> list[Entry]:
    """Reverse a transfer by appending two opposite entries."""
    out = _find(entries, f"{transfer_id}-out")
    incoming = _find(entries, f"{transfer_id}-in")
    if out is None or incoming is None:
        raise ValueError(f"unknown transfer: {transfer_id}")
    if _find(entries, f"{transfer_id}-cancel-out") is not None:
        raise ValueError(f"already cancelled: {transfer_id}")

    return [
        *entries,
        Entry(
            entry_id=f"{transfer_id}-cancel-out",
            account=out.account,
            amount_cents=-out.amount_cents,
            memo=f"cancel {transfer_id}",
        ),
        Entry(
            entry_id=f"{transfer_id}-cancel-in",
            account=incoming.account,
            amount_cents=-incoming.amount_cents,
            memo=f"cancel {transfer_id}",
        ),
    ]


def balance(entries: list[Entry], account: str) -> int:
    """Current balance in cents, derived by summing every entry of the account."""
    return sum(entry.amount_cents for entry in entries if entry.account == account)


def balances(entries: list[Entry]) -> dict[str, int]:
    """Balance per account for every account that appears in the ledger."""
    result: dict[str, int] = {}
    for entry in entries:
        result[entry.account] = result.get(entry.account, 0) + entry.amount_cents
    return result
