"""Lints Playwright test files for the e2e-suite checklist items a pattern can catch."""

import argparse
import re
import sys
from pathlib import Path

SKIP_DIRS = {"node_modules", ".venv", "venv", ".git", "__pycache__", "playwright-report",
             "test-results"}
TS_FILE = re.compile(r"\.(spec|test)\.(ts|tsx|js|jsx|mjs|cjs)$")
PY_FILE = re.compile(r"^(test_.+|.+_test)\.py$")

BOTH = [
    ("E2E-1", re.compile(r"""locator\(\s*r?["'](xpath=|\.{0,2}/{1,2}[\w*(@])"""),
     "XPath selector; use get_by_role, get_by_label, get_by_text or a test id"),
    ("E2E-1", re.compile(r":nth-(child|of-type)\("),
     "selector tied to DOM position; use a user-facing locator, or filter a list"),
    ("E2E-3", re.compile(r"networkidle"),
     "networkidle wait; assert on the element or state the user waits for"),
    ("E2E-9", re.compile(r"""(?i)pass(word|wd)?\w*["']?\)?\s*(=|:|\.fill\(|\.type\()\s*["']"""
                         r"""[^"'\s]{4,}["']"""),
     "literal password; read it from an environment variable"),
]
TS = [
    ("E2E-3", re.compile(r"waitForTimeout\(|setTimeout\("),
     "fixed wait; use a web-first assertion that retries"),
    ("E2E-8", re.compile(r"force\s*:\s*true"),
     "force: true skips the actionability checks a user would hit"),
    ("E2E-2", re.compile(r"expect\(\s*await\s+[^;]*\.(isVisible|isHidden|isEnabled|isDisabled|"
                         r"isChecked|isEditable|textContent|innerText|inputValue|getAttribute|"
                         r"count)\("),
     "manual assertion does not retry; use expect(locator).toBeVisible() and the like"),
    ("E2E-10", re.compile(r"^\s*(expect\(.*\)\.(not\.)?(toBe(Visible|Hidden|Enabled|Disabled|"
                          r"Checked|Editable|Focused|Attached|Empty|InViewport)|toHave\w*|"
                          r"toContainText)\(|page\.(goto|click|fill|press|reload|goBack)\()"),
     "missing await; the step runs after the test has moved on"),
]
PY = [
    ("E2E-3", re.compile(r"wait_for_timeout\(|\btime\.sleep\(|\basyncio\.sleep\("),
     "fixed wait; use a web-first assertion that retries"),
    ("E2E-8", re.compile(r"force\s*=\s*True"),
     "force=True skips the actionability checks a user would hit"),
    ("E2E-2", re.compile(r"\bassert\b.*\.(is_visible|is_hidden|is_enabled|is_disabled|"
                         r"is_checked|is_editable|text_content|inner_text|input_value|"
                         r"get_attribute|count)\("),
     "manual assertion does not retry; use expect(locator).to_be_visible() and the like"),
]
CSS_HINT = re.compile(r"""locator\(\s*r?["'][^"']""")
ENV_READ = re.compile(r"environ|getenv|process\.env")


def find_test_files(paths: list[Path]) -> list[Path]:
    found = []
    for path in paths:
        if path.is_file():
            found.append(path)
            continue
        for sub in sorted(path.rglob("*")):
            if (sub.is_file() and not SKIP_DIRS & set(sub.relative_to(path).parts)
                    and (TS_FILE.search(sub.name) or PY_FILE.match(sub.name))):
                found.append(sub)
    return found


def lint(path: Path) -> tuple[list[str], list[str]]:
    rules = BOTH + (PY if path.suffix == ".py" else TS)
    comment = "#" if path.suffix == ".py" else "//"
    findings, hints = [], []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith((comment, "*", "/*")):
            continue
        flagged = False
        for rule_id, pattern, message in rules:
            if pattern.search(line) and not (rule_id == "E2E-9" and ENV_READ.search(line)):
                findings.append(f"{path}:{number}: {rule_id} {message}")
                flagged = flagged or rule_id == "E2E-1"
        if not flagged and CSS_HINT.search(line):
            hints.append(f"{path}:{number}: hint E2E-1 CSS locator; check whether a "
                         "role, label, text or test id locator finds the same element")
    return findings, hints


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path,
                        help="test files or folders (Playwright Test or pytest-playwright)")
    args = parser.parse_args(argv)
    missing = [str(p) for p in args.paths if not p.exists()]
    if missing:
        print("not found: " + ", ".join(missing), file=sys.stderr)
        return 2
    files = find_test_files(args.paths)
    if not files:
        print("no test files found (*.spec.ts, *.test.ts, test_*.py, ...)", file=sys.stderr)
        return 2
    findings, hints = [], []
    for path in files:
        f, h = lint(path)
        findings += f
        hints += h
    for line in findings + hints:
        print(line)
    print(f"{len(findings)} finding(s), {len(hints)} hint(s) in {len(files)} file(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
