"""Thin HTTP adapter: a request dict in, an (status, body) tuple out.

No web framework is imported here so the ledger stays testable without one. The
deployment wraps these functions with its own router.
"""

from __future__ import annotations

from . import service
from .models import Entry


def post_transfer(entries: list[Entry], payload: dict) -> tuple[int, dict]:
    try:
        result = service.transfer(
            entries,
            source=payload["source"],
            destination=payload["destination"],
            amount_cents=int(payload["amount_cents"]),
            transfer_id=payload["transfer_id"],
        )
    except KeyError as exc:
        return 400, {"error": f"missing field: {exc.args[0]}"}
    except ValueError as exc:
        return 400, {"error": str(exc)}
    return 201, {
        "transfer_id": payload["transfer_id"],
        "source": payload["source"],
        "destination": payload["destination"],
        "amount_cents": int(payload["amount_cents"]),
        "currency": "KRW",
        "entry_count": len(result),
    }


def post_transfer_cancel(entries: list[Entry], payload: dict) -> tuple[int, dict]:
    try:
        result = service.cancel_transfer(entries, payload["transfer_id"])
    except KeyError as exc:
        return 400, {"error": f"missing field: {exc.args[0]}"}
    except ValueError as exc:
        return 409, {"error": str(exc)}
    return 200, {"transfer_id": payload["transfer_id"], "entry_count": len(result)}


def get_balance(entries: list[Entry], account: str) -> tuple[int, dict]:
    return 200, {"account": account, "balance_cents": service.balance(entries, account)}


ROUTES = {
    ("POST", "/transfers"): post_transfer,
    ("POST", "/transfers/cancel"): post_transfer_cancel,
    ("GET", "/accounts/{account}/balance"): get_balance,
}
