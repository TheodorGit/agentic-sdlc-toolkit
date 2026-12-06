"""plan_check.py, run the way plan-change runs it: from the repo root, on one plan file."""

import subprocess
import sys

import pytest
from conftest import PLUGIN_ROOT

SCRIPT = PLUGIN_ROOT / "skills/plan-change/scripts/plan_check.py"

PLAN = """# Plan: rating summary

## Goal

Show the average rating.

## Acceptance criteria

- AC-1: the detail API returns `approved_count`.
- AC-2: the card shows "3 reviews, 4.2 average".

## UI contract

- UI-1: label "reviews" (new)

## Coverage

| Item | Change | Test |
|---|---|---|
| AC-1 | `app/api.py` | `tests/test_api.py::test_count` |
| AC-2 | `static/card.js` | `tests/test_pages.py::test_label` |
| UI-1 | `static/card.html` | `tests/test_pages.py::test_label` |

## Risks

- Undo: revert.
"""

SPEC = """# Spec: ratings

## Acceptance criteria
- AC-1: the API returns the count.
- AC-2: the API returns the average.

## UI contract
- UI-1: label "reviews" (new)
"""

FROM_SPEC = """Spec: docs/spec/ratings.md

# Plan

## Coverage

| Item | Change | Test |
|---|---|---|
| AC-1 | api | test_count |
| AC-2 | api | test_average |
| UI-1 | card | test_label |
"""


def run(tmp_path, plan_text=None, *args):
    if plan_text is not None:
        (tmp_path / "plan.md").write_text(plan_text, encoding="utf-8")
        args = ("plan.md",)
    proc = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=tmp_path,
                          capture_output=True, timeout=60)
    return proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8")


def problems(tmp_path, plan_text):
    code, out, err = run(tmp_path, plan_text)
    assert err == "" and (code == 1) == bool(out), (code, out, err)
    return out.splitlines()


def test_a_complete_plan_passes(tmp_path):
    assert run(tmp_path, PLAN) == (0, "", "")


@pytest.mark.parametrize("old, new, line", [
    ("## Acceptance criteria", "## Criteria",
     "## Acceptance criteria: missing; a plan with no Spec: line defines its own "
     "'- AC-1: ...' items"),
    ("- AC-1: the detail API returns `approved_count`.\n- AC-2: the card shows \"3 reviews, "
     "4.2 average\".", "- returns the count", "## Acceptance criteria: no '- AC-n:' line"),
    ("| AC-2 | `static/card.js` | `tests/test_pages.py::test_label` |\n", "",
     "## Coverage: no row for AC-2"),
    ("| UI-1 | `static/card.html` | `tests/test_pages.py::test_label` |\n", "",
     "## Coverage: no row for UI-1"),
    ("| UI-1 |", "| UI-2 |", "## Coverage: no row for UI-1"),
    ("## Coverage", "## Tests", "## Coverage: missing; add one table row per AC-n and UI-n item"),
    ("- UI-1: label", "- AC-1: label", "AC-1: defined 2 times"),
])
def test_plan_without_a_spec(tmp_path, old, new, line):
    assert old in PLAN
    assert line in problems(tmp_path, PLAN.replace(old, new))


def test_undefined_and_doubled_rows(tmp_path):
    text = PLAN.replace("| UI-1 |", "| AC-9 |").replace(
        "## Risks", "| AC-1 | again | again |\n\n## Risks")
    assert problems(tmp_path, text) == [
        "## Coverage: no row for UI-1",
        "## Coverage: row AC-9 names no defined item",
        "## Coverage: AC-1 has 2 rows"]


@pytest.fixture
def spec(tmp_path):
    (tmp_path / "docs/spec").mkdir(parents=True)
    (tmp_path / "docs/spec/ratings.md").write_text(SPEC, encoding="utf-8")
    return tmp_path


def test_a_plan_that_covers_its_spec_passes(spec):
    assert run(spec, FROM_SPEC) == (0, "", "")
    assert run(spec, FROM_SPEC.replace("Spec: docs/spec/ratings.md",
                                       "Spec: `docs/spec/ratings.md`")) == (0, "", "")


def test_a_spec_item_with_no_row(spec):
    assert problems(spec, FROM_SPEC.replace("| AC-2 | api | test_average |\n", "")) == [
        "## Coverage: no row for AC-2"]


def test_a_plan_with_a_spec_defines_no_criteria(spec):
    text = FROM_SPEC.replace("# Plan\n", "# Plan\n\n## Acceptance criteria\n- AC-3: more\n")
    assert problems(spec, text) == [
        "plan defines AC-3 next to a Spec: line; cover the spec's items instead and send a "
        "missing one back to the spec"]


def test_a_missing_spec(tmp_path):
    assert problems(tmp_path, FROM_SPEC) == ["Spec: docs/spec/ratings.md not found"]


@pytest.mark.parametrize("args", [(), ("a.md", "b.md"), ("missing.md",)])
def test_usage_errors_exit_2(tmp_path, args):
    code, out, err = run(tmp_path, None, *args)
    assert (code, out) == (2, "") and err.startswith("plan_check.py: ")


def test_a_plan_that_is_not_utf8(tmp_path):
    (tmp_path / "plan.md").write_bytes(b"## Acceptance criteria\n- AC-1: \xff\n")
    code, out, err = run(tmp_path, None, "plan.md")
    assert (code, out) == (2, "") and "cannot read plan" in err
