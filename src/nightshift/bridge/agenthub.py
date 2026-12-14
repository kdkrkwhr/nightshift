"""The Agent Hub side: a kanban board the agent may only add to after approval.

Card schema follows `kdkrkwhr/agent-hub`'s task model (id, title, lane, assignee, spec,
workorder, risk, links). The board here is a JSON file plus one markdown card per task so the
demo is readable without a database; in a real deployment the same payload goes to Agent Hub's
pipeline endpoint.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LANES = ("inbox", "planned", "in_progress", "blocked", "done")


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def load_board(board_dir: Path) -> dict[str, Any]:
    path = board_dir / "board.json"
    if not path.exists():
        return {"version": 1, "lanes": list(LANES), "cards": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save_board(board_dir: Path, board: dict[str, Any]) -> None:
    board_dir.mkdir(parents=True, exist_ok=True)
    (board_dir / "board.json").write_text(
        json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def next_card_id(board: dict[str, Any]) -> str:
    numbers = [0]
    for card in board.get("cards", []):
        digits = "".join(ch for ch in card.get("id", "") if ch.isdigit())
        if digits:
            numbers.append(int(digits))
    return f"NS-{max(numbers) + 1:03d}"


def add_card(
    board_dir: Path,
    *,
    title: str,
    lane: str,
    workorder_md: str,
    spec_path: str,
    event_id: str,
    run_id: str,
    risk: str,
    verification: dict[str, Any],
    assignee: str = "coding-agent",
    tags: list[str] | None = None,
) -> dict[str, Any]:
    if lane not in LANES:
        raise ValueError(f"unknown lane: {lane}")
    board = load_board(board_dir)
    card_id = next_card_id(board)
    cards_dir = board_dir / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    card_path = cards_dir / f"{card_id}.md"
    card_path.write_text(workorder_md, encoding="utf-8")

    card = {
        "id": card_id,
        "title": title,
        "lane": lane,
        "assignee": assignee,
        "created_by": "nightshift",
        "created_at": _now(),
        "risk": risk,
        "event_id": event_id,
        "run_id": run_id,
        "spec_path": spec_path,
        "workorder_path": str(card_path.relative_to(board_dir.parent)),
        "verification": {
            "verdict": verification.get("verdict", ""),
            "score": verification.get("score", 0),
        },
        "tags": tags or [],
    }
    board.setdefault("cards", []).append(card)
    save_board(board_dir, board)
    return card


def cards_in_lane(board_dir: Path, lane: str) -> list[dict[str, Any]]:
    return [card for card in load_board(board_dir).get("cards", []) if card.get("lane") == lane]
