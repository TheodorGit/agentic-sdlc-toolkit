"""Checks a dev plan: every acceptance criterion and UI contract item has one Coverage row."""

import re
import sys
from collections import Counter
from pathlib import Path

NAME = "plan_check.py"
ITEM = re.compile(r"^\s*[-*]\s+((?:AC|UI)-\d+)\s*:")
ROW = re.compile(r"^\s*\|\s*((?:AC|UI)-\d+)\s*\|")
SPEC = re.compile(r"^Spec:\s*`?([^\s`]+)`?\s*$", re.M)
CRITERIA, CONTRACT, COVERAGE = "acceptance criteria", "ui contract", "coverage"


class UsageError(Exception):
    pass


def read(path: Path, what: str) -> str:
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, ValueError) as exc:  # ValueError covers a decode error
        raise UsageError(f"cannot read {what} {path}: {exc}") from exc


def sections(text: str) -> dict:
    out, current = {}, None
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip().lower()
            out.setdefault(current, [])
        elif current is not None:
            out[current].append(line)
    return out


def items(secs: dict) -> list:
    found = [m.group(1) for line in secs.get(CRITERIA, []) if (m := ITEM.match(line))]
    found += [m.group(1) for line in secs.get(CONTRACT, []) if (m := ITEM.match(line))]
    return [i for i in found if i.startswith("AC-")] + [i for i in found if i.startswith("UI-")]


def check(plan: Path) -> list:
    text = read(plan, "plan")
    secs = sections(text)
    out = []
    spec = SPEC.search(text)
    if spec:
        path = Path(spec.group(1))
        if not path.is_file():
            return [f"Spec: {spec.group(1)} not found"]
        ids = items(sections(read(path, "spec")))
        own = items(secs)
        if own:
            out.append(f"plan defines {', '.join(own)} next to a Spec: line; cover the spec's "
                       "items instead and send a missing one back to the spec")
        if not ids:
            out.append(f"{spec.group(1)}: no '- AC-n:' or '- UI-n:' items to cover")
    else:
        ids = items(secs)
        if CRITERIA not in secs:
            out.append("## Acceptance criteria: missing; a plan with no Spec: line defines "
                       "its own '- AC-1: ...' items")
        elif not any(i.startswith("AC-") for i in ids):
            out.append("## Acceptance criteria: no '- AC-n:' line")
    out += [f"{i}: defined {n} times" for i, n in Counter(ids).items() if n > 1]
    if COVERAGE not in secs:
        out.append("## Coverage: missing; add one table row per AC-n and UI-n item")
        return out
    rows = [m.group(1) for line in secs[COVERAGE] if (m := ROW.match(line))]
    counts = Counter(rows)
    out += [f"## Coverage: no row for {i}" for i in dict.fromkeys(ids) if i not in counts]
    out += [f"## Coverage: row {i} names no defined item" for i in counts if i not in ids]
    out += [f"## Coverage: {i} has {n} rows" for i, n in counts.items() if n > 1]
    return out


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
    args = sys.argv[1:] if argv is None else argv
    try:
        if len(args) != 1:
            raise UsageError("usage: plan_check.py <plan.md>")
        problems = check(Path(args[0]))
    except UsageError as exc:
        sys.stderr.write(f"{NAME}: {exc}\n")
        return 2
    for line in problems:
        print(line)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
