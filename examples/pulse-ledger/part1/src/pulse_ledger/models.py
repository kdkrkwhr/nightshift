"""Domain models. Money is always an integer number of KRW cents."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

DEFAULT_CURRENCY = "KRW"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class Entry:
    """One signed line in the ledger.

    `amount_cents` is signed: negative leaves an account, positive enters it.
    Entries are immutable; a correction is a new pair of entries, never an edit.
    """

    entry_id: str
    account: str
    amount_cents: int
    currency: str = DEFAULT_CURRENCY
    memo: str = ""
    created_at: str = field(default_factory=_now)


@dataclass(frozen=True)
class Transfer:
    """A request to move money between two accounts."""

    transfer_id: str
    source: str
    destination: str
    amount_cents: int
    currency: str = DEFAULT_CURRENCY
