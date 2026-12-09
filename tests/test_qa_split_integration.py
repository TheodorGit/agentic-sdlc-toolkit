"""QA's integration tests of the 0.7.0 split: gate, qa_fresh and git; lint_on_edit; skill text."""

import hashlib
import json
import re
import subprocess
import sys

import pytest
from conftest import PLUGIN_ROOT, ROOT
from test_hooks import _ruff_env, needs_ruff, run_lint
from test_qa_check import PLAN, ROWS, report
from test_qa_report_gate import NAME, gate

FRESH = PLUGIN_ROOT / "skills" / "commit" / "scripts" / "qa_fresh.py"
RUN = "qa-results/20261207-1"
SKILLS = PLUGIN_ROOT / "skills"


def qa_fresh(root):
    return subprocess.run([sys.executable, str(FRESH)], cwd=root, capture_output=True, text=True,
                          timeout=60)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def put(root, rel, data: bytes):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


@pytest.fixture
def app(repo):
    """A committed file changed since, an untracked test, an ignored file and an older run."""
    put(repo.root, ".gitignore", b"build/\n")
    put(repo.root, "app.py", b"A = 1\n")
    repo.stage().commit()
    put(repo.root, "app.py", b"A = 2\n")
    put(repo.root, "docs/plans/p.md", PLAN.encode())
    put(repo.root, "tests/test_api.py", b"def test_x():\n    pass\n")
    put(repo.root, "build/out.txt", b"ignored\n")
    put(repo.root, "qa-results/20261206-1/qa.md", b"an older report\n")
    return repo


def write_report(app, run=RUN, text=None):
    """The Write tool's two halves: the PreToolUse gate, then the file itself."""
    text = report() if text is None else text
    code, err = gate(app.root, app.root / run / "qa.md", text)
    if code == 0:
        put(app.root, f"{run}/qa.md", text.encode())
    return code, err


def test_the_recorded_tree_is_the_sha256_of_every_non_ignored_file_outside_qa_results(app):
    assert write_report(app) == (0, "")
    saved = json.loads((app.root / RUN / "tree.json").read_text(encoding="utf-8"))
    assert saved == {"files": {
        ".gitignore": sha(b"build/\n"),
        "app.py": sha(b"A = 2\n"),
        "docs/plans/p.md": sha(PLAN.encode()),
        "tests/test_api.py": sha(b"def test_x():\n    pass\n"),
    }}


def test_a_failed_recording_adds_exactly_one_stderr_line(tmp_path):
    put(tmp_path, "docs/plans/p.md", PLAN.encode())
    put(tmp_path, "tests/test_api.py", b"def test_x():\n    pass\n")
    code, err = gate(tmp_path, tmp_path / RUN / "qa.md", report())  # not a git repo
    assert code == 0
    assert err.splitlines() == [err.strip()] and err.startswith(NAME)
    assert not (tmp_path / RUN / "tree.json").exists()


@pytest.mark.parametrize("tool", ["Edit", "NotebookEdit"])
def test_a_blocked_edit_of_the_report_records_nothing(app, tool):
    code, _ = gate(app.root, app.root / RUN / "qa.md", report(), tool=tool)
    assert code == 2
    assert not (app.root / RUN).exists()


def test_a_write_of_another_file_in_the_run_folder_records_nothing(app):
    assert gate(app.root, app.root / RUN / "notes.md", "notes") == (0, "")
    assert not (app.root / RUN).exists()


def test_the_gate_blocks_a_report_where_qa_added_a_unit_test_and_records_nothing(app):
    row = "| AC-3 | boundary | unit | `tests/test_api.py::test_edge` | added | |"
    code, err = write_report(app, text=report(rows={"AC-3": [ROWS["AC-3"][0], row]}))
    assert code == 2
    assert "AC-3: a missing unit test is Dev's: report a test finding and a gap row" in err
    assert not (app.root / RUN / "tree.json").exists()


@pytest.mark.parametrize("folder", ["qa-results/r1", "qa-results/20261207",
                                    "qa-results/20261207-1a", "qa-results/2026127-1"])
def test_a_report_in_a_folder_not_named_date_dash_number_is_not_found(app, folder):
    (app.root / "qa-results/20261206-1/qa.md").unlink()
    assert write_report(app, run=folder) == (0, "")
    done = qa_fresh(app.root)
    assert (done.returncode, done.stdout.strip()) == (1, "not fresh: no report under qa-results/")


@pytest.mark.parametrize("rel", ["qa-results-old/x.txt", "app/qa-results/x.txt"])
def test_a_change_in_a_folder_only_named_like_qa_results_makes_it_stale(app, rel):
    write_report(app)
    put(app.root, rel, b"x\n")
    done = qa_fresh(app.root)
    assert (done.returncode, done.stdout.strip()) == (
        1, f"not fresh: {rel} changed since {RUN}/qa.md")


def test_staging_the_changed_files_keeps_it_fresh(app):
    write_report(app)
    app.stage()
    done = qa_fresh(app.root)
    assert (done.returncode, done.stdout.strip()) == (0, f"fresh: {RUN}/qa.md")


def test_a_verdict_in_another_case_is_still_ready(app):
    assert write_report(app, text=report().replace("Verdict: ready", "Verdict: Ready")) == (0, "")
    done = qa_fresh(app.root)
    assert (done.returncode, done.stdout.strip()) == (0, f"fresh: {RUN}/qa.md")


def test_the_older_run_folder_is_passed_over_for_the_gated_one(app):
    write_report(app)
    assert qa_fresh(app.root).stdout.strip() == f"fresh: {RUN}/qa.md"


@needs_ruff
def test_lint_relative_path_leaving_the_project_through_dotdot_is_quiet(project):
    (project.parent / "outside" / "bad.py").write_text("import os\n", encoding="utf-8")
    assert run_lint("../outside/bad.py", project, env=_ruff_env(project)) == (0, "", "")


@needs_ruff
def test_lint_file_outside_cwd_is_quiet_when_project_dir_is_unset(project):
    (project.parent / "outside" / "bad.py").write_text("import os\n", encoding="utf-8")
    env = _ruff_env(project)
    del env["CLAUDE_PROJECT_DIR"]
    assert run_lint(project.parent / "outside" / "bad.py", project, env=env) == (0, "", "")


@pytest.fixture
def project(tmp_path):
    (tmp_path / "proj").mkdir()
    (tmp_path / "outside").mkdir()
    return tmp_path / "proj"


def section(path, heading):
    """The body under a `## ` heading that starts with `heading`, joined onto one line."""
    body = path.read_text(encoding="utf-8")
    match = re.search(rf"^## {re.escape(heading)}.*?$(.*?)(?=^## |\Z)", body, re.M | re.S)
    assert match, f"{path.name}: no heading '## {heading}'"
    return " ".join(match.group(1).split())


def flat(path):
    return " ".join(path.read_text(encoding="utf-8").split())


def test_plan_change_coverage_cell_names_unit_qa_level_or_both():
    text = section(SKILLS / "plan-change" / "SKILL.md", "2. Write the plan")
    assert ("The third cell is the unit test Dev writes, `QA: integration` or `QA: e2e` when only "
            "that level can show the item, or both separated by `; `") in text
    assert "Keep one row per item." in text
    assert ("Dev writes unit tests only; QA writes the rest in its own session, when the person "
            "runs QA at the commit.") in text


def test_build_change_writes_unit_tests_and_none_for_a_qa_entry():
    text = section(SKILLS / "build-change" / "SKILL.md", "2. Build")
    assert "Write the test each Coverage row names" in text
    assert ("write the unit tests only, and no test for a `QA: integration` or `QA: e2e` entry"
            in text)


def test_dev_reference_states_the_split_and_the_small_change_exception():
    text = section(SKILLS / "dev" / "reference.md", "6. Tests with the code")
    assert "For a planned change Dev writes the unit tests with the code" in text
    assert "writes the integration, API and e2e tests and judges Dev's unit tests" in text
    assert "A small change's author writes each test at the level the behaviour lives" in text


def test_dev_fixing_qa_findings_answers_each_kind_of_gap():
    text = section(SKILLS / "dev" / "SKILL.md", "Fixing QA findings")
    assert "for a unit test, write it when it can be written now" in text
    assert ("For an integration, API or e2e item, QA writes the test: fix only what blocks it"
            in text)
    assert "leave the test to the next QA run" in text


def test_test_change_writes_no_unit_test_and_names_the_finding_in_the_gap_note():
    text = section(SKILLS / "test-change" / "SKILL.md", "6. Write the missing tests")
    assert "Write each designed integration, API or e2e test that has no `covered` test" in text
    assert ("Write no unit test. A designed unit test with no `covered` test is a `gap` row at "
            "level `unit` whose Note names its `test` finding (`F-n`)") in text


def test_qa_skill_description_and_opening_state_the_split():
    text = flat(SKILLS / "qa" / "SKILL.md")
    assert "writes the integration, API and e2e tests and judges Dev's unit tests" in text
    assert "Dev writes the unit tests; you judge them" in text


def test_test_change_runs_every_check_after_its_last_test_write():
    text = section(SKILLS / "test-change" / "SKILL.md", "7. Run")
    assert "after your last write to a test file; when you fix a test of your own, run every" \
           " check again" in text
    assert ("A check other than the tests that exits non-zero is a `code` finding naming the "
            "command and its first error lines") in text


def test_report_commands_lists_each_check_once_from_its_last_run():
    text = flat(SKILLS / "test-change" / "SKILL.md").split("## 8. Report", 1)[1]
    assert "**Commands:** each check once, from its last run under Run, with its exit code." in text


def test_commit_acts_on_each_qa_fresh_exit_code():
    text = section(SKILLS / "commit" / "SKILL.md", "4. Run the checks")
    assert "Skip the verifier." in text
    assert "Exit 1 (`not fresh: <reason>`): delegate to the verifier" in text
    assert "Exit 2: an error. Stop and show it." in text
    assert "the call may ask for approval, as `snapshot.py compare` does" in text


def test_gate_2_checks_item_shows_the_qa_report_when_fresh():
    text = section(SKILLS / "commit" / "SKILL.md", "7. Gate 2")
    assert ("**Checks:** the verifier's table, or, when `qa_fresh.py` exited 0, the report path "
            "and the `## Commands` table of that report") in text


def test_plugin_version_is_0_8_0():
    manifest = json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(
        encoding="utf-8"))
    assert manifest["version"] == "0.8.0"
    assert "commit offers" in manifest["description"]


def test_plugin_readme_rows_match_the_split():
    text = flat(PLUGIN_ROOT / "README.md")
    assert "the test each Coverage row names" in text
    assert "writes the integration, API and e2e tests, judges Dev's unit tests" in text
    assert "writes the missing integration, API and e2e tests, runs every documented check" in text
    assert "per `qa_fresh.py`" in text
    assert "Silent if ruff is not installed, and for a file outside the project folder." in text


def test_best_practices_row_for_the_split_is_enforced_by_qa_check():
    rows = [line for line in (ROOT / "docs" / "BEST_PRACTICES.md").read_text(
        encoding="utf-8").splitlines() if line.startswith("| The author writes the unit tests")]
    assert len(rows) == 1
    assert "`qa_check.py`" in rows[0].split("|")[-2]


def test_ai_sdlc_says_commit_skips_the_verifier_on_a_fresh_ready_run():
    text = flat(ROOT / "docs" / "AI_SDLC.md")
    assert "`/agentic-sdlc:build-change` (unit tests for a planned change" in text
    assert "skipped by `commit` when the newest QA report is `ready`" in text
