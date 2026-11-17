"""docs_check.py, the git commit-msg check: every case in docs/hooks-spec.md."""

import os
import stat
import subprocess
import sys

import pytest
from conftest import PLUGIN_ROOT

SCRIPT = PLUGIN_ROOT / "skills" / "docs-setup" / "scripts" / "docs_check.py"
TODOS = "# Todos\n\n## Steps\n1. Add.\n\n## Files\n- `app/todos.py`\n- `app/models/*.py`\n" \
        "- `app/static/`\n\n## Known limits\n- `app/other.py` is not listed here\n"


def run(root, message="Change", env=None):
    msg = root / ".git" / "TEST_MSG"
    msg.write_text(message, encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), str(msg)], cwd=root, capture_output=True,
                          text=True, env=env)


@pytest.fixture
def flows(repo):
    repo.write("docs/flows/todos.md", TODOS).write("app/todos.py", "x = 1\n")
    repo.write("app/models/todo.py", "y = 1\n").write("app/static/app.js", "z\n")
    repo.write("app/other.py", "o = 1\n").write("README.md", "r\n")
    return repo.stage().commit()


def test_no_flows_dir_passes(repo):
    repo.write("app/todos.py", "x = 2\n").stage()
    done = run(repo.root)
    assert (done.returncode, done.stderr) == (0, "")


def test_covered_file_without_its_doc_is_blocked(flows):
    flows.write("app/todos.py", "x = 2\n").stage()
    done = run(flows.root)
    assert done.returncode == 1
    assert "app/todos.py -> docs/flows/todos.md" in done.stderr
    assert "Docs-checked:" in done.stderr


def test_covered_file_with_its_doc_staged_passes(flows):
    flows.write("app/todos.py", "x = 2\n").write("docs/flows/todos.md", TODOS + "\nmore\n")
    assert run(flows.stage().root).returncode == 0


def test_trailer_with_reason_passes(flows):
    flows.write("app/todos.py", "x = 2\n").stage()
    assert run(flows.root, "Rename a variable\n\nDocs-checked: refactor only\n").returncode == 0


@pytest.mark.parametrize("message", ["Fix\n\nDocs-checked:\n", "Fix\n\nDocs-checked:   \n",
                                     "Fix\n# Docs-checked: commented out\n"])
def test_empty_or_commented_trailer_does_not_count(flows, message):
    flows.write("app/todos.py", "x = 2\n").stage()
    assert run(flows.root, message).returncode == 1


@pytest.mark.parametrize("rel", ["app/models/todo.py", "app/models/new.py", "app/static/app.js",
                                 "app/static/img/logo.svg"])
def test_glob_and_dir_entries_cover_files(flows, rel):
    flows.write(rel, "changed\n").stage()
    done = run(flows.root)
    assert done.returncode == 1 and rel in done.stderr


def test_unlisted_file_passes(flows):
    flows.write("app/other.py", "o = 2\n").write("README.md", "r2\n").stage()
    assert run(flows.root).returncode == 0


def test_rename_away_from_a_covered_path_is_blocked(flows):
    (flows.root / "lib").mkdir()
    flows.git("mv", "app/todos.py", "lib/todos.py")
    done = run(flows.root)
    assert done.returncode == 1 and "app/todos.py -> docs/flows/todos.md" in done.stderr


def test_delete_of_a_covered_path_is_blocked(flows):
    flows.git("rm", "-q", "app/todos.py")
    assert run(flows.root).returncode == 1


def test_docs_only_commit_passes(flows):
    flows.write("docs/flows/todos.md", TODOS + "\nedit\n").write("docs/other.md", "x\n").stage()
    assert run(flows.root).returncode == 0


@pytest.mark.parametrize("marker", ["MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD",
                                    "rebase-merge/", "rebase-apply/"])
def test_merge_and_rebase_states_pass(flows, marker):
    flows.write("app/todos.py", "x = 2\n").stage()
    target = flows.root / ".git" / marker.rstrip("/")
    if marker.endswith("/"):
        target.mkdir()
    else:
        target.write_text(flows.git("rev-parse", "HEAD").stdout, encoding="utf-8")
    assert run(flows.root).returncode == 0


def test_malformed_flow_doc_is_skipped_and_others_still_count(flows):
    flows.write("docs/flows/broken.md", "# Broken\n\nno files section\n")
    flows.write("docs/flows/latin.md", "")
    (flows.root / "docs/flows/latin.md").write_bytes(b"## Files\n- `app/x.py` \xe9\xff\n")
    flows.stage().commit()
    flows.write("app/todos.py", "x = 2\n").stage()
    done = run(flows.root)
    assert done.returncode == 1
    assert "skipped docs/flows/broken.md" in done.stderr
    assert "skipped docs/flows/latin.md" in done.stderr


def test_not_a_git_repo_fails_open(tmp_path):
    (tmp_path / ".git").mkdir()  # only so run() has a place for the message file
    (tmp_path / "docs" / "flows").mkdir(parents=True)
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(tmp_path.parent),
           "GIT_DIR": str(tmp_path / "nope")}
    done = run(tmp_path, env=env)
    assert done.returncode == 0 and done.stderr.startswith("docs_check.py:")


def test_missing_message_file_argument_fails_open():
    done = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
    assert done.returncode == 0 and "docs_check.py:" in done.stderr


def install_hook(repo):
    hooks = repo.root / "test-hooks"
    hooks.mkdir()
    hook = hooks / "commit-msg"
    python, script = (p.replace("\\", "/") for p in (sys.executable, str(SCRIPT)))
    hook.write_text(f'#!/bin/sh\nexec "{python}" "{script}" "$1"\n', encoding="utf-8",
                    newline="\n")
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    repo.git("config", "core.hooksPath", "test-hooks")
    repo.write(".gitignore", "test-hooks/\n").stage(".gitignore").commit("Ignore hooks")


def test_real_commit_all_is_blocked_then_passes_with_the_doc(flows):
    install_hook(flows)
    flows.write("app/todos.py", "x = 2\n")
    blocked = flows.git("commit", "-a", "-m", "Change todos", check=False)
    assert blocked.returncode != 0 and "app/todos.py" in blocked.stderr
    flows.write("docs/flows/todos.md", TODOS + "\nupdated\n")
    assert flows.git("commit", "-a", "-m", "Change todos", check=False).returncode == 0


def test_real_pathspec_commit_uses_the_temporary_index(flows):
    install_hook(flows)
    flows.write("app/todos.py", "x = 2\n").write("docs/flows/todos.md", TODOS + "\nupdated\n")
    flows.stage("docs/flows/todos.md")  # staged in the real index, but not in the commit
    blocked = flows.git("commit", "-m", "Change todos", "--", "app/todos.py", check=False)
    assert blocked.returncode != 0 and "app/todos.py" in blocked.stderr
    done = flows.git("commit", "-m", "Change todos", "--", "app/todos.py",
                     "docs/flows/todos.md", check=False)
    assert done.returncode == 0, done.stderr


def test_real_commit_with_trailer_passes(flows):
    install_hook(flows)
    flows.write("app/todos.py", "x = 2\n").stage()
    done = flows.git("commit", "-m", "Rename", "-m", "Docs-checked: refactor only", check=False)
    assert done.returncode == 0, done.stderr


def test_parse_files_reads_only_the_files_section():
    from conftest import _load

    module = _load("docs_check", SCRIPT)
    assert module.parse_files(TODOS) == ["app/todos.py", "app/models/*.py", "app/static/"]
    assert module.parse_files("## Files\n* `a.py`, `b\\c.py`\n") == ["a.py", "b/c.py"]
