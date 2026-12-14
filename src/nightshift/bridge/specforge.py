"""The verification loop, borrowed from the user's own `specforge` skill.

We do not re-implement the checks: `scan_context.py` and `verify_spec.py` are executed as they
ship, so a spec that passes here passes in the author's CLI too. That is the point — the agent
inherits a verifier its owner already trusts instead of inventing one.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


class SpecforgeError(RuntimeError):
    pass


def _run(script: Path, args: list[str], timeout: int = 120) -> str:
    if not script.exists():
        raise SpecforgeError(
            f"specforge 스크립트를 찾을 수 없습니다: {script}\n"
            "refs/specforge 를 클론하고 SPECFORGE_HOME 을 지정하세요."
        )
    proc = subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if proc.returncode not in (0, 1):
        raise SpecforgeError(f"{script.name} 실패(exit {proc.returncode}): {proc.stderr.strip()[:400]}")
    return proc.stdout


def scan_context(scripts: Path, target: Path, max_depth: int = 3) -> dict:
    raw = _run(scripts / "scan_context.py", ["--target", str(target), "--format", "json", "--max-depth", str(max_depth)])
    return json.loads(raw)


def verify_spec(scripts: Path, spec: Path, target: Path, strict: bool = True) -> dict:
    args = ["--spec", str(spec), "--target", str(target), "--format", "json"]
    if strict:
        args.append("--strict")
    raw = _run(scripts / "verify_spec.py", args)
    return json.loads(raw)


def failing_findings(result: dict) -> list[str]:
    """Human-readable failures, one line each, from a verify result."""
    findings: list[str] = []
    for check in result.get("checks", []):
        if check.get("status") == "fail":
            findings.append(f"[{check['id']}] {check['summary']}")
            findings.extend(f"  - {detail}" for detail in check.get("details", [])[:5])
    return findings


def missing_paths(result: dict) -> list[str]:
    """Paths the verifier says do not exist and are not marked [NEW]."""
    paths: list[str] = []
    for check in result.get("checks", []):
        if check.get("id") != "path-existence":
            continue
        for detail in check.get("details", []):
            if "does not exist" in detail and "`" in detail:
                paths.append(detail.split("`")[1])
    return paths
