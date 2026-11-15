"""Readers that turn a test run's output into Test records. Imported by triage.py, never run."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
# Playwright prefixes a failure with "[project] <U+203A> file:line".
BROWSER = re.compile(r"^\s*\[([\w .-]+)\] " + chr(0x203A), re.M)
ATTACHMENT = re.compile(r"\[\[ATTACHMENT\|(.+?)\]\]")
STATUSES = ("passed", "failed", "error", "skipped", "flaky")
JUNIT_HINT = ("To skip this step next time, make the runner write JUnit XML: pytest "
              "--junitxml=report.xml, Playwright --reporter=junit, Jest with jest-junit "
              "(reference.md lists more).")


class InputError(Exception):
    pass


class UnknownFormat(InputError):
    pass


@dataclass
class Test:
    id: str
    flow: str
    title: str
    status: str
    message: str = ""
    details: str = ""
    expected: str = ""
    actual: str = ""
    evidence: list[Path] = field(default_factory=list)
    browser: str = ""
    steps: list[str] = field(default_factory=list)
    error_type: str = ""
    first_line: str = ""
    reason: str = "other"


@dataclass
class Run:
    source: str
    label: str = ""
    started: str = ""
    env: str = ""
    tests: list[Test] = field(default_factory=list)


def clean(text) -> str:
    return ANSI.sub("", str(text or ""))


def resolve(path: str, base: Path) -> Path:
    raw = Path(path)
    if raw.is_absolute():
        return raw
    beside = base / raw
    if beside.exists() or not (Path.cwd() / raw).exists():
        return beside.resolve()
    return (Path.cwd() / raw).resolve()


def _epoch(value, scale: float = 1.0) -> str:
    try:
        moment = datetime.fromtimestamp(float(value) / scale, UTC)
    except (TypeError, ValueError, OverflowError, OSError):
        return ""
    return moment.isoformat(timespec="seconds")


def _junit_case(case: ET.Element, suite: ET.Element, base: Path) -> Test:
    name = case.get("name", "")
    suite_name = suite.get("name", "")
    flow = case.get("classname", "") or (suite_name if suite_name not in ("", "pytest")
                                          else "tests")
    test = Test(id=f"{flow}::{name}", flow=flow, title=name, status="passed")
    for tag in ("failure", "error"):
        node = case.find(tag)
        if node is not None:
            test.status = "failed" if tag == "failure" else "error"
            test.message = clean(node.get("message", ""))
            test.details = clean(node.text)
            break
    else:
        if case.find("skipped") is not None:
            test.status = "skipped"
    out = " ".join(n.text or "" for n in case.iter() if n.tag in ("system-out", "system-err"))
    test.evidence = [resolve(p.strip(), base) for p in ATTACHMENT.findall(out)]
    browser = BROWSER.search(test.details)
    test.browser = browser.group(1) if browser else ""
    return test


def read_junit(paths: list[Path], source: str) -> Run:
    run = Run(source=source)
    for path in paths:
        try:
            root = ET.parse(path).getroot()
        except (ET.ParseError, OSError) as exc:
            raise InputError(f"{path}: not readable XML ({exc})") from exc
        if root.tag not in ("testsuites", "testsuite"):
            raise _unknown(path, f"XML root is <{root.tag}>, not JUnit <testsuites>")
        suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
        for suite in suites:
            run.started = run.started or suite.get("timestamp", "")
            for case in suite.findall("testcase"):
                run.tests.append(_junit_case(case, suite, path.parent))
    return run


def read_failures_json(data: dict, path: Path) -> Run:
    meta = data.get("run") or {}
    run = Run(source=path.name, label=str(meta.get("label", "")),
              started=str(meta.get("started", "")), env=str(meta.get("env", "")))
    for index, item in enumerate(data["tests"]):
        if not isinstance(item, dict) or "id" not in item or "status" not in item:
            raise InputError(f"{path}: tests[{index}] needs 'id' and 'status'")
        status = str(item["status"]).lower()
        if status not in STATUSES:
            raise InputError(f"{path}: tests[{index}] has unknown status {status!r}")
        run.tests.append(Test(
            id=str(item["id"]), flow=str(item.get("flow") or "tests"),
            title=str(item.get("title") or item["id"]), status=status,
            message=clean(item.get("message")), details=clean(item.get("details")),
            expected=clean(item.get("expected")), actual=clean(item.get("actual")),
            evidence=[resolve(str(p), path.parent) for p in item.get("evidence", [])],
            browser=str(item.get("browser", "")), steps=[str(s) for s in item.get("steps", [])]))
    return run


PLAYWRIGHT_STATUS = {"expected": "passed", "unexpected": "failed", "flaky": "flaky",
                     "skipped": "skipped"}


def read_playwright(data: dict, path: Path) -> Run:
    run = Run(source=path.name, started=str((data.get("stats") or {}).get("startTime", "")))
    projects = (data.get("config") or {}).get("projects") or []

    def walk(suite: dict, titles: list[str], file: str) -> None:
        file = suite.get("file") or file
        title = suite.get("title", "")
        if title and title not in (file, PurePosixPath(file.replace("\\", "/")).name):
            titles = [*titles, title]
        for spec in suite.get("specs", []):
            chain = " > ".join([*titles, spec.get("title", "")])
            for test in spec.get("tests", []):
                project = test.get("projectName", "")
                last = (test.get("results") or [{}])[-1]
                error = last.get("error") or next(iter(last.get("errors") or []), None) or {}
                run.tests.append(Test(
                    id=f"{file}::{chain}" + (f" [{project}]" if len(projects) > 1 else ""),
                    flow=file, title=chain,
                    status=PLAYWRIGHT_STATUS.get(test.get("status", ""), "failed"),
                    message=clean(error.get("message")),
                    details=clean(error.get("stack") or error.get("message")),
                    evidence=[resolve(a["path"], path.parent)
                              for a in last.get("attachments", []) if a.get("path")],
                    browser=project))
        for child in suite.get("suites", []):
            walk(child, titles, file)

    for suite in data.get("suites", []):
        walk(suite, [], "")
    return run


JEST_STATUS = {"passed": "passed", "failed": "failed", "pending": "skipped", "todo": "skipped",
               "skipped": "skipped", "disabled": "skipped"}


def _common_dir(names: list[str]) -> str:
    parts = [n.replace("\\", "/").split("/")[:-1] for n in names]
    common = []
    for level in zip(*parts, strict=False):
        if len(set(level)) != 1:
            break
        common.append(level[0])
    return "/".join(common)


def read_jest(data: dict, path: Path) -> Run:
    run = Run(source=path.name, started=_epoch(data.get("startTime"), 1000))
    files = data.get("testResults") or []
    base = _common_dir([str(f.get("name", "")) for f in files])
    for result in files:
        name = str(result.get("name", "")).replace("\\", "/")
        flow = name[len(base):].lstrip("/") if base else name
        cases = result.get("assertionResults") or []
        if not cases and result.get("status") == "failed":
            run.tests.append(Test(id=f"{flow}::(file)", flow=flow, title="(file)",
                                  status="error", details=clean(result.get("message"))))
        for case in cases:
            title = case.get("fullName") or " > ".join(
                [*case.get("ancestorTitles", []), case.get("title", "")])
            run.tests.append(Test(
                id=f"{flow}::{title}", flow=flow, title=title,
                status=JEST_STATUS.get(case.get("status", ""), "failed"),
                details=clean("\n".join(case.get("failureMessages") or []))))
    return run


PYTEST_STATUS = {"passed": "passed", "failed": "failed", "error": "error", "skipped": "skipped",
                 "xfailed": "skipped", "xpassed": "passed"}


def read_pytest_json(data: dict, path: Path) -> Run:
    run = Run(source=path.name, started=_epoch(data.get("created")))
    for item in data["tests"]:
        nodeid = str(item.get("nodeid", ""))
        outcome = item.get("outcome", "")
        if outcome == "rerun":
            status = "flaky" if (item.get("call") or {}).get("outcome") == "passed" else "failed"
        else:
            status = PYTEST_STATUS.get(outcome, "failed")
        phases = [item.get(p) or {} for p in ("setup", "call", "teardown")]
        broken = next((p for p in phases if p.get("outcome") == "failed"), {})
        flow, _, title = nodeid.partition("::")
        run.tests.append(Test(
            id=nodeid, flow=flow or "tests", title=title or nodeid, status=status,
            message=clean((broken.get("crash") or {}).get("message")),
            details=clean(broken.get("longrepr"))))
    return run


ALLURE_STATUS = {"passed": "passed", "failed": "failed", "broken": "error", "unknown": "error",
                 "skipped": "skipped"}


def read_allure(files: list[Path], folder: Path) -> Run:
    attempts: dict[str, list[dict]] = {}
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise InputError(f"{path}: not readable JSON ({exc})") from exc
        key = str(data.get("historyId") or data.get("fullName") or data.get("uuid") or path.name)
        attempts.setdefault(key, []).append(data)
    run = Run(source=folder.name)
    starts = []
    for key in sorted(attempts):
        tries = sorted(attempts[key], key=lambda d: d.get("stop") or 0)
        last = tries[-1]
        status = ALLURE_STATUS.get(last.get("status", ""), "error")
        if status == "passed" and any(t.get("status") in ("failed", "broken") for t in tries):
            status = "flaky"
        full = str(last.get("fullName") or last.get("name") or key)
        labels = {lab.get("name"): lab.get("value") for lab in last.get("labels", [])}
        details = last.get("statusDetails") or {}
        starts += [t["start"] for t in tries if t.get("start")]
        run.tests.append(Test(
            id=full, flow=full.split("#")[0] if "#" in full else labels.get("suite") or "tests",
            title=str(last.get("name") or full), status=status,
            message=clean(details.get("message")),
            details=clean(details.get("trace") or details.get("message")),
            evidence=[resolve(a["source"], folder) for a in last.get("attachments", [])
                      if a.get("source")]))
    run.started = _epoch(min(starts), 1000) if starts else ""
    return run


def _unknown(target: Path, what: str) -> UnknownFormat:
    return UnknownFormat(f"{target}: {what}. Write the failures JSON (reference.md). "
                         + JUNIT_HINT)


def read_json(path: Path) -> Run:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InputError(f"{path}: not readable JSON ({exc})") from exc
    if isinstance(data, dict):
        if "config" in data and "suites" in data:
            return read_playwright(data, path)
        if "testResults" in data and "numTotalTests" in data:
            return read_jest(data, path)
        tests = data.get("tests")
        if isinstance(tests, list):
            first = tests[0] if tests else {}
            if isinstance(first, dict) and "nodeid" in first and "outcome" in first:
                return read_pytest_json(data, path)
            return read_failures_json(data, path)
        if "created" in data and "summary" in data and "exitcode" in data:
            raise InputError(f"{path}: pytest-json-report has no 'tests' (summary only); "
                             "re-run without --json-report-summary")
    raise _unknown(path, "unknown format")


def load(target: Path) -> Run:
    if target.is_dir():
        xmls = sorted(target.rglob("*.xml"))
        if xmls:
            return read_junit(xmls, target.name)
        allure = sorted(target.glob("*-result.json"))
        if allure:
            return read_allure(allure, target)
        raise _unknown(target, "no JUnit XML or Allure results in this folder")
    if not target.is_file():
        raise InputError(f"{target}: no such file or folder")
    if target.suffix.lower() == ".json":
        return read_json(target)
    if target.suffix.lower() == ".xml":
        return read_junit([target], target.name)
    raise _unknown(target, "unknown format")
