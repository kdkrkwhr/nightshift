"""Read the event stream. A file of JSON lines is what a webhook listener would append to."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .models import Event


class EventStreamError(RuntimeError):
    pass


def resolve_head(event: Event, repo: Path) -> Event:
    """Resolve `"head": "$HEAD"` to the target repository's current commit.

    The demo event stream is static, but a `repo_change` event must name the commit that is
    actually checked out, otherwise the agent would read a commit that does not exist.
    """
    if event.payload.get("head") != "$HEAD":
        return event
    try:
        head = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=20
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        head = ""
    event.payload["head"] = head or "0000000"
    return event


def load_events(path: Path | str) -> list[Event]:
    target = Path(path)
    if not target.exists():
        raise EventStreamError(f"이벤트 파일이 없습니다: {target}")
    text = target.read_text(encoding="utf-8").strip()
    if not text:
        return []

    raw: list[dict]
    if text.lstrip().startswith("["):
        raw = json.loads(text)
    else:
        raw = [json.loads(line) for line in text.splitlines() if line.strip()]

    events: list[Event] = []
    seen: set[str] = set()
    for item in raw:
        event = Event.from_dict(item)
        if event.id in seen:
            raise EventStreamError(f"이벤트 id가 중복됩니다: {event.id}")
        seen.add(event.id)
        events.append(event)
    return events


def find_event(path: Path | str, event_id: str) -> Event:
    for event in load_events(path):
        if event.id == event_id:
            return event
    raise EventStreamError(f"이벤트를 찾을 수 없습니다: {event_id}")
