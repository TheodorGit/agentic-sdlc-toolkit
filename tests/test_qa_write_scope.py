"""qa_write_scope.py, run as Claude Code runs it: hook JSON piped in as UTF-8 bytes."""

import importlib.util
import io
import json
import os
import subprocess
import sys
import types

import pytest
from conftest import PLUGIN_ROOT

HOOK = PLUGIN_ROOT / "hooks/qa_write_scope.py"
NAME = "qa_write_scope.py:"


@pytest.fixture
def dirs(tmp_path):
    """A repo, a separate temp folder for the hook, a scratchpad and a folder outside both."""
    made = {name: tmp_path / name for name in ("repo", "tmp", "scratch", "outside")}
    for folder in made.values():
        folder.mkdir()
    return types.SimpleNamespace(**made)


def run_hook(dirs, path, tool="Write", root="set", cwd=None, scratch=True, raw=None, event=None):
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    env.update(TMPDIR=str(dirs.tmp), TEMP=str(dirs.tmp), TMP=str(dirs.tmp))
    if root == "set":
        env["CLAUDE_PROJECT_DIR"] = str(dirs.repo)
    elif root is not None:
        env["CLAUDE_PROJECT_DIR"] = str(root)
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    body = event or {"hook_event_name": "PreToolUse", "tool_name": tool,
                     "tool_input": {key: str(path)},
                     "cwd": str(cwd if cwd is not None else dirs.repo)}
    if scratch and not event:
        body["scratchpad_dir"] = str(dirs.scratch)
    data = raw if raw is not None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    proc = subprocess.run([sys.executable, str(HOOK)], input=data, capture_output=True, env=env,
                          timeout=60)
    assert proc.stdout == b""
    return proc.returncode, proc.stderr.decode("utf-8")


@pytest.mark.parametrize("rel", [
    "tests/test_x.py", "web/login.spec.ts", "tests/conftest.py", "tests/fixtures/plan.md",
    "qa-results/r/notes.md", "qa-results/r/qa.md", "explore-results/r/charters.json",
])
def test_allowed_inside_the_repo(dirs, rel):
    assert run_hook(dirs, dirs.repo / rel) == (0, "")


def test_notebook_edit_of_a_test_is_allowed(dirs):
    assert run_hook(dirs, dirs.repo / "tests/x.ipynb", tool="NotebookEdit") == (0, "")


def test_temp_and_scratchpad_are_allowed(dirs):
    assert run_hook(dirs, dirs.tmp / "work/triage.md") == (0, "")
    assert run_hook(dirs, dirs.scratch / "notes.txt") == (0, "")


def test_a_repo_under_a_dot_folder_still_allows_its_tests(dirs, tmp_path):
    root = tmp_path / ".work" / "repo"
    root.mkdir(parents=True)
    assert run_hook(dirs, root / "tests/test_x.py", root=root, cwd=root) == (0, "")


@pytest.mark.parametrize("rel", [
    "src/app.py", "conftest.py", "tests/../src/app.py", ".github/workflows/test_ci.yml",
    ".claude/test_settings.json", "tests/.hidden/test_x.py",
])
def test_blocked_inside_the_repo(dirs, rel):
    code, err = run_hook(dirs, dirs.repo / rel)
    assert code == 2 and err.strip()


def test_blocked_notebook_edit_of_app_code(dirs):
    code, err = run_hook(dirs, dirs.repo / "src/x.ipynb", tool="NotebookEdit")
    assert code == 2 and err.strip()


def test_a_test_file_outside_the_repo_is_blocked(dirs):
    code, err = run_hook(dirs, dirs.outside / "test_x.py")
    assert code == 2 and "outside" in err


def test_the_scratchpad_is_not_allowed_when_the_input_has_none(dirs):
    code, _ = run_hook(dirs, dirs.scratch / "notes.txt", scratch=False)
    assert code == 2


def test_backslash_path(dirs):
    bs = chr(92)
    base = str(dirs.repo).replace("/", bs)
    assert run_hook(dirs, base + bs + "src" + bs + "app.py")[0] == 2
    assert run_hook(dirs, base + bs + "tests" + bs + "test_x.py") == (0, "")


@pytest.mark.skipif(os.name != "nt", reason="drive letters are a Windows form")
@pytest.mark.parametrize("flip", [str.upper, str.lower])
def test_drive_letter_case(dirs, flip):
    path = str(dirs.repo / "tests/test_x.py")
    assert run_hook(dirs, flip(path[0]) + path[1:]) == (0, "")
    path = str(dirs.repo / "src/app.py")
    assert run_hook(dirs, flip(path[0]) + path[1:])[0] == 2


def test_a_parent_folder_named_test_does_not_make_app_code_a_test(dirs, tmp_path):
    root = tmp_path / "test" / "repo"
    root.mkdir(parents=True)
    assert run_hook(dirs, root / "src/app.py", root=root, cwd=root)[0] == 2


def test_project_dir_wins_over_cwd(dirs):
    cwd = dirs.repo / "tests"
    cwd.mkdir()
    assert run_hook(dirs, dirs.repo / "tests/helpers.py", cwd=cwd) == (0, "")
    assert run_hook(dirs, dirs.repo / "src/app.py", cwd=cwd)[0] == 2


def test_cwd_is_the_root_when_project_dir_is_unset(dirs):
    assert run_hook(dirs, dirs.repo / "tests/test_x.py", root=None) == (0, "")
    assert run_hook(dirs, dirs.repo / "src/app.py", root=None)[0] == 2


def test_a_repo_under_the_temp_folder_or_scratchpad_still_blocks_app_code(dirs):
    for parent in (dirs.tmp, dirs.scratch):
        root = parent / "repo2"
        root.mkdir()
        assert run_hook(dirs, root / "src/app.py", root=root, cwd=root)[0] == 2
        assert run_hook(dirs, root / "tests/test_x.py", root=root, cwd=root) == (0, "")


@pytest.mark.parametrize("raw", [b"not json", b"[1, 2]", b"", b"\xff\xfe broken"])
def test_malformed_input_fails_open(dirs, raw):
    code, err = run_hook(dirs, "", raw=raw)
    assert code == 0 and err.startswith(NAME)


@pytest.mark.parametrize("event", [
    {"tool_name": "Write", "tool_input": "x"},
    {"tool_name": "Write", "tool_input": {}},
    {"tool_name": "Write", "tool_input": {"file_path": 5}},
])
def test_unusable_tool_input_fails_open(dirs, event):
    code, err = run_hook(dirs, "", event=event)
    assert code == 0 and err.startswith(NAME)


def test_other_tools_pass(dirs):
    assert run_hook(dirs, dirs.repo / "src/app.py", tool="Read") == (0, "")


def test_an_error_in_the_hook_fails_open(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("qa_write_scope", HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def boom(event):
        raise RuntimeError("boom")

    monkeypatch.setattr(module, "decide", boom)
    event = {"tool_name": "Write", "tool_input": {"file_path": "/x/src/app.py"}}
    monkeypatch.setattr(sys, "stdin", types.SimpleNamespace(
        buffer=io.BytesIO(json.dumps(event).encode())))
    assert module.main() == 0
    assert capsys.readouterr().err.startswith(NAME)
