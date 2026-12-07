"""qa_report_gate.py and qa_fresh.py together: the gate's recorded tree is the one commit checks."""

import json
import shutil
import subprocess
import sys

import pytest
from conftest import PLUGIN_ROOT
from test_qa_check import PLAN, report
from test_qa_report_gate import NAME, gate

FRESH = PLUGIN_ROOT / "skills" / "commit" / "scripts" / "qa_fresh.py"
RUN = "qa-results/20261207-1"
SKIPPED_ROW = "| pytest | 0 |\n| wsl -d Ubuntu -- bash scripts/linux_check.sh | skipped |"


def qa_fresh(root):
    return subprocess.run([sys.executable, str(FRESH)], cwd=root, capture_output=True, text=True,
                          timeout=60)


@pytest.fixture
def app(repo):
    repo.write("docs/plans/p.md", PLAN).write("tests/test_api.py", "def test_x():\n    pass\n")
    repo.write("app.py", "A = 1\n").stage().commit()
    repo.write("app.py", "A = 2\n")  # the change QA tested
    return repo


def write_report(app):
    """The Write tool's two halves: the PreToolUse gate, then the file itself."""
    code, err = gate(app.root, app.root / RUN / "qa.md", report())
    app.write(f"{RUN}/qa.md", report())
    return code, err


def test_the_gate_records_the_tree_in_a_run_folder_that_does_not_exist_yet(app):
    assert write_report(app) == (0, "")
    assert (app.root / RUN / "tree.json").is_file()


def test_a_report_the_gate_let_through_is_fresh_for_commit(app):
    write_report(app)
    done = qa_fresh(app.root)
    assert (done.returncode, done.stdout.strip()) == (0, f"fresh: {RUN}/qa.md")


def test_an_edit_after_the_gated_report_makes_it_stale_for_commit(app):
    write_report(app)
    app.write("app.py", "A = 3\n")
    done = qa_fresh(app.root)
    assert (done.returncode, done.stdout.strip()) == (
        1, f"not fresh: app.py changed since {RUN}/qa.md")


def test_a_test_file_added_after_the_gated_report_makes_it_stale_for_commit(app):
    write_report(app)
    app.write("tests/test_more.py", "def test_y():\n    pass\n")
    done = qa_fresh(app.root)
    assert (done.returncode, done.stdout.strip()) == (
        1, f"not fresh: tests/test_more.py changed since {RUN}/qa.md")


def test_a_blocked_report_records_nothing_in_a_run_folder_that_exists(app):
    app.write(f"{RUN}/notes.md", "n\n")
    code, _ = gate(app.root, app.root / RUN / "qa.md", report(verdict="not ready"))
    assert code == 2
    assert not (app.root / RUN / "tree.json").exists()


def test_a_report_written_again_after_a_test_change_is_fresh_again(app):
    write_report(app)
    app.write("tests/test_more.py", "def test_y():\n    pass\n")
    assert write_report(app) == (0, "")
    done = qa_fresh(app.root)
    assert (done.returncode, done.stdout.strip()) == (0, f"fresh: {RUN}/qa.md")


def test_a_ready_report_listing_a_skipped_check_is_not_fresh_for_commit(app):
    text = report().replace("| pytest | 0 |", SKIPPED_ROW)
    assert gate(app.root, app.root / RUN / "qa.md", text) == (0, "")
    app.write(f"{RUN}/qa.md", text)
    done = qa_fresh(app.root)
    assert (done.returncode, done.stdout.strip()) == (
        1, f"not fresh: {RUN}/qa.md has a command with a non-zero exit code")


def test_a_missing_qa_fresh_script_allows_the_report_with_one_note(app, tmp_path):
    plugin = tmp_path / "plugin"
    for rel in ("hooks/qa_report_gate.py", "skills/test-change/scripts/qa_check.py",
                "skills/plan-change/scripts/plan_check.py"):
        (plugin / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(PLUGIN_ROOT / rel, plugin / rel)
    event = {"tool_name": "Write", "cwd": str(app.root),
             "tool_input": {"file_path": str(app.root / RUN / "qa.md"), "content": report()}}
    proc = subprocess.run([sys.executable, str(plugin / "hooks/qa_report_gate.py")],
                          input=json.dumps(event).encode(), capture_output=True, timeout=60)
    err = proc.stderr.decode("utf-8")
    assert (proc.returncode, proc.stdout) == (0, b"")
    assert err.startswith(NAME) and "work tree not recorded" in err
    assert len(err.splitlines()) == 1
    assert not (app.root / RUN / "tree.json").exists()


def test_a_project_in_a_subfolder_of_the_repo_falls_back_to_the_verifier(repo):
    repo.write("svc/docs/plans/p.md", PLAN)
    repo.write("svc/tests/test_api.py", "def test_x():\n    pass\n")
    repo.stage().commit()
    project = repo.root / "svc"
    assert gate(project, project / RUN / "qa.md", report()) == (0, "")
    repo.write(f"svc/{RUN}/qa.md", report())
    done = qa_fresh(repo.root)
    assert (done.returncode, done.stdout.strip()) == (1, "not fresh: no report under qa-results/")


@pytest.mark.parametrize("saved", ["{not json", "{}", '{"files": []}', "[]"])
def test_a_tree_json_that_is_not_a_saved_tree_is_not_fresh(app, saved):
    write_report(app)
    app.write(f"{RUN}/tree.json", saved)
    done = qa_fresh(app.root)
    assert done.returncode == 1 and done.stdout.startswith("not fresh: ")
    assert "is not a saved work tree" in done.stdout
