"""Cross-file contracts of the QA split: references resolve, commands match, wording is copied."""

import re
import subprocess
import sys

import pytest
from conftest import PLUGIN_ROOT, ROOT

SKILLS = PLUGIN_ROOT / "skills"
VERIFIER = PLUGIN_ROOT / "agents" / "verifier.md"
TEST_CHANGE = SKILLS / "test-change" / "SKILL.md"
COMMIT = SKILLS / "commit" / "SKILL.md"
PLAN_CHECK = SKILLS / "plan-change" / "scripts" / "plan_check.py"
QA_FRESH_CMD = 'python "${CLAUDE_SKILL_DIR}/scripts/qa_fresh.py"'


def text(path):
    return path.read_text(encoding="utf-8")


def flat(path):
    """The file's words on one line, so a phrase wrapped across lines still matches."""
    return " ".join(text(path).split())


def labels(path):
    """Headings without their number, and bold labels, of a markdown file."""
    body = text(path)
    heads = re.findall(r"^#+ (?:\d+\. )?(.+?)\s*$", body, re.M)
    return heads + re.findall(r"\*\*([^*]+)\*\*", body)


@pytest.mark.parametrize("source, label, target", [
    ("agents/verifier.md", "Run each check", "agents/verifier.md"),
    ("skills/test-change/SKILL.md", "Find the documented checks", "agents/verifier.md"),
    ("skills/test-change/SKILL.md", "Skip anything with side effects", "agents/verifier.md"),
    ("skills/test-change/SKILL.md", "QA in a separate session", "skills/build-change/SKILL.md"),
    ("skills/dev/SKILL.md", "QA in a separate session", "skills/build-change/SKILL.md"),
    ("skills/test-change/SKILL.md", "Criteria review", "skills/qa/reference.md"),
    ("skills/test-change/SKILL.md", "Risk analysis", "skills/qa/reference.md"),
    ("skills/test-change/SKILL.md", "Techniques", "skills/qa/reference.md"),
    ("skills/test-change/SKILL.md", "Judging a test", "skills/qa/reference.md"),
    ("skills/dev/reference.md", "Judging a test", "skills/qa/reference.md"),
    ("skills/test-change/SKILL.md", "Write the missing tests", "skills/test-change/SKILL.md"),
    ("skills/test-change/SKILL.md", "Judge the tests that exist", "skills/test-change/SKILL.md"),
    ("skills/commit/SKILL.md", "Run the checks", "skills/commit/SKILL.md"),
    ("skills/commit/SKILL.md", "Collect the change", "skills/commit/SKILL.md"),
    ("skills/commit/SKILL.md", "Update the docs", "skills/commit/SKILL.md"),
    ("skills/commit/SKILL.md", "Draft the commit message", "skills/commit/SKILL.md"),
    ("skills/docs-setup/SKILL.md", "Install the check", "skills/docs-setup/SKILL.md"),
    ("skills/small-change/SKILL.md", "Make the change", "skills/small-change/SKILL.md"),
    ("skills/spec/SKILL.md", "Draft the details", "skills/spec/SKILL.md"),
    ("skills/spec/SKILL.md", "Ask only the real decisions left", "skills/spec/SKILL.md"),
    ("skills/spec/SKILL.md", "Topic and output path", "skills/spec/SKILL.md"),
])
def test_a_reference_by_name_points_to_a_heading_or_label_that_exists(source, label, target):
    assert label in flat(PLUGIN_ROOT / source)
    assert [h for h in labels(PLUGIN_ROOT / target) if h.startswith(label)] != []


@pytest.mark.parametrize("shell", ["Bash", "PowerShell"])
def test_commit_pre_approves_the_exact_qa_fresh_command_it_runs(shell):
    frontmatter = text(COMMIT).split("\n---\n", 1)[0]
    assert f"{shell}({QA_FRESH_CMD})" in frontmatter


def test_commit_runs_qa_fresh_in_its_checks_step_exactly_as_pre_approved():
    step = text(COMMIT).split("## 3. Run the checks", 1)[1].split("\n## ", 1)[0]
    assert f"```\n{QA_FRESH_CMD}\n```" in step


def test_test_change_copies_the_verifiers_skip_list_word_for_word():
    skip = ("deploys, pushes, publishing, commands that need secrets or paid APIs, "
            "`git commit`")
    assert skip in flat(VERIFIER)
    assert skip in flat(TEST_CHANGE)


def test_test_change_copies_the_verifiers_source_order_word_for_word():
    order = ("the commands the delegating session gave you; `CLAUDE.md` / `AGENTS.md`, opened "
             "with the Read tool (a \"Commands\" or \"Running\" section); the CI workflow "
             "(`.github/workflows/*.yml` run steps); `pyproject.toml`, `package.json` scripts, "
             "`Makefile`")
    assert order in flat(VERIFIER)
    assert order in flat(TEST_CHANGE)


def test_agents_md_holds_the_check_once_rule():
    assert ("Run each check once per state of the files and take pass or fail from that run's "
            "exit code and output.") in flat(ROOT / "AGENTS.md")


QA_LEVEL_PLAN = """# Plan: order API

## Acceptance criteria

- AC-1: the total rounds half up to cents.
- AC-2: POST /orders returns 201 with the order id.
- AC-3: an order over the limit returns 422 naming the limit.

## Coverage

| Item | Change | Test |
|---|---|---|
| AC-1 | `app/total.py` | `tests/test_total.py::test_half_up` |
| AC-2 | `app/api.py` | QA: integration |
| AC-3 | `app/api.py` | `tests/test_limit.py::test_over`; QA: integration |
"""


def test_plan_check_accepts_unit_qa_only_and_combined_coverage_cells(tmp_path):
    plan = tmp_path / "plan.md"
    plan.write_text(QA_LEVEL_PLAN, encoding="utf-8")
    done = subprocess.run([sys.executable, str(PLAN_CHECK), str(plan)], capture_output=True,
                          text=True, timeout=60)
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")
