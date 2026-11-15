"""Group a test run's failures by root cause and write a short Markdown triage report."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# Run as `python -I` the script's folder is not on sys.path, so put it there for formats.py.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from formats import BROWSER, InputError, Run, Test, UnknownFormat, load

EXIT_OK, EXIT_BAD_INPUT, EXIT_UNKNOWN_FORMAT, EXIT_BAD_GUESSES = 0, 2, 3, 4
FAILED = ("failed", "error")
TALLY = ("failed", "error", "flaky", "skipped", "passed")
SEVERITIES = ("Critical", "Major", "Minor", "Trivial")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
LINE_MAX, TITLE_MAX, TRACE_LINES, SCOPE_SHOWN, EVIDENCE_SHOWN = 300, 80, 60, 3, 3

REASONS = {
    "timeout": ("Timeout", "What the check waited for never appeared within the timeout."),
    "not_shown": ("Page did not show", "The page did not show what the check looked for."),
    "mismatch": ("Value mismatch", "A value the system returned did not match the expected one."),
    "unreachable": ("System unreachable", "The system under test could not be reached."),
    "http_status": ("Bad HTTP status",
                    "The system answered with an HTTP status the check does not accept."),
    "unreadable": ("Unreadable data", "The system returned data the check could not read."),
    "contract": ("Contract mismatch", "The response did not match the documented contract."),
    "other": ("Other", "The check failed for a reason the triage script does not classify."),
}
UNREACHABLE_TYPES = {"ConnectError", "ConnectTimeout", "ConnectionError",
                     "ConnectionRefusedError", "NewConnectionError", "MaxRetryError", "URLError"}
UNREACHABLE_TEXT = re.compile(r"\b(?:ECONNREFUSED|ENOTFOUND)\b|ERR_CONNECTION_REFUSED|"
                              r"ERR_NAME_NOT_RESOLVED|[Cc]onnection refused|getaddrinfo failed|"
                              r"actively refused")
HTTP_TYPES = {"HTTPStatusError", "HTTPError"}
HTTP_TEXT = re.compile(r"\b(?:status code|status|HTTP)\s*:?\s*[45]\d\d\b", re.I)
CONTRACT_TYPES = {"ValidationError", "SchemaError"}
UNREADABLE_TYPES = {"JSONDecodeError", "ValueError", "KeyError", "TypeError", "AttributeError",
                    "IndexError", "UnicodeDecodeError"}
EXPECT_TEXT = re.compile(r"^(?:Locator|Page|APIResponse) expected|expect\((?:locator|page)\)")
TIMEOUT_TEXT = re.compile(r"^(?:Timeout|Timed out)\b|\bTimeout \d+ms exceeded|"
                          r"\btimeout of \d+ms exceeded", re.I)

TYPED_LINE = re.compile(r"^([A-Za-z_][\w.]*(?:Error|Exception|Timeout|Exit|Failure))"
                        r"(?::\s*(.*))?$")
LAST_LINE_TYPE = re.compile(r"^\S+:\d+: ([A-Za-z_][\w.]*)$")
PYTEST_E = re.compile(r"^\s*E\s+(\S.*?)\s*$", re.M)
PW_LOCATION = re.compile(r"^\S+:\d+:\d+ ")
PYTEST_ASSERT = re.compile(r"^(?:AssertionError: )?assert (.+?) == (.+)$")
EXPECTED_LINE = re.compile(r"^\s*Expected(?: [a-z]+)?: (.+)$", re.M)
RECEIVED_LINE = re.compile(r"^\s*(?:Received(?: [a-z]+)?|Actual value): (.+)$", re.M)
EXPECTED_TO = re.compile(r"expected to (?:have|be|contain) (.+)$")

MASKS = (
    (re.compile(r"(?:[A-Za-z]:)?[\\/][^\s'\"]*?(?:tmp|temp)[^\s'\"]*", re.I), "<tmp>"),
    (re.compile(r"(?<!\w)(?:'[^'\n]{1,60}'|\"[^\"\n]{1,60}\")(?!\w)"), "<s>"),
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I),
     "<id>"),
    (re.compile(r"\b0x[0-9a-f]+\b", re.I), "<id>"),
    (re.compile(r"(?<![0-9a-z])(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{8,}(?![0-9a-z])",
                re.I), "<id>"),
    (re.compile(r"\d+(?:\.\d+)?"), "<n>"),
)
ASCII_MAP = {0x2026: "...", 0x00D7: "x", 0x203A: ">", 0x2500: "-", 0x2014: "-", 0x2013: "-",
             0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0x2022: "*", 0x00A0: " ",
             0x25CF: "*"}


class GuessError(Exception):
    pass


@dataclass
class Group:
    reason: str
    first_line: str
    tests: list[Test] = field(default_factory=list)
    cause: str = ""
    severity: str = ""
    shot: Path | None = None  # the screenshot's copy next to the report, once made

    @property
    def key(self) -> str:
        return f"{self.reason}|{mask(self.first_line)}"

    @property
    def title(self) -> str:
        line = self.first_line
        if len(line) > TITLE_MAX:
            line = line[:TITLE_MAX - 3].rstrip() + "..."
        return f"{REASONS[self.reason][0]}: {line}"


def ascii_text(text: str) -> str:
    return (text or "").translate(ASCII_MAP).encode("ascii", "replace").decode("ascii")


def mask(line: str) -> str:
    for pattern, token in MASKS:
        line = pattern.sub(token, line)
    return line


def error_lines(test: Test) -> list[str]:
    """The lines that state the error, most telling first.

    pytest marks them with `E`. Playwright's JUnit message is only "file:line:col title",
    so its error comes from the body. A plain Python traceback states it on its last line.
    """
    marked = [m.group(1) for m in PYTEST_E.finditer(test.details)]
    if marked:
        return marked
    lines = []
    if test.message.strip() and not PW_LOCATION.match(test.message.strip()):
        lines += [ln.strip() for ln in test.message.splitlines() if ln.strip()]
    body = [ln.strip() for ln in test.details.splitlines() if ln.strip()]
    if body and body[0].startswith("Traceback"):
        body = body[-1:]
    return lines + [ln for ln in body if not BROWSER.match(ln) and not ln.startswith("at ")]


def first_error_line(test: Test) -> str:
    lines = error_lines(test)
    if not lines:
        return test.status
    line = lines[0].removeprefix("Error: ")
    typed = TYPED_LINE.match(line)
    if typed and typed.group(1).rsplit(".", 1)[-1] == "AssertionError" and typed.group(2):
        line = typed.group(2)
    return line[:LINE_MAX]


def error_type(test: Test) -> str:
    for line in error_lines(test):
        typed = TYPED_LINE.match(line)
        if typed:
            return typed.group(1).rsplit(".", 1)[-1]
        if line.startswith("assert "):
            return "AssertionError"
    tail = [ln.strip() for ln in test.details.splitlines() if ln.strip()]
    found = LAST_LINE_TYPE.match(tail[-1]) if tail else None
    return found.group(1).rsplit(".", 1)[-1] if found else ""


def classify(kind: str, line: str, text: str) -> str:
    if kind in UNREACHABLE_TYPES or UNREACHABLE_TEXT.search(text):
        return "unreachable"
    if kind in HTTP_TYPES or HTTP_TEXT.search(line):
        return "http_status"
    if kind in CONTRACT_TYPES or "validation error" in line.lower():
        return "contract"
    if EXPECT_TEXT.search(line):
        return "not_shown"
    if "Timeout" in kind or TIMEOUT_TEXT.search(line):
        return "timeout"
    if kind in UNREADABLE_TYPES or (kind == "SyntaxError" and "JSON" in line):
        return "unreadable"
    if kind == "AssertionError" or line.startswith("assert ") or "expect(received)" in line:
        return "mismatch"
    return "other"


def actual_expected(test: Test) -> tuple[str, str]:
    actual, expected = test.actual, test.expected
    text = "\n".join((test.message, test.details))
    if not (actual and expected):
        for line in error_lines(test):
            found = PYTEST_ASSERT.match(line)
            if found:
                actual = actual or found.group(1)
                expected = expected or found.group(2)
                break
    if not expected:
        found = EXPECTED_LINE.search(text)
        to = EXPECTED_TO.search(test.first_line)
        expected = found.group(1) if found else (to.group(1) if to else "")
    if not actual:
        found = RECEIVED_LINE.search(text)
        actual = found.group(1) if found else test.first_line
    return actual.strip()[:LINE_MAX], expected.strip()[:LINE_MAX]


def triage(run: Run) -> list[Group]:
    groups: dict[str, Group] = {}
    for test in run.tests:
        if test.status not in FAILED:
            continue
        test.first_line = first_error_line(test)
        test.error_type = error_type(test)
        test.reason = classify(test.error_type, test.first_line,
                               "\n".join((test.message, test.details)))
        group = Group(test.reason, test.first_line)
        groups.setdefault(group.key, group).tests.append(test)
    return sorted(groups.values(), key=lambda g: -len(g.tests))


def fingerprint(run: Run, groups: list[Group]) -> str:
    data = [[[t.id, t.status] for t in run.tests],
            [[g.key, [t.id for t in g.tests]] for g in groups]]
    return hashlib.sha256(json.dumps(data).encode("utf-8")).hexdigest()[:12]


def apply_guesses(path: Path, groups: list[Group], expected_fp: str) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise GuessError(f"{path}: not readable JSON ({exc})") from exc
    if not isinstance(data, dict) or not isinstance(data.get("causes"), dict):
        raise GuessError(f"{path}: needs an object with 'fingerprint' and 'causes'")
    if data.get("fingerprint") != expected_fp:
        raise GuessError(f"{path}: fingerprint {data.get('fingerprint')!r} does not match this "
                         f"input ({expected_fp}); re-run the stdout report and write the "
                         "guesses again")
    for key, entry in data["causes"].items():
        if not str(key).isdigit() or not 1 <= int(key) <= len(groups):
            raise GuessError(f"{path}: no root cause {key!r} (there are {len(groups)})")
        if not isinstance(entry, dict):
            raise GuessError(f"{path}: causes[{key}] must be an object")
        cause, severity = str(entry.get("cause", "")), str(entry.get("severity", ""))
        why = str(entry.get("why", ""))
        if severity not in SEVERITIES:
            raise GuessError(f"{path}: causes[{key}] severity {severity!r} is not one of "
                             + ", ".join(SEVERITIES))
        if not cause.strip() or any("\n" in v or "\r" in v for v in (cause, why)):
            raise GuessError(f"{path}: causes[{key}] needs a one-line 'cause' and 'why'")
        group = groups[int(key) - 1]
        group.cause = cause.strip()
        group.severity = severity + (f" - {why.strip()}" if why.strip() else "")
    for group in groups:
        group.cause = group.cause or "unknown"
        group.severity = group.severity or "unknown"


def _rel(path: Path, base: Path) -> str:
    try:
        return Path(os.path.relpath(path, base)).as_posix()
    except ValueError:
        return path.as_posix()


def when(text: str) -> str:
    """An ISO 8601 time as `2026-10-17 12:09:19 UTC`; anything else comes back as given."""
    try:
        moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        return text
    shown = moment.strftime("%Y-%m-%d %H:%M:%S")
    offset = moment.utcoffset()
    if offset is None:
        return shown
    if not offset:
        return shown + " UTC"
    sign, size = ("-", -offset) if offset.days < 0 else ("+", offset)
    hours, minutes = divmod(int(size.total_seconds()) // 60, 60)
    return f"{shown} {sign}{hours:02d}:{minutes:02d}"


def _link(path: str) -> str:
    return f"<{path}>" if re.search(r"[\s()]", path) else path


def _listed(items: list[str], shown: int) -> str:
    text = ", ".join(f"`{i}`" for i in items[:shown])
    return text + (f", +{len(items) - shown} more" if len(items) > shown else "")


def _unique(values) -> list[str]:
    return list(dict.fromkeys(v for v in values if v))


def _screenshot(group: Group) -> tuple[Test, Path] | None:
    for test in group.tests:
        for path in test.evidence:
            if path.suffix.lower() in IMAGE_SUFFIXES:
                return test, path
    return None


def copy_screenshots(groups: list[Group], folder: Path) -> None:
    """Copy each group's screenshot into `folder` under a name with no spaces; never overwrite.

    Previewers refuse images outside the report's folder or with spaces in the path, and the
    run's own folder may be cleaned up, so the report links the copy.
    """
    for number, group in enumerate(groups, 1):
        found = _screenshot(group)
        if not found:
            continue
        test, source = found
        stem, n = f"{number:02d}-{slug(test.title)}", 1
        while True:
            target = folder / f"{stem}{'' if n == 1 else f'-{n}'}{source.suffix.lower()}"
            try:
                data = source.read_bytes()
                folder.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as handle:
                    handle.write(data)
            except FileExistsError:
                n += 1
                continue
            except OSError:
                break  # source missing or unreadable: the report links it as recorded
            group.shot = target
            break


def _fields(group: Group, base: Path) -> list[tuple[str, str]]:
    first = group.tests[0]
    actual, expected = actual_expected(first)
    found = _screenshot(group)
    source = found[1] if found else None
    shot = group.shot or source
    other = [p for p in first.evidence if p != source]
    flows = _unique(t.flow for t in group.tests)
    return [(k, v) for k, v in (
        ("Flow", ", ".join(flows[:SCOPE_SHOWN])
         + (f", +{len(flows) - SCOPE_SHOWN} more" if len(flows) > SCOPE_SHOWN else "")),
        ("Actual", f"`{actual}`" if actual else ""),
        ("Expected", f"`{expected}`" if expected else ""),
        ("Screenshot", f"![{first.title}]({_link(_rel(shot, base))})" if shot else ""),
        ("Evidence", _listed([_rel(p, base) for p in other], EVIDENCE_SHOWN)),
        ("Scope", _listed([t.id for t in group.tests], SCOPE_SHOWN)),
    ) if v]


def _guesses(group: Group) -> list[tuple[str, str]]:
    if not group.cause:
        return []
    return [("Likely cause (guess)", group.cause), ("Severity (guess)", group.severity)]


def _trace(test: Test) -> list[str]:
    lines = (test.details or test.message).strip().splitlines()
    # The error sits at the end of a traceback; the start is often library frames.
    if len(lines) > TRACE_LINES:
        lines = [f"... {len(lines) - TRACE_LINES} earlier lines", *lines[-TRACE_LINES:]]
    body = "\n".join(lines)
    fence = "~~~~" if "```" in body else "```"
    return ["<details><summary>First traceback</summary>", "", fence, body, fence, "",
            "</details>"]


def _tally(tests: list[Test]) -> str:
    counts = {s: sum(t.status == s for t in tests) for s in TALLY}
    return ", ".join(f"{n} {s}" for s, n in counts.items() if n)


def report(run: Run, groups: list[Group], base: Path) -> str:
    failed = sum(len(g.tests) for g in groups)
    out = [f"Triage: {failed} failed of {len(run.tests)} - {len(groups)} root causes",
           f"Fingerprint: {fingerprint(run, groups)}", ""]
    meta = [f"source `{run.source}`"] + [f"{k} {v}" for k, v in (
        ("run", run.label), ("started", when(run.started)), ("env", run.env)) if v]
    out += ["Run: " + "; ".join(meta), ""]
    for number, group in enumerate(groups, 1):
        count = len(group.tests)
        out += [f"## {number}. {group.title} ({count} test{'s' if count > 1 else ''})", ""]
        out += [f"- **{k}:** {v}" for k, v in _fields(group, base) + _guesses(group)]
        out += ["", *_trace(group.tests[0]), ""]
    out += ["## What was tested", "", "| Flow | Tests | Result |", "|---|---|---|"]
    for flow in sorted(_unique(t.flow for t in run.tests)):
        tests = [t for t in run.tests if t.flow == flow]
        out.append(f"| {flow} | {len(tests)} | {_tally(tests)} |")
    return ascii_text("\n".join(out).rstrip() + "\n")


def slug(text: str) -> str:
    words = re.sub(r"[^a-z0-9]+", " ", text.lower()).split()
    return "-".join(words[:6])[:50].strip("-") or "failure"


def defect(group: Group, number: int, run: Run, base: Path) -> str:
    first = group.tests[0]
    source = f"triage of `{run.source}`" + (f", run {run.label}" if run.label else "") + (
        f", started {when(run.started)}" if run.started else "")
    rows = [("Title", group.title), ("Source", source),
            ("Browsers / Devices", ", ".join(_unique(t.browser for t in group.tests)))]
    out = [f"# DEF-{number:02d}: {group.title}", "", "| Field | Entry |", "|---|---|"]
    out += [f"| **{k}** | {v.replace('|', '/')} |" for k, v in rows if v]
    count = len(group.tests)
    same = f" {count} tests fail with the same first error line." if count > 1 else ""
    out += ["", "## Description", "", REASONS[group.reason][1] + same, ""]
    if first.steps:
        out += ["## Steps to reproduce", ""]
        out += [f"{n}. {s}" for n, s in enumerate(first.steps, 1)] + [""]
    fields = [(k, v) for k, v in _fields(group, base) if k != "Flow"]
    fields = fields[:-1] + _guesses(group) + fields[-1:]
    for key, value in fields:
        out += [f"## {key}", "", value, ""]
    return ascii_text("\n".join(out).rstrip() + "\n")


def write_defects(groups: list[Group], run: Run, folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    taken = [int(m.group(1)) for p in folder.glob("DEF-*.md")
             if (m := re.match(r"DEF-(\d+)-", p.name))]
    number = max(taken, default=0)
    written = []
    for group in groups:
        while True:
            number += 1
            path = folder / f"DEF-{number:02d}-{slug(group.title)}.md"
            try:
                with path.open("x", encoding="utf-8", newline="\n") as handle:
                    handle.write(defect(group, number, run, folder.resolve()))
                break
            except FileExistsError:
                continue
        written.append(path)
    return written


def new_workdir() -> Path:
    stem = Path(tempfile.gettempdir()) / f"triage-{datetime.now():%Y%m%d-%H%M%S}"
    path, n = stem, 1
    while True:
        try:
            path.mkdir(parents=True)
            return path
        except FileExistsError:
            n += 1
            path = stem.with_name(f"{stem.name}-{n}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="?",
                        help="JUnit XML, Playwright/Jest/pytest-json-report JSON, an Allure "
                             "results folder, or a failures JSON")
    parser.add_argument("--new-workdir", action="store_true",
                        help="create a fresh folder in the system temp directory, print it")
    parser.add_argument("--out", type=Path, help="write the report here (never overwrites)")
    parser.add_argument("--guesses", type=Path, help="guesses JSON to include (reference.md)")
    parser.add_argument("--defects-dir", type=Path,
                        help="also write one DEF-NN-<slug>.md draft per root cause here")
    args = parser.parse_args(argv)
    if args.new_workdir:
        if args.input or args.out or args.guesses or args.defects_dir:
            parser.error("--new-workdir takes no other arguments")
        print(new_workdir())
        return EXIT_OK
    if args.input is None:
        parser.error("input is required unless --new-workdir is given")
    try:
        if args.out and args.out.exists():
            raise InputError(f"{args.out}: already exists; pick another path")
        run = load(args.input)
        groups = triage(run)
        if args.guesses:
            apply_guesses(args.guesses, groups, fingerprint(run, groups))
        base = args.out.resolve().parent if args.out else Path.cwd()
        if args.out or args.defects_dir:
            copy_screenshots(groups, (base if args.out else args.defects_dir.resolve()) / "screens")
        text = report(run, groups, base)
    except UnknownFormat as exc:
        print(f"triage: {exc}", file=sys.stderr)
        return EXIT_UNKNOWN_FORMAT
    except InputError as exc:
        print(f"triage: {exc}", file=sys.stderr)
        return EXIT_BAD_INPUT
    except GuessError as exc:
        print(f"triage: {exc}", file=sys.stderr)
        return EXIT_BAD_GUESSES
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        print(f"Wrote {args.out}")
    else:
        sys.stdout.write(text)
    if args.defects_dir:
        for path in write_defects(groups, run, args.defects_dir):
            print(f"Wrote {path}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
