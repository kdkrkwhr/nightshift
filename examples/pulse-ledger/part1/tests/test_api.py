import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pulse_ledger import api  # noqa: E402
from pulse_ledger.service import transfer  # noqa: E402


@pytest.fixture()
def entries():
    return transfer([], "alice", "bob", 25_000, "tr-0100")


def test_post_transfer_returns_frozen_fields(entries):
    status, body = api.post_transfer(
        entries, {"source": "alice", "destination": "carol", "amount_cents": 1_000, "transfer_id": "tr-0101"}
    )
    assert status == 201
    assert set(body) >= {"transfer_id", "source", "destination", "amount_cents", "currency"}
    assert body["currency"] == "KRW"


def test_post_transfer_missing_field(entries):
    status, body = api.post_transfer(entries, {"source": "alice"})
    assert status == 400
    assert "missing field" in body["error"]


def test_cancel_unknown_transfer_is_409(entries):
    status, _ = api.post_transfer_cancel(entries, {"transfer_id": "tr-9999"})
    assert status == 409


def test_balance_endpoint(entries):
    status, body = api.get_balance(entries, "bob")
    assert status == 200
    assert body["balance_cents"] == 25_000
