"""triage.py: grouping, masking, classification, actual/expected, report paths and DEF drafts."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import PLUGIN_ROOT, ROOT, _load

SCRIPT = PLUGIN_ROOT / "skills" / "triage-failures" / "scripts" / "triage.py"
FIXTURES = ROOT / "tests" / "fixtures" / "triage"
triage = _load("triage", SCRIPT)


def run(*args, cwd=None, env=None):
    proc = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True,
                          text=True, encoding="utf-8", cwd=cwd, env=env, timeout=60)
    return proc.returncode, proc.stdout, proc.stderr


def groups_of(name):
    loaded = triage.load(FIXTURES / name)
    return loaded, triage.triage(loaded)


def by_reason(groups):
    return {g.reason: g for g in groups}


def test_pytest_junit_groups_and_classifies():
    loaded, groups = groups_of("pytest.xml")
    assert len(loaded.tests) == 7
    assert [len(g.tests) for g in groups] == [2, 1, 1, 1]
    found = by_reason(groups)
    assert set(found) == {"mismatch", "timeout", "unreachable", "other"}
    assert [t.title for t in found["mismatch"].tests] == ["test_total_for_three_items",
                                                          "test_total_for_four_items"]
    assert found["unreachable"].tests[0].status == "error"
    assert triage.actual_expected(found["mismatch"].tests[0]) == ("3", "5")


def test_playwright_junit():
    _, groups = groups_of("playwright.xml")
    found = by_reason(groups)
    assert set(found) == {"timeout", "not_shown"}
    assert len(found["timeout"].tests) == 2
    shown = found["not_shown"].tests[0]
    assert shown.first_line.startswith("Timed out 5000ms waiting for expect(locator)")
    assert triage.actual_expected(shown) == ('"$40.00"', '"$42.00"')
    assert shown.browser == "chromium"
    assert [p.name for p in shown.evidence] == ["test-failed-1.png", "trace.zip"]


def test_failures_json_fields_win():
    loaded, groups = groups_of("failures.json")
    assert (loaded.label, loaded.env) == ("nightly", "staging, firefox")
    found = by_reason(groups)
    assert set(found) == {"not_shown", "http_status"}
    sort = found["not_shown"].tests[0]
    assert triage.actual_expected(sort) == ("the grid kept name order",
                                            "prices in ascending order")
    assert sort.steps == ["Sign in", "Open the catalogue", "Pick 'Price (low to high)'"]


@pytest.mark.parametrize("line, masked", [
    ("assert 3 == 5", "assert <n> == <n>"),
    ("No such file: '/tmp/pytest-of-ci/pytest-7/out.csv'", "No such file: <s>"),
    ("No such file: /tmp/pytest-of-ci/pytest-7/out.csv", "No such file: <tmp>"),
    ("the First Name field holds 'Doe', not 'John'", "the First Name field holds <s>, not <s>"),
    ("it doesn't match", "it doesn't match"),
    (r"missing C:\Users\me\AppData\Local\Temp\run1\a.txt", "missing <tmp>"),
    ("order 3f2a9c1e-7b4d-4e2a-9c1f-0a1b2c3d4e5f gone", "order <id> gone"),
    ("object at 0x7f3a2b1c9d50", "object at <id>"),
    ("run 1017_1509730b failed", "run <n>_<id> failed"),
    ("plain words stay", "plain words stay"),
])
def test_mask(line, masked):
    assert triage.mask(line) == masked


@pytest.mark.parametrize("kind, line, reason", [
    ("ConnectError", "All connection attempts failed", "unreachable"),
    ("", "page.goto: net::ERR_CONNECTION_REFUSED at http://localhost:3000/", "unreachable"),
    ("URLError", "<urlopen error [WinError 10061] No connection could be made because the "
                 "target machine actively refused it>", "unreachable"),
    ("HTTPStatusError", "Client error '404 Not Found'", "http_status"),
    ("AssertionError", "expected status 200, got status 503", "http_status"),
    ("ValidationError", "1 validation error for Booking", "contract"),
    ("AssertionError", "Locator expected to be visible", "not_shown"),
    ("TimeoutError", "Timeout 30000ms exceeded.", "timeout"),
    ("ReadTimeout", "The read operation timed out", "timeout"),
    ("JSONDecodeError", "Expecting value: line 1 column 1 (char 0)", "unreadable"),
    ("KeyError", "'total'", "unreadable"),
    ("AssertionError", "assert 'a' == 'b'", "mismatch"),
    ("", "expect(received).toBe(expected)", "mismatch"),
    ("FileNotFoundError", "No such file or directory", "other"),
])
def test_classify(kind, line, reason):
    assert triage.classify(kind, line, line) == reason


def test_report_header_and_tested_table():
    code, out, _ = run(FIXTURES / "pytest.xml")
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == "Triage: 5 failed of 7 - 4 root causes"
    assert "## 1. Value mismatch: assert 3 == 5 (2 tests)" in lines
    assert "| tests.test_checkout | 2 | 1 failed, 1 error |" in lines
    assert "| tests.test_export | 2 | 1 failed, 1 skipped |" in lines
    assert out.count("<details>") == 4


def test_report_is_ascii_and_deterministic():
    first = run(FIXTURES / "playwright.xml", cwd=FIXTURES)[1]
    assert first == run(FIXTURES / "playwright.xml", cwd=FIXTURES)[1]
    assert first.isascii()
    assert "[chromium] > cart.spec.ts:12:7" in first


def test_long_traceback_keeps_its_end(tmp_path):
    details = "\n".join(f"frame {n}" for n in range(100)) + "\nE   KeyError: 'total'"
    data = {"tests": [{"id": "t::a", "status": "failed", "details": details}]}
    (tmp_path / "long.json").write_text(json.dumps(data), encoding="utf-8")
    out = run(tmp_path / "long.json")[1]
    assert "... 41 earlier lines\nframe 41\n" in out
    assert "E   KeyError: 'total'\n```" in out and "frame 40\n" not in out


def test_screenshot_path_is_relative_to_the_report(tmp_path):
    (tmp_path / "run").mkdir()
    shutil.copy(FIXTURES / "playwright.xml", tmp_path / "run" / "report.xml")
    out_file = tmp_path / "reports" / "triage.md"
    code, out, _ = run(tmp_path / "run" / "report.xml", "--out", out_file)
    assert code == 0 and "Wrote" in out
    text = out_file.read_text(encoding="utf-8")
    assert ("![cart > shows the total](../run/test-results/cart-shows-the-total-chromium/"
            "test-failed-1.png)") in text
    assert str(tmp_path) not in text


def test_screenshot_is_copied_next_to_the_report(tmp_path):
    shot = tmp_path / "run" / "evidence" / "sort" / "01 screen.png"
    shot.parent.mkdir(parents=True)
    shot.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    data = json.loads((FIXTURES / "failures.json").read_text(encoding="utf-8"))
    data["tests"][0]["evidence"] = ["evidence/sort/01 screen.png", "evidence/sort/trace.zip"]
    (tmp_path / "run" / "failures.json").write_text(json.dumps(data), encoding="utf-8")
    reports = tmp_path / "reports"
    code, _, _ = run(tmp_path / "run" / "failures.json", "--out", reports / "triage.md",
                     "--defects-dir", reports / "defects")
    assert code == 0
    copy = reports / "screens" / "01-sort-by-price-low-to-high.png"
    assert copy.read_bytes() == shot.read_bytes()
    text = (reports / "triage.md").read_text(encoding="utf-8")
    assert "![Sort by price, low to high](screens/01-sort-by-price-low-to-high.png)" in text
    assert "`../run/evidence/sort/trace.zip`" in text
    draft = (reports / "defects" / "DEF-01-page-did-not-show-locator-expected.md").read_text(
        encoding="utf-8")
    assert "![Sort by price, low to high](../screens/01-sort-by-price-low-to-high.png)" in draft
    copy.write_bytes(b"keep me")
    code, _, _ = run(tmp_path / "run" / "failures.json", "--out", reports / "second.md")
    assert code == 0 and copy.read_bytes() == b"keep me"
    assert "(screens/01-sort-by-price-low-to-high-2.png)" in (
        reports / "second.md").read_text(encoding="utf-8")


def test_unreadable_screenshot_is_linked_where_recorded(tmp_path):
    code, _, _ = run(FIXTURES / "failures.json", "--out", tmp_path / "triage.md")
    assert code == 0 and not (tmp_path / "screens").exists()
    assert "/evidence/sort/screen.png)" in (tmp_path / "triage.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(("raw", "shown"), [
    ("2026-10-17T12:09:19+00:00", "2026-10-17 12:09:19 UTC"),
    ("2026-10-17T12:09:19.123Z", "2026-10-17 12:09:19 UTC"),
    ("2026-10-17T14:09:19+02:00", "2026-10-17 14:09:19 +02:00"),
    ("2026-10-17T07:39:19-04:30", "2026-10-17 07:39:19 -04:30"),
    ("2026-10-17T12:09:19", "2026-10-17 12:09:19"),
    ("last night", "last night"),
])
def test_times_are_shown_plainly(raw, shown):
    assert triage.when(raw) == shown


def test_report_and_draft_show_a_plain_start_time(tmp_path):
    run(FIXTURES / "failures.json", "--out", tmp_path / "triage.md", "--defects-dir",
        tmp_path / "defects")
    report_text = (tmp_path / "triage.md").read_text(encoding="utf-8")
    assert "started 2026-11-14 02:00:00 UTC;" in report_text
    draft = next((tmp_path / "defects").glob("DEF-01-*.md")).read_text(encoding="utf-8")
    assert "started 2026-11-14 02:00:00 UTC |" in draft and "T02:00" not in draft


def test_out_never_overwrites(tmp_path):
    out_file = tmp_path / "triage.md"
    out_file.write_text("keep me", encoding="utf-8")
    code, _, err = run(FIXTURES / "pytest.xml", "--out", out_file)
    assert code == 2 and "already exists" in err
    assert out_file.read_text(encoding="utf-8") == "keep me"


def test_defect_drafts_number_on_and_never_overwrite(tmp_path):
    defects = tmp_path / "defects"
    defects.mkdir()
    (defects / "DEF-07-old.md").write_text("old", encoding="utf-8")
    code, _, _ = run(FIXTURES / "failures.json", "--defects-dir", defects)
    assert code == 0
    names = sorted(p.name for p in defects.iterdir())
    assert names == ["DEF-07-old.md",
                     "DEF-08-page-did-not-show-locator-expected.md",
                     "DEF-09-bad-http-status-httpx-httpstatuserror-server.md"]
    assert (defects / "DEF-07-old.md").read_text(encoding="utf-8") == "old"
    run(FIXTURES / "failures.json", "--defects-dir", defects)
    assert len(list(defects.iterdir())) == 5
    assert (defects / "DEF-10-page-did-not-show-locator-expected.md").is_file()


def test_defect_draft_fields(tmp_path):
    shutil.copy(FIXTURES / "failures.json", tmp_path / "failures.json")
    run(tmp_path / "failures.json", "--defects-dir", tmp_path / "defects")
    text = (tmp_path / "defects" / "DEF-01-page-did-not-show-locator-expected.md").read_text(
        encoding="utf-8")
    assert text.startswith("# DEF-01: Page did not show: Locator expected to have Value 'lohi'")
    assert "| **Browsers / Devices** | Firefox 144 |" in text
    assert "## Steps to reproduce\n\n1. Sign in\n2. Open the catalogue" in text
    assert "![Sort by price, low to high](../evidence/sort/screen.png)" in text
    assert "## Expected\n\nprices" not in text
    assert "## Expected\n\n`prices in ascending order`" in text
    api = (tmp_path / "defects" / "DEF-02-bad-http-status-httpx-httpstatuserror-server.md")
    api_text = api.read_text(encoding="utf-8")
    assert "Browsers" not in api_text and "Steps" not in api_text and "Screenshot" not in api_text


def test_folder_input_reads_every_xml(tmp_path):
    shutil.copy(FIXTURES / "pytest.xml", tmp_path / "a.xml")
    shutil.copy(FIXTURES / "playwright.xml", tmp_path / "b.xml")
    code, out, _ = run(tmp_path)
    assert code == 0
    assert out.splitlines()[0] == "Triage: 8 failed of 11 - 6 root causes"


def test_no_failures(tmp_path):
    data = {"tests": [{"id": "t::a", "status": "passed"}]}
    (tmp_path / "ok.json").write_text(json.dumps(data), encoding="utf-8")
    code, out, _ = run(tmp_path / "ok.json")
    assert code == 0 and out.startswith("Triage: 0 failed of 1 - 0 root causes")


@pytest.mark.parametrize("name, content, message", [
    ("broken.xml", "<testsuites><testsuite>", "not readable XML"),
    ("broken.json", "{not json", "not readable JSON"),
    ("noid.json", '{"tests": [{"status": "failed"}]}', "needs 'id' and 'status'"),
    ("status.json", '{"tests": [{"id": "a", "status": "bogus"}]}', "unknown status"),
])
def test_bad_input_exits_2(tmp_path, name, content, message):
    (tmp_path / name).write_text(content, encoding="utf-8")
    code, out, err = run(tmp_path / name)
    assert code == 2 and message in err and out == ""


def test_missing_input_exits_2(tmp_path):
    assert run(tmp_path / "nope.xml")[0] == 2
    assert run()[0] == 2


@pytest.mark.parametrize("name, content", [
    ("other.xml", "<html></html>"),
    ("other.json", '{"foo": 1}'),
    ("list.json", "[]"),
    ("report.html", "<html></html>"),
])
def test_unknown_format_exits_3_with_junit_hint(tmp_path, name, content):
    (tmp_path / name).write_text(content, encoding="utf-8")
    code, out, err = run(tmp_path / name)
    assert code == 3 and out == ""
    assert "failures JSON" in err and "--junitxml" in err


def test_empty_folder_is_unknown_format(tmp_path):
    assert run(tmp_path)[0] == 3


def test_pytest_summary_only_exits_2(tmp_path):
    data = {"created": 1, "duration": 1, "exitcode": 1, "root": "r", "summary": {}}
    (tmp_path / "s.json").write_text(json.dumps(data), encoding="utf-8")
    code, _, err = run(tmp_path / "s.json")
    assert code == 2 and "summary only" in err


def statuses(loaded):
    return {t.title: t.status for t in loaded.tests}


def test_playwright_json_reporter():
    loaded, groups = groups_of("playwright-report.json")
    assert statuses(loaded) == {
        "cart > adds an item": "passed", "cart > shows the total": "failed",
        "cart > recovers on retry": "flaky", "cart > waits for confirmation": "failed",
        "cart > prints a receipt": "skipped"}
    found = by_reason(groups)
    assert set(found) == {"mismatch", "timeout"}
    total = found["mismatch"].tests[0]
    assert total.id == "cart.spec.js::cart > shows the total"
    assert "\x1b" not in total.details and "\x1b" not in total.message
    assert total.first_line == "expect(received).toBe(expected) // Object.is equality"
    assert triage.actual_expected(total) == ('"$40.00"', '"$42.00"')
    assert total.browser == "chromium"
    assert "retry1" in total.evidence[0].as_posix() and total.evidence[0].suffix == ".png"
    assert found["timeout"].first_line == "Test timeout of 500ms exceeded."


def test_jest_json():
    loaded, groups = groups_of("jest.json")
    assert statuses(loaded) == {
        "cart adds an item": "passed", "cart shows the total": "failed",
        "cart reads the order": "failed", "cart applies a coupon": "skipped",
        "cart prints a receipt": "skipped"}
    assert {t.flow for t in loaded.tests} == {"cart.test.js"}
    found = by_reason(groups)
    assert set(found) == {"mismatch", "unreadable"}
    assert found["unreadable"].first_line.startswith("SyntaxError: Expected property name")


def test_pytest_json_report():
    loaded, groups = groups_of("pytest-report.json")
    assert statuses(loaded) == {
        "test_adds_an_item": "passed", "test_shows_the_total": "failed",
        "test_reads_the_order": "failed", "test_pays_by_card": "error",
        "test_rounds_tax": "skipped", "test_rounds_shipping": "passed",
        "test_prints_a_receipt": "skipped", "test_recovers_on_retry": "flaky"}
    found = by_reason(groups)
    assert set(found) == {"mismatch", "unreadable", "unreachable"}
    assert found["mismatch"].first_line == "assert 40 == 42"
    assert found["unreachable"].tests[0].status == "error"


def test_allure_results_dedupe_retries():
    loaded, groups = groups_of("allure-results")
    assert len(list((FIXTURES / "allure-results").glob("*-result.json"))) == 9
    assert statuses(loaded) == {
        "test_adds_an_item": "passed", "test_shows_the_total": "failed",
        "test_reads_the_order": "error", "test_pays_by_card": "error",
        "test_rounds_tax": "skipped", "test_rounds_shipping": "passed",
        "test_prints_a_receipt": "skipped", "test_recovers_on_retry": "flaky"}
    found = by_reason(groups)
    assert found["mismatch"].tests[0].evidence[0].name.endswith("-attachment.png")
    assert {t.flow for t in loaded.tests} == {"tests.test_shop"}


def test_flaky_is_tallied_not_failed():
    code, out, _ = run(FIXTURES / "playwright-report.json", cwd=FIXTURES)
    assert code == 0
    assert out.splitlines()[0] == "Triage: 2 failed of 5 - 2 root causes"
    assert "| cart.spec.js | 5 | 2 failed, 1 flaky, 1 skipped, 1 passed |" in out


def test_ansi_is_stripped_before_grouping(tmp_path):
    data = {"tests": [{"id": "t::a", "status": "failed",
                       "message": "\x1b[31mTimeoutError: waited 5 s\x1b[39m"}]}
    (tmp_path / "a.json").write_text(json.dumps(data), encoding="utf-8")
    loaded = triage.load(tmp_path / "a.json")
    [group] = triage.triage(loaded)
    assert group.reason == "timeout" and group.first_line == "TimeoutError: waited 5 s"


def temp_env(tmp_path):
    env = dict(os.environ)
    env.update(TMPDIR=str(tmp_path), TEMP=str(tmp_path), TMP=str(tmp_path))
    return env


def test_new_workdir_makes_a_fresh_folder_each_call(tmp_path):
    env = temp_env(tmp_path)
    first = run("--new-workdir", env=env)
    second = run("--new-workdir", env=env)
    assert first[0] == second[0] == 0
    a, b = Path(first[1].strip()), Path(second[1].strip())
    assert a != b and a.parent == b.parent == tmp_path
    assert a.name.startswith("triage-") and not any(a.iterdir())


def test_new_workdir_takes_no_input(tmp_path):
    assert run(FIXTURES / "pytest.xml", "--new-workdir", env=temp_env(tmp_path))[0] == 2
    assert not list(tmp_path.iterdir())


def fp_of(path, cwd=None):
    return run(path, cwd=cwd)[1].splitlines()[1].removeprefix("Fingerprint: ")


def test_fingerprint_is_stable_and_tracks_input(tmp_path):
    first = fp_of(FIXTURES / "failures.json")
    assert len(first) == 12 and first == fp_of(FIXTURES / "failures.json")
    data = json.loads((FIXTURES / "failures.json").read_text(encoding="utf-8"))
    data["tests"][2]["status"] = "failed"
    (tmp_path / "changed.json").write_text(json.dumps(data), encoding="utf-8")
    assert fp_of(tmp_path / "changed.json") != first


def write_guesses(tmp_path, causes, fp=None):
    data = {"fingerprint": fp or fp_of(FIXTURES / "failures.json"), "causes": causes}
    path = tmp_path / "guesses.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_guesses_go_into_report_and_drafts(tmp_path):
    guesses = write_guesses(tmp_path, {"1": {"cause": "the sort dropdown ignores the choice",
                                             "severity": "Major", "why": "sorting is broken"}})
    out_file, defects = tmp_path / "triage.md", tmp_path / "defects"
    code, _, err = run(FIXTURES / "failures.json", "--out", out_file, "--guesses", guesses,
                       "--defects-dir", defects)
    assert code == 0, err
    text = out_file.read_text(encoding="utf-8")
    assert ("- **Likely cause (guess):** the sort dropdown ignores the choice\n"
            "- **Severity (guess):** Major - sorting is broken\n") in text
    assert "- **Likely cause (guess):** unknown\n- **Severity (guess):** unknown\n" in text
    draft = (defects / "DEF-01-page-did-not-show-locator-expected.md").read_text(
        encoding="utf-8")
    assert draft.index("## Likely cause (guess)") < draft.index("## Severity (guess)") \
        < draft.index("## Scope")


def test_stdout_report_has_no_guess_lines():
    assert "(guess)" not in run(FIXTURES / "failures.json")[1]


@pytest.mark.parametrize("causes, fp, message", [
    ({}, "000000000000", "does not match"),
    ({"9": {"cause": "c", "severity": "Major"}}, None, "no root cause '9'"),
    ({"x": {"cause": "c", "severity": "Major"}}, None, "no root cause 'x'"),
    ({"1": {"cause": "c", "severity": "High"}}, None, "is not one of"),
    ({"1": {"cause": "two\nlines", "severity": "Major"}}, None, "one-line"),
    ({"1": {"cause": "c", "severity": "Major", "why": "a\nb"}}, None, "one-line"),
    ({"1": {"cause": "", "severity": "Major"}}, None, "one-line"),
    ({"1": "Major"}, None, "must be an object"),
])
def test_bad_guesses_exit_4(tmp_path, causes, fp, message):
    guesses = write_guesses(tmp_path, causes, fp)
    out_file = tmp_path / "triage.md"
    code, _, err = run(FIXTURES / "failures.json", "--out", out_file, "--guesses", guesses)
    assert code == 4 and message in err
    assert not out_file.exists()


def test_one_test_description_has_no_same_line_sentence(tmp_path):
    run(FIXTURES / "failures.json", "--defects-dir", tmp_path)
    draft = (tmp_path / "DEF-02-bad-http-status-httpx-httpstatuserror-server.md").read_text(
        encoding="utf-8")
    assert "## Description\n\nThe system answered with an HTTP status the check does not " \
           "accept.\n\n" in draft


def test_paths_with_spaces_are_bracketed(tmp_path):
    data = {"tests": [{"id": "t::a", "status": "failed", "message": "assert 1 == 2",
                       "evidence": ["shots/one screen.png"]}]}
    (tmp_path / "a.json").write_text(json.dumps(data), encoding="utf-8")
    out = run(tmp_path / "a.json", cwd=tmp_path)[1]
    assert "![t::a](<shots/one screen.png>)" in out
