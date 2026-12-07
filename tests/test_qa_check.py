"""qa_check.py, run as qa_report_gate runs it: from the repo root, on a report file or stdin."""

import subprocess
import sys

import pytest
from conftest import PLUGIN_ROOT

SCRIPT = PLUGIN_ROOT / "skills/test-change/scripts/qa_check.py"

PLAN = """# Plan: quantity limit

## Acceptance criteria

- AC-1: an order of 1 to 10 items is accepted.
- AC-2: an order outside that range is rejected.
- AC-3: the error names the limit.

## Coverage

| AC-1 | api | tests/test_api.py |
| AC-2 | api | tests/test_api.py |
| AC-3 | api | tests/test_api.py |
"""

RISKS = ["- R-1 (high): the cart total reads the same quantity", "- R-2 (low): log wording"]
ROWS = {
    "AC-1": ["| AC-1 | happy path | unit | `tests/test_api.py::test_five` | covered | |",
             "| AC-1 | boundary | integration | `tests/test_api.py::test_edges` | added | 9, 10 |"],
    "AC-2": ["| AC-2 | partition | integration | tests/test_api.py | added | |"],
    "AC-3": ["| AC-3 | error guessing | unit | `tests/test_api.py::test_msg` | covered | |"],
    "R-1": ["| R-1 | error guessing | integration | `tests/test_api.py::test_total` | added | |"],
    "R-2": ["| R-2 | happy path | unit | `tests/test_api.py::test_log` | covered | |"],
}
HEADER = ["| Item | Technique | Level | Test | Status | Note |", "|---|---|---|---|---|---|"]


def report(rows=None, risks=None, findings="None.", verdict="ready", plan="docs/plans/p.md",
           skip=()):
    rows = {**ROWS, **(rows or {})}
    body = [row for key, group in rows.items() for row in group]
    parts = [f"Plan: {plan}", f"Verdict: {verdict}", ""]
    if "risks" not in skip:
        parts += ["## Risks", *(RISKS if risks is None else risks), ""]
    if "coverage" not in skip:
        parts += ["## Coverage", "", *HEADER, *body, ""]
    if "findings" not in skip:
        parts += ["## Findings", "", findings, ""]
    parts += ["## Commands", "", "| Command | Exit code |", "|---|---|", "| pytest | 0 |", ""]
    return "\n".join(parts)


@pytest.fixture
def root(tmp_path):
    (tmp_path / "docs/plans").mkdir(parents=True)
    (tmp_path / "docs/plans/p.md").write_text(PLAN, encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_api.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    return tmp_path


def run(root, text=None, args=None, stdin=None):
    if args is None and stdin is None:
        (root / "qa.md").write_text(text, encoding="utf-8")
        args = ["qa.md"]
    proc = subprocess.run([sys.executable, str(SCRIPT), *(args or ["-"])], cwd=root,
                          input=stdin, capture_output=True, timeout=60)
    return proc.returncode, proc.stdout.decode("utf-8").splitlines(), proc.stderr.decode()


def problems(root, text):
    code, out, err = run(root, text)
    assert code == 1 and err == "", (code, err)
    return out


def test_complete_report_passes(root):
    assert run(root, report()) == (0, [], "")


def test_stdin_is_read(root):
    assert run(root, stdin=report().encode(), args=["-"]) == (0, [], "")
    code, out, _ = run(root, stdin=report(verdict="bogus").encode(), args=["-"])
    assert code == 1 and out


@pytest.mark.parametrize("args", [[], ["a", "b"]])
def test_usage_errors_exit_2(root, args):
    proc = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=root, capture_output=True,
                          timeout=60)
    assert proc.returncode == 2 and proc.stdout == b"" and b"usage" in proc.stderr


def test_unreadable_report_exits_2(root):
    code, out, err = run(root, args=["missing.md"])
    assert (code, out) == (2, []) and "cannot read report" in err


def test_no_plan_line(root):
    out = problems(root, report().replace("Plan: docs/plans/p.md", "# Report"))
    assert out == ["line 1 must be 'Plan: <path to the plan>'"]


def test_plan_not_found(root):
    assert problems(root, report(plan="docs/plans/none.md")) == [
        "Plan: docs/plans/none.md not found"]


@pytest.mark.parametrize("verdict", ["", "Verdict: maybe"])
def test_no_or_bad_verdict(root, verdict):
    text = report().replace("Verdict: ready", verdict)
    assert any("line 2 must be 'Verdict: '" in line for line in problems(root, text))


@pytest.mark.parametrize("name", ["risks", "coverage", "findings"])
def test_each_missing_section(root, name):
    out = problems(root, report(skip=(name,)))
    assert any(line.startswith(f"## {name.capitalize()}: section missing") for line in out)


def test_bad_risk_line(root):
    out = problems(root, report(risks=["- R-1 (high): a", "- R-2 (severe): b", "- risk"]))
    assert [line for line in out if line.startswith("## Risks")] == [
        "## Risks: '- R-2 (severe): b' is not '- R-n (high|medium|low): <risk>'",
        "## Risks: '- risk' is not '- R-n (high|medium|low): <risk>'"]


def test_item_with_no_row(root):
    assert problems(root, report(rows={"AC-3": []})) == ["## Coverage: no row for AC-3"]


def test_risk_with_no_row(root):
    assert problems(root, report(rows={"R-2": []})) == ["## Coverage: no row for R-2"]


def test_row_naming_an_undefined_id(root):
    row = "| AC-9 | boundary | unit | `tests/test_api.py` | added | |"
    out = problems(root, report(rows={"AC-9": [row]}))
    assert out == ["## Coverage: row AC-9 names no item of the plan or risk of the report"]


@pytest.mark.parametrize("old, new, word", [
    ("| partition |", "| fuzzing |", "technique 'fuzzing'"),
    ("| partition | integration |", "| partition | system |", "level 'system'"),
    ("| partition | integration | tests/test_api.py | added |",
     "| partition | integration | tests/test_api.py | done |", "status 'done'"),
])
def test_bad_technique_level_or_status(root, old, new, word):
    text = report().replace(old, new)
    assert any(word in line for line in problems(root, text))


def test_a_unit_test_added_by_qa_is_a_problem(root):
    row = "| AC-3 | boundary | unit | `tests/test_api.py::test_edge` | added | |"
    rows = {"AC-3": [ROWS["AC-3"][0], row]}
    assert problems(root, report(rows=rows)) == [
        "AC-3: a missing unit test is Dev's: report a test finding and a gap row"]


@pytest.mark.parametrize("level", ["integration", "e2e"])
def test_an_integration_or_e2e_test_added_by_qa_passes(root, level):
    row = f"| AC-3 | boundary | {level} | `tests/test_api.py::test_edge` | added | |"
    rows = {"AC-3": [ROWS["AC-3"][0], row]}
    assert run(root, report(rows=rows))[0] == 0


def test_added_row_with_a_missing_file(root):
    text = report().replace("tests/test_api.py::test_msg", "tests/test_gone.py::test_msg")
    assert problems(root, text) == ["AC-3: test file tests/test_gone.py not found"]


def test_covered_row_without_a_test(root):
    text = report().replace("`tests/test_api.py::test_msg`", "-")
    assert problems(root, text) == ["AC-3: a covered row names its test file"]


def test_an_ac_with_only_happy_path_rows(root):
    rows = {"AC-3": ["| AC-3 | happy path | unit | tests/test_api.py | covered | |"]}
    assert problems(root, report(rows=rows)) == [
        "AC-3: needs a row whose technique is not 'happy path'"]


def test_a_high_risk_needs_more_than_a_happy_path_but_a_low_one_does_not(root):
    rows = {"R-1": ["| R-1 | happy path | unit | tests/test_api.py | covered | |"]}
    assert problems(root, report(rows=rows)) == [
        "R-1: needs a row whose technique is not 'happy path'"]
    assert run(root, report())[0] == 0  # R-2 is low and has only a happy path row


@pytest.mark.parametrize("row", [
    "| AC-3 | none applies | unit | tests/test_api.py | covered | |",
    "| AC-3 | boundary | unit | - | gap | |",
])
def test_none_applies_and_gap_rows_need_a_note(root, row):
    out = problems(root, report(rows={"AC-3": [row]}, verdict="ready with conditions"))
    assert any("needs a Note" in line for line in out)


def test_a_failing_ac_needs_not_ready(root):
    row = "| AC-2 | partition | unit | tests/test_api.py | failing | rejects 11, got 200 |"
    text = report(rows={"AC-2": [row]}, verdict="ready with conditions")
    assert problems(root, text) == [
        "Verdict: 'ready with conditions' should be 'not ready' (AC-2 has a failing row)"]
    assert run(root, report(rows={"AC-2": [row]}, verdict="not ready"))[0] == 0


def test_only_gap_rows_on_an_ac_need_not_ready(root):
    row = "| AC-3 | boundary | unit | - | gap | needs a browser |"
    out = problems(root, report(rows={"AC-3": [row]}, verdict="ready"))
    assert out == ["Verdict: 'ready' should be 'not ready' (AC-3 has only gap rows)"]


def test_a_gap_on_a_medium_risk_needs_ready_with_conditions(root):
    risks = [*RISKS, "- R-3 (medium): cache"]
    row = "| R-3 | error guessing | integration | - | gap | no cache in the test env |"
    text = report(rows={"R-3": [row]}, risks=risks)
    assert problems(root, text) == [
        "Verdict: 'ready' should be 'ready with conditions' (R-3 has a gap row)"]
    assert run(root, report(rows={"R-3": [row]}, risks=risks,
                            verdict="ready with conditions"))[0] == 0


def test_a_gap_that_is_not_the_only_row_leaves_the_item_ready_for_conditions(root):
    row = "| AC-3 | boundary | unit | - | gap | no way to set the clock |"
    rows = {"AC-3": [ROWS["AC-3"][0], row]}
    assert run(root, report(rows=rows, verdict="ready with conditions"))[0] == 0


def test_a_high_risk_with_only_gap_rows_needs_not_ready(root):
    row = "| R-1 | error guessing | integration | - | gap | needs prod data |"
    out = problems(root, report(rows={"R-1": [row]}, verdict="ready with conditions"))
    assert out == ["Verdict: 'ready with conditions' should be 'not ready' "
                   "(R-1 has only gap rows)"]


def test_any_finding_needs_at_least_ready_with_conditions(root):
    findings = "- F-1 (criteria): AC-3 has two meanings"
    assert problems(root, report(findings=findings)) == [
        "Verdict: 'ready' should be 'ready with conditions' (F-1 is a finding)"]
    assert run(root, report(findings=findings, verdict="ready with conditions"))[0] == 0


def test_a_backticked_test_with_a_name_passes_when_the_file_exists(root):
    assert run(root, report())[0] == 0
    text = report().replace("tests/test_api.py::test_msg", "tests/missing.py::test_msg")
    assert problems(root, text) == ["AC-3: test file tests/missing.py not found"]


def test_a_plan_with_a_spec_takes_the_specs_ids(root):
    (root / "docs/spec").mkdir()
    (root / "docs/spec/s.md").write_text(
        "# Spec\n\n## Acceptance criteria\n\n- AC-1: a\n- AC-2: b\n- AC-3: c\n- AC-4: d\n"
        "\n## UI contract\n\n- UI-1: u\n", encoding="utf-8")
    (root / "docs/plans/p.md").write_text("# Plan\n\nSpec: docs/spec/s.md\n", encoding="utf-8")
    out = problems(root, report())
    assert out == ["## Coverage: no row for AC-4", "## Coverage: no row for UI-1"]
