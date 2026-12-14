import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pulse_ledger.models import Entry  # noqa: E402
from pulse_ledger.service import balance, cancel_transfer, transfer  # noqa: E402


def test_transfer_appends_two_entries():
    entries = transfer([], "alice", "bob", 10_000, "tr-0001")
    assert [entry.entry_id for entry in entries] == ["tr-0001-out", "tr-0001-in"]
    assert balance(entries, "alice") == -10_000
    assert balance(entries, "bob") == 10_000


def test_transfer_rejects_non_positive_amount():
    with pytest.raises(ValueError):
        transfer([], "alice", "bob", 0, "tr-0002")


def test_cancel_restores_both_balances():
    entries = transfer([], "alice", "bob", 10_000, "tr-0001")
    entries = cancel_transfer(entries, "tr-0001")
    assert balance(entries, "alice") == 0
    assert balance(entries, "bob") == 0
    assert len(entries) == 4


def test_cancel_twice_raises():
    entries = cancel_transfer(transfer([], "alice", "bob", 10_000, "tr-0001"), "tr-0001")
    with pytest.raises(ValueError):
        cancel_transfer(entries, "tr-0001")


def test_cancel_unknown_transfer_raises():
    with pytest.raises(ValueError):
        cancel_transfer([Entry("x-out", "a", -1)], "missing")
