"""qa_report_gate.py, run as Claude Code runs it: hook JSON piped in as UTF-8 bytes."""

import importlib.util
import io
import json
import os
import subprocess
import sys
import types

import pytest
from conftest import PLUGIN_ROOT
from test_qa_check import PLAN, report

HOOK = PLUGIN_ROOT / "hooks/qa_report_gate.py"
NAME = "qa_report_gate.py:"
BLOCK = "qa.md is blocked until qa_check.py passes"


def _project(path):
    (path / "docs/plans").mkdir(parents=True)
    (path / "docs/plans/p.md").write_text(PLAN, encoding="utf-8")
    (path / "tests").mkdir()
    (path / "tests/test_api.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    return path


@pytest.fixture
def root(tmp_path):
    """A git repo, so a passing report's work tree can be recorded."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return _project(tmp_path)


def gate(root, path, content="", tool="Write", raw=None, cwd=None, project=True):
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    if project:
        env["CLAUDE_PROJECT_DIR"] = str(root)
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    event = {"hook_event_name": "PreToolUse", "tool_name": tool, "cwd": str(cwd or root),
             "tool_input": {key: str(path), "content": content}}
    data = raw if raw is not None else json.dumps(event, ensure_ascii=False).encode("utf-8")
    proc = subprocess.run([sys.executable, str(HOOK)], input=data, capture_output=True, env=env,
                          timeout=60)
    assert proc.stdout == b""
    return proc.returncode, proc.stderr.decode("utf-8")


def test_a_failing_report_is_blocked_with_the_check_lines(root):
    code, err = gate(root, root / "qa-results/r1/qa.md", report(verdict="not ready"))
    assert code == 2 and err.startswith(BLOCK)
    assert "Verdict: 'not ready' should be 'ready'" in err


def test_a_passing_report_is_allowed(root):
    assert gate(root, root / "qa-results/r1/qa.md", report()) == (0, "")


def test_a_passing_report_records_the_work_tree(root):
    assert gate(root, root / "qa-results/r1/qa.md", report()) == (0, "")
    tree = json.loads((root / "qa-results/r1/tree.json").read_text(encoding="utf-8"))
    assert "tests/test_api.py" in tree["files"]


def test_a_failed_recording_still_allows_the_report(tmp_path):
    root = _project(tmp_path)  # not a git repo, so the record step fails
    code, err = gate(root, root / "qa-results/r1/qa.md", report())
    assert code == 0 and err.startswith(NAME) and "work tree not recorded" in err


@pytest.mark.parametrize("tool", ["Edit", "NotebookEdit"])
def test_edits_of_the_report_are_blocked(root, tool):
    code, err = gate(root, root / "qa-results/r1/qa.md", tool=tool)
    assert code == 2 and "write the whole qa.md with Write" in err


def test_a_backslash_path_is_gated_the_same(root):
    bs = chr(92)
    path = str(root).replace("/", bs) + bs + "qa-results" + bs + "r1" + bs + "qa.md"
    assert gate(root, path, report()) == (0, "")
    assert gate(root, path, report(verdict="not ready"))[0] == 2


def test_the_check_finds_the_plan_from_the_root_when_cwd_is_a_subfolder(root):
    assert gate(root, root / "qa-results/r1/qa.md", report(), cwd=root / "tests") == (0, "")


def test_cwd_is_the_root_when_project_dir_is_unset(root):
    assert gate(root, root / "qa-results/r1/qa.md", report(), project=False) == (0, "")


@pytest.mark.parametrize("rel", [
    "src/app.py", "qa-results/r1/notes.md", "qa-results/qa.md", "qa-results/r1/sub/qa.md",
    "qa-results/r1/qa.md.bak", "docs/qa.md",
])
def test_other_paths_pass_untouched(root, rel):
    assert gate(root, root / rel, "not a report") == (0, "")
    assert gate(root, root / rel, tool="Edit") == (0, "")


def test_other_tools_pass(root):
    event = {"tool_name": "Read", "tool_input": {"file_path": str(root / "qa-results/r1/qa.md")}}
    assert gate(root, "", raw=json.dumps(event).encode()) == (0, "")


@pytest.mark.parametrize("raw", [b"not json", b"[1, 2]", b"", b"\xff\xfe broken"])
def test_malformed_input_fails_open(root, raw):
    code, err = gate(root, "", raw=raw)
    assert code == 0 and err.startswith(NAME)


def test_a_missing_check_script_fails_open(root, tmp_path):
    plugin = tmp_path / "plugin" / "hooks"
    plugin.mkdir(parents=True)
    (plugin / HOOK.name).write_text(HOOK.read_text(encoding="utf-8"), encoding="utf-8")
    event = {"tool_name": "Write", "cwd": str(root),
             "tool_input": {"file_path": str(root / "qa-results/r1/qa.md"), "content": "x"}}
    proc = subprocess.run([sys.executable, str(plugin / HOOK.name)],
                          input=json.dumps(event).encode(), capture_output=True, timeout=60)
    assert proc.returncode == 0 and proc.stderr.decode().startswith(NAME)


def test_an_error_in_the_hook_fails_open(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("qa_report_gate", HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def boom(event):
        raise RuntimeError("boom")

    monkeypatch.setattr(module, "decide", boom)
    event = {"tool_name": "Write", "tool_input": {"file_path": "/x/qa-results/r/qa.md"}}
    monkeypatch.setattr(sys, "stdin", types.SimpleNamespace(
        buffer=io.BytesIO(json.dumps(event).encode())))
    assert module.main() == 0
    assert capsys.readouterr().err.startswith(NAME)
