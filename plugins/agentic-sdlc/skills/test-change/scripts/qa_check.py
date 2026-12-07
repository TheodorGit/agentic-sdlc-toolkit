"""Checks a QA report: risks, one Coverage row per plan item, known values, and the verdict rule."""

import importlib.util
import re
import sys
from pathlib import Path

NAME = "qa_check.py"
PLAN_CHECK = Path(__file__).resolve().parents[2] / "plan-change" / "scripts" / "plan_check.py"
PLAN = re.compile(r"^Plan:\s*`?([^\s`]+)`?\s*$")
VERDICT = re.compile(r"^Verdict:\s*(.*?)\s*$")
RISK = re.compile(r"^\s*-\s+(R-\d+)\s+\((high|medium|low)\):\s*\S")
FINDING = re.compile(r"^\s*-\s+(F-\d+)\b")
ID = re.compile(r"^(?:AC|UI|R)-\d+$")
VERDICTS = ("ready", "ready with conditions", "not ready")
TECHNIQUES = ("happy path", "partition", "boundary", "decision table", "state transition",
              "error guessing", "none applies")
LEVELS = ("unit", "integration", "e2e")
STATUSES = ("covered", "added", "failing", "gap")
CELLS = 6


class UsageError(Exception):
    pass


def load_plan_check():
    spec = importlib.util.spec_from_file_location("agentic_sdlc_plan_check", PLAN_CHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def plan_items(pc, plan: Path) -> tuple[list, list]:
    """Return the ids the report must cover and any problem reading them."""
    if not plan.is_file():
        return [], [f"Plan: {plan.as_posix()} not found"]
    text = pc.read(plan, "plan")
    spec = pc.SPEC.search(text)
    if not spec:
        return pc.items(pc.sections(text)), []
    path = Path(spec.group(1))
    if not path.is_file():
        return [], [f"{plan.as_posix()}: Spec: {spec.group(1)} not found"]
    return pc.items(pc.sections(pc.read(path, "spec"))), []


def cells_of(line: str) -> list:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def cell_path(cell: str) -> str:
    return cell.strip().strip("`").split("::", 1)[0].strip()


def rows_of(lines: list, out: list) -> list:
    """Return (item, technique, level, test, status, note) for each Coverage row."""
    rows = []
    for line in lines:
        if not line.strip().startswith("|"):
            continue
        cells = cells_of(line)
        if all(re.fullmatch(r":?-+:?", c) for c in cells) or cells[0].lower() == "item":
            continue
        if len(cells) != CELLS:
            out.append(f"## Coverage: row '{cells[0]}' has {len(cells)} cells, expected {CELLS}")
            continue
        item, technique, level, test, status, note = cells
        rows.append((item.strip("`"), technique.strip("`").lower(), level.strip("`").lower(),
                     test, status.strip("`").lower(), note))
    return rows


def expected_verdict(rows: list, risks: dict, findings: list) -> tuple[str, str]:
    """Return the verdict the rule gives and the rows or findings that decide it."""
    by_item = {}
    for row in rows:
        by_item.setdefault(row[0], []).append(row[4])
    blocking = []
    for item, statuses in by_item.items():
        needs = item.startswith(("AC-", "UI-")) or risks.get(item) == "high"
        if "failing" in statuses and item.startswith(("AC-", "UI-")):
            blocking.append(f"{item} has a failing row")
        elif needs and all(s == "gap" for s in statuses):
            blocking.append(f"{item} has only gap rows")
    if blocking:
        return "not ready", "; ".join(blocking)
    weak = [f"{item} has a {s} row" for item, statuses in by_item.items()
            for s in ("failing", "gap") if s in statuses]
    weak += [f"{f} is a finding" for f in findings]
    if weak:
        return "ready with conditions", "; ".join(weak)
    return "ready", "no failing or gap row and no finding"


def check(report: str) -> list:
    pc = load_plan_check()
    lines = report.removeprefix("\N{ZERO WIDTH NO-BREAK SPACE}").splitlines()
    first = PLAN.match(lines[0]) if lines else None
    if not first:
        return ["line 1 must be 'Plan: <path to the plan>'"]
    try:
        ids, out = plan_items(pc, Path(first.group(1)))
    except pc.UsageError as exc:
        return [str(exc)]
    if out:
        return out
    second = VERDICT.match(lines[1]) if len(lines) > 1 else None
    verdict = second.group(1).lower() if second else ""
    if verdict not in VERDICTS:
        out.append(f"line 2 must be 'Verdict: ' and one of {', '.join(VERDICTS)}")
        verdict = ""
    secs = pc.sections(report)
    for name in ("risks", "coverage", "findings"):
        if name not in secs:
            out.append(f"## {name.capitalize()}: section missing")
    risks = {}
    for line in secs.get("risks", []):
        if not line.strip():
            continue
        match = RISK.match(line)
        if match:
            risks[match.group(1)] = match.group(2)
        else:
            out.append(f"## Risks: '{line.strip()}' is not '- R-n (high|medium|low): <risk>'")
    findings = [m.group(1) for line in secs.get("findings", []) if (m := FINDING.match(line))]
    rows = rows_of(secs.get("coverage", []), out)
    known = set(ids) | set(risks)
    seen = {r[0] for r in rows}
    out += [f"## Coverage: no row for {i}" for i in [*dict.fromkeys(ids), *risks] if i not in seen]
    for item, technique, level, test, status, note in rows:
        if not ID.match(item) or item not in known:
            out.append(f"## Coverage: row {item} names no item of the plan or risk of the report")
            continue
        if technique not in TECHNIQUES:
            out.append(f"{item}: technique '{technique}' is not one of {', '.join(TECHNIQUES)}")
        if level not in LEVELS:
            out.append(f"{item}: level '{level}' is not one of {', '.join(LEVELS)}")
        if status not in STATUSES:
            out.append(f"{item}: status '{status}' is not one of {', '.join(STATUSES)}")
        elif level == "unit" and status == "added":
            out.append(f"{item}: a missing unit test is Dev's: report a test finding and a gap row")
        elif status != "gap":
            path = cell_path(test)
            if not path or path == "-":
                out.append(f"{item}: a {status} row names its test file")
            elif not Path(path).is_file():
                out.append(f"{item}: test file {path} not found")
        if (technique == "none applies" or status == "gap") and not note:
            out.append(f"{item}: a '{technique}' / {status} row needs a Note saying why")
    for item in sorted(known):
        item_rows = [r for r in rows if r[0] == item]
        if (item.startswith("AC-") or risks.get(item) == "high") and item_rows and not any(
                r[1] != "happy path" for r in item_rows):
            out.append(f"{item}: needs a row whose technique is not 'happy path'")
    if verdict:
        want, why = expected_verdict(rows, risks, findings)
        if verdict != want:
            out.append(f"Verdict: '{verdict}' should be '{want}' ({why})")
    return out


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
    args = sys.argv[1:] if argv is None else argv
    try:
        if len(args) != 1:
            raise UsageError("usage: qa_check.py <qa.md | ->")
        if args[0] == "-":
            report = sys.stdin.buffer.read().decode("utf-8", errors="replace")
        else:
            try:
                report = Path(args[0]).read_bytes().decode("utf-8")
            except (OSError, ValueError) as exc:  # ValueError covers a decode error
                raise UsageError(f"cannot read report {args[0]}: {exc}") from exc
        problems = check(report)
    except UsageError as exc:
        sys.stderr.write(f"{NAME}: {exc}\n")
        return 2
    for line in problems:
        print(line)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
