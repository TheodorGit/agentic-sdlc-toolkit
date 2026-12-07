"""Decides whether the newest QA report matches the work tree, so commit skips the verifier."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from review_scope import repo_root
from snapshot import state

RESULTS = "qa-results"
TREE = "tree.json"
FOLDER = re.compile(r"^(\d{8})-(\d+)$")
USAGE = "usage: qa_fresh.py [record <run dir>]   (run from inside the repo)"


def tree(root: Path) -> dict[str, str]:
    """The work tree as QA saw it: every non-ignored file except the reports themselves."""
    return {p: h for p, h in state(root).items() if not p.startswith(f"{RESULTS}/")}


def newest_report(root: Path) -> Path | None:
    """The qa.md of the latest dated folder; the folder number counts as a number."""
    found = []
    for folder in (root / RESULTS).glob("*/"):
        match = FOLDER.match(folder.name)
        if match and (folder / "qa.md").is_file():
            found.append(((match.group(1), int(match.group(2))), folder / "qa.md"))
    return max(found)[1] if found else None


def command_exit_codes(report: str) -> list[str]:
    """The last cell of each data row under `## Commands`."""
    codes, inside = [], False
    for line in report.splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower() == "commands"
        elif inside and line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not all(re.fullmatch(r":?-+:?", c) for c in cells) and cells[0].lower() != "command":
                codes.append(cells[-1])
    return codes


def stale_reason(root: Path, report: Path) -> str | None:
    """Why the report cannot stand in for the checks, or None when it can."""
    name = report.relative_to(root).as_posix()
    text = report.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    if len(lines) < 2 or lines[1].strip().lower() != "verdict: ready":
        return f"{name} is not Verdict: ready"
    codes = command_exit_codes(text)
    if not codes:
        return f"{name} lists no command"
    if any(code != "0" for code in codes):
        return f"{name} has a command with a non-zero exit code"
    saved = report.parent / TREE
    if not saved.is_file():
        return f"no {TREE} next to {name}"
    try:
        before = json.loads(saved.read_text(encoding="utf-8"))["files"]
    except (ValueError, KeyError, TypeError):
        return f"{TREE} next to {name} is not a saved work tree"
    if not isinstance(before, dict):
        return f"{TREE} next to {name} is not a saved work tree"
    now = tree(root)
    changed = sorted(p for p in set(before) | set(now) if before.get(p) != now.get(p))
    if changed:
        more = f" and {len(changed) - 1} more" if len(changed) > 1 else ""
        return f"{changed[0]}{more} changed since {name}"
    return None


def main(argv: list[str]) -> int:
    recording = len(argv) == 3 and argv[1] == "record"
    if len(argv) != 1 and not recording:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        root = repo_root()
        if recording:
            run = Path(argv[2])
            run.mkdir(parents=True, exist_ok=True)  # the qa.md Write that creates it comes later
            (run / TREE).write_text(json.dumps({"files": tree(root)}), encoding="utf-8")
            return 0
        report = newest_report(root)
        if report is None:
            print(f"not fresh: no report under {RESULTS}/")
            return 1
        reason = stale_reason(root, report)
    except (RuntimeError, OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"qa_fresh.py: {exc}", file=sys.stderr)
        return 2
    print(f"not fresh: {reason}" if reason else f"fresh: {report.relative_to(root).as_posix()}")
    return 1 if reason else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
