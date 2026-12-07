"""qa_fresh.py, the commit skill's check that the newest QA report still describes the work tree."""

import subprocess
import sys

import pytest
from conftest import PLUGIN_ROOT

SCRIPT = PLUGIN_ROOT / "skills" / "commit" / "scripts" / "qa_fresh.py"
READY = "Plan: docs/plans/p.md\nVerdict: ready\n\n## Commands\n\n| Command | Exit code |\n" \
        "|---|---|\n| pytest | 0 |\n| ruff check . | 0 |\n"


def qa_fresh(root, *args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=root, capture_output=True,
                          text=True, timeout=60)


def report(repo, run="20261207-1", text=READY, record=True):
    repo.write(f"qa-results/{run}/qa.md", text)
    if record:
        assert qa_fresh(repo.root, "record", f"qa-results/{run}").returncode == 0


@pytest.fixture
def app(repo):
    repo.write("app/a.py", "a\n").write(".gitignore", "build/\n").stage().commit()
    repo.write("app/a.py", "a2\n")  # the change under test
    return repo


def test_a_ready_report_with_nothing_changed_is_fresh(app):
    report(app)
    done = qa_fresh(app.root)
    assert (done.returncode, done.stdout.strip()) == (0, "fresh: qa-results/20261207-1/qa.md")


def test_it_runs_from_a_subfolder(app):
    report(app)
    assert qa_fresh(app.root / "app").returncode == 0


@pytest.mark.parametrize("edit", ["modify", "add", "delete"])
def test_a_changed_file_makes_the_report_stale(app, edit):
    report(app)
    if edit == "modify":
        app.write("app/a.py", "a3\n")
    elif edit == "add":
        app.write("app/new.py", "n\n")
    else:
        (app.root / "app/a.py").unlink()
    done = qa_fresh(app.root)
    assert done.returncode == 1 and done.stdout.startswith("not fresh: app/")
    assert "changed since qa-results/20261207-1/qa.md" in done.stdout


def test_a_change_under_qa_results_alone_keeps_it_fresh(app):
    report(app)
    app.write("qa-results/20261207-1/notes.md", "n\n").write("qa-results/other/x.md", "x\n")
    assert qa_fresh(app.root).returncode == 0


def test_an_ignored_file_does_not_count(app):
    report(app)
    app.write("build/out.txt", "o\n")
    assert qa_fresh(app.root).returncode == 0


@pytest.mark.parametrize("text, reason", [
    (READY.replace("Verdict: ready", "Verdict: ready with conditions"), "is not Verdict: ready"),
    (READY.replace("Verdict: ready", "Verdict: not ready"), "is not Verdict: ready"),
    (READY.replace("| ruff check . | 0 |", "| ruff check . | 1 |"), "non-zero exit code"),
    (READY.split("## Commands")[0], "lists no command"),
    (READY.replace("| pytest | 0 |\n| ruff check . | 0 |\n", ""), "lists no command"),
])
def test_a_report_that_cannot_stand_in(app, text, reason):
    report(app, text=text)
    done = qa_fresh(app.root)
    assert done.returncode == 1 and done.stdout.startswith("not fresh: ") and reason in done.stdout


def test_no_tree_json(app):
    report(app, record=False)
    done = qa_fresh(app.root)
    assert done.returncode == 1 and "no tree.json next to" in done.stdout


def test_no_qa_results(app):
    done = qa_fresh(app.root)
    assert (done.returncode, done.stdout.strip()) == (1, "not fresh: no report under qa-results/")


def test_the_newest_report_wins_by_date_then_by_number(app):
    report(app, run="20261206-12", text=READY.replace("| pytest | 0 |", "| pytest | 1 |"))
    report(app, run="20261207-9", text=READY.replace("| pytest | 0 |", "| pytest | 1 |"))
    report(app, run="20261207-10")
    assert qa_fresh(app.root).stdout.strip() == "fresh: qa-results/20261207-10/qa.md"
    report(app, run="20261207-11", text=READY.replace("| pytest | 0 |", "| pytest | 1 |"))
    assert qa_fresh(app.root).returncode == 1


def test_a_newer_folder_without_a_report_is_passed_over(app):
    report(app, run="20261207-1")
    app.write("qa-results/20261207-2/tree.json", "{}")
    assert qa_fresh(app.root).stdout.strip() == "fresh: qa-results/20261207-1/qa.md"


def test_outside_a_git_repo_exits_2(tmp_path):
    done = qa_fresh(tmp_path)
    assert (done.returncode, done.stdout) == (2, "")
    assert "not inside a git work tree" in done.stderr


@pytest.mark.parametrize("args", [["record"], ["check"], ["record", "a", "b"]])
def test_usage_errors_exit_2(app, args):
    done = qa_fresh(app.root, *args)
    assert done.returncode == 2 and "usage" in done.stderr
