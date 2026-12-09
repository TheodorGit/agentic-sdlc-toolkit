"""plan_approval.py, run as Claude Code runs it: hook JSON piped in as UTF-8 bytes."""

import importlib.util
import io
import json
import os
import subprocess
import sys
import types

import pytest
from conftest import PLUGIN_ROOT

HOOK = PLUGIN_ROOT / "hooks/plan_approval.py"
NAME = "plan_approval.py:"
SESSION = "session-1"
PLAN_REL = "docs/plans/rating.md"
PLAN = """# Plan: rating

## Acceptance criteria

- AC-1: the card shows the average rating.

## Coverage

| Item | Change | Test |
|---|---|---|
| AC-1 | `app.py` | `tests/test_app.py` |
"""


@pytest.fixture
def dirs(tmp_path):
    """A repo with a plan that passes plan_check.py, the hook's temp folder, and a folder
    outside both."""
    made = {name: tmp_path / name for name in ("repo", "tmp", "outside", "data")}
    for folder in made.values():
        folder.mkdir()
    plan = made["repo"] / PLAN_REL
    plan.parent.mkdir(parents=True)
    plan.write_bytes(PLAN.encode("utf-8"))
    return types.SimpleNamespace(**made, plan=plan)


def run(dirs, event=None, raw=None, root="set", plugin_data=None):
    env = {k: v for k, v in os.environ.items()
           if k not in ("CLAUDE_PROJECT_DIR", "CLAUDE_PLUGIN_DATA")}
    env.update(TMPDIR=str(dirs.tmp), TEMP=str(dirs.tmp), TMP=str(dirs.tmp))
    if root == "set":
        env["CLAUDE_PROJECT_DIR"] = str(dirs.repo)
    if plugin_data is not None:
        env["CLAUDE_PLUGIN_DATA"] = str(plugin_data)
    data = raw if raw is not None else json.dumps(event, ensure_ascii=False).encode("utf-8")
    proc = subprocess.run([sys.executable, str(HOOK)], input=data, capture_output=True, env=env,
                          timeout=60)
    return proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8")


def expand(dirs, args=PLAN_REL, command="agentic-sdlc:build-change", session=SESSION, **kw):
    event = {"hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
             "command_name": command, "command_args": args, "command_source": "plugin",
             "prompt": f"/{command} {args}", "cwd": str(dirs.repo)}
    if session is not None:
        event["session_id"] = session
    return run(dirs, event, **kw)


def write(dirs, path, tool="Write", session=SESSION, cwd=None, **kw):
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    event = {"hook_event_name": "PreToolUse", "tool_name": tool,
             "tool_input": {key: str(path)}, "cwd": str(cwd or dirs.repo)}
    if session is not None:
        event["session_id"] = session
    code, out, err = run(dirs, event, **kw)
    assert out == ""
    return code, err


def record(dirs, session=SESSION):
    return dirs.tmp / "agentic-sdlc-plan-approvals" / f"{session}.json"


# Approval (UserPromptExpansion)

def test_a_passing_plan_is_recorded_and_announced(dirs):
    code, out, err = expand(dirs)
    assert (code, err) == (0, "")
    assert out.startswith(NAME) and PLAN_REL in out
    saved = json.loads(record(dirs).read_text(encoding="utf-8"))
    assert saved["plan"] == PLAN_REL and len(saved["sha256"]) == 64


@pytest.mark.parametrize("args", [f"`{PLAN_REL}`", f'"{PLAN_REL}"', PLAN_REL.replace("/", "\\")])
def test_quoted_and_backslash_paths_are_the_same_plan(dirs, args):
    assert expand(dirs, args=args)[0] == 0
    assert record(dirs).is_file()


def test_an_absolute_path_is_the_same_plan(dirs):
    assert expand(dirs, args=str(dirs.plan))[0] == 0
    assert write(dirs, dirs.repo / "src/app.py") == (0, "")


@pytest.mark.parametrize("args", ["", f"{PLAN_REL} {PLAN_REL}", "docs/plans/missing.md",
                                  "src/plan.md", "docs/plans/../src/plan.md"])
def test_a_bad_argument_blocks_the_command(dirs, args):
    (dirs.repo / "src").mkdir()
    (dirs.repo / "src/plan.md").write_text(PLAN, encoding="utf-8")
    code, out, err = expand(dirs, args=args)
    assert code == 2 and out == "" and err.strip()
    assert not record(dirs).exists()


def test_a_plan_outside_the_repo_blocks_the_command(dirs):
    other = dirs.outside / "docs/plans/rating.md"
    other.parent.mkdir(parents=True)
    other.write_text(PLAN, encoding="utf-8")
    assert expand(dirs, args=str(other))[0] == 2
    assert not record(dirs).exists()


def test_a_plan_that_fails_plan_check_blocks_with_its_lines(dirs):
    dirs.plan.write_text(PLAN.replace("| AC-1 | `app.py` | `tests/test_app.py` |\n", ""),
                         encoding="utf-8")
    code, out, err = expand(dirs)
    assert code == 2 and out == ""
    assert "plan_check.py" in err and "## Coverage: no row for AC-1" in err
    assert not record(dirs).exists()


def test_other_commands_are_ignored(dirs):
    assert expand(dirs, command="agentic-sdlc:plan-change") == (0, "", "")
    assert not record(dirs).exists()


def test_the_short_command_name_also_approves(dirs):
    assert expand(dirs, command="build-change")[0] == 0


def test_the_record_ignores_plugin_data(dirs):
    assert expand(dirs, plugin_data=dirs.data)[0] == 0
    assert write(dirs, dirs.repo / "src/app.py") == (0, "")
    assert not any(dirs.data.iterdir())


def test_the_gate_with_plugin_data_set_finds_a_record_made_without_it(dirs):
    assert expand(dirs)[0] == 0
    assert write(dirs, dirs.repo / "src/app.py", plugin_data=dirs.data) == (0, "")


# The gate (PreToolUse)

def test_before_approval_only_plans_are_written(dirs):
    assert write(dirs, dirs.repo / "docs/plans/other.md") == (0, "")
    code, err = write(dirs, dirs.repo / "src/app.py")
    assert code == 2 and "no plan approved in this session" in err
    assert "as its own message" in err


def test_no_approval_reason_names_both_planning_skills(dirs):
    code, err = write(dirs, dirs.repo / "src/app.py")
    assert code == 2
    assert "/agentic-sdlc:plan-change or /agentic-sdlc:small-change" in err


@pytest.mark.parametrize("rel,tool", [("src/app.py", "Write"), ("tests/test_x.py", "Edit"),
                                      ("src/x.ipynb", "NotebookEdit")])
def test_after_approval_the_repo_is_open(dirs, rel, tool):
    expand(dirs)
    assert write(dirs, dirs.repo / rel, tool=tool) == (0, "")


def test_a_changed_plan_closes_the_gate(dirs):
    expand(dirs)
    dirs.plan.write_text(PLAN.replace("average", "mean"), encoding="utf-8")
    code, err = write(dirs, dirs.repo / "src/app.py")
    assert code == 2 and "changed after it was approved" in err and PLAN_REL in err


def test_a_deleted_plan_closes_the_gate(dirs):
    expand(dirs)
    dirs.plan.unlink()
    code, err = write(dirs, dirs.repo / "src/app.py")
    assert code == 2 and "is gone" in err


def test_line_endings_alone_do_not_change_the_plan(dirs):
    expand(dirs)
    dirs.plan.write_bytes(PLAN.replace("\n", "\r\n").encode("utf-8"))
    assert write(dirs, dirs.repo / "src/app.py") == (0, "")


def test_one_session_never_unlocks_another(dirs):
    expand(dirs)
    assert write(dirs, dirs.repo / "src/app.py", session="session-2")[0] == 2


def test_files_outside_the_repo_are_allowed(dirs):
    assert write(dirs, dirs.outside / "notes.md") == (0, "")


def test_the_approvals_folder_is_blocked(dirs):
    code, err = write(dirs, record(dirs))
    assert code == 2 and "plan_approval.py" in err


def test_other_tools_pass(dirs):
    assert write(dirs, dirs.repo / "src/app.py", tool="Read") == (0, "")


# Root and paths

def test_backslash_path(dirs):
    bs = chr(92)
    base = str(dirs.repo).replace("/", bs)
    assert write(dirs, base + bs + "src" + bs + "app.py")[0] == 2
    assert write(dirs, base + bs + "docs" + bs + "plans" + bs + "x.md") == (0, "")


@pytest.mark.skipif(os.name != "nt", reason="drive letters are a Windows form")
@pytest.mark.parametrize("flip", [str.upper, str.lower])
def test_drive_letter_case(dirs, flip):
    path = str(dirs.repo / "docs/plans/x.md")
    assert write(dirs, flip(path[0]) + path[1:]) == (0, "")
    path = str(dirs.repo / "src/app.py")
    assert write(dirs, flip(path[0]) + path[1:])[0] == 2


def test_dot_dot_is_collapsed(dirs):
    assert write(dirs, dirs.repo / "docs/plans/../../src/app.py")[0] == 2


def test_a_relative_notebook_path_is_resolved_against_the_root(dirs):
    assert write(dirs, "docs/plans/x.ipynb", tool="NotebookEdit") == (0, "")
    assert write(dirs, "src/x.ipynb", tool="NotebookEdit")[0] == 2


def test_cwd_is_the_root_when_project_dir_is_unset(dirs):
    assert expand(dirs, root=None)[0] == 0
    assert write(dirs, dirs.repo / "src/app.py", root=None) == (0, "")


def test_project_dir_wins_over_cwd(dirs):
    cwd = dirs.repo / "src"
    cwd.mkdir()
    assert write(dirs, dirs.repo / "src/app.py", cwd=cwd)[0] == 2
    assert write(dirs, dirs.repo / "docs/plans/x.md", cwd=cwd) == (0, "")


# Fail open

@pytest.mark.parametrize("raw", [b"not json", b"[1, 2]", b"", b"\xff\xfe broken"])
def test_malformed_input_fails_open(dirs, raw):
    code, out, err = run(dirs, raw=raw)
    assert (code, out) == (0, "") and err.startswith(NAME)


@pytest.mark.parametrize("event", [
    {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": "x"},
    {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {}},
    {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {"file_path": 5}},
])
def test_unusable_tool_input_fails_open(dirs, event):
    event["session_id"] = SESSION
    code, out, err = run(dirs, event)
    assert (code, out) == (0, "") and err.startswith(NAME)


@pytest.mark.parametrize("session", [None, "../x", ""])
def test_an_unusable_session_fails_open_on_both_events(dirs, session):
    code, out, err = expand(dirs, session=session)
    assert (code, out) == (0, "") and err.startswith(NAME)
    code, err = write(dirs, dirs.repo / "src/app.py", session=session)
    assert code == 0 and err.startswith(NAME)
    assert not (dirs.tmp / "agentic-sdlc-plan-approvals").exists()


def test_an_error_in_the_hook_fails_open(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("plan_approval", HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def boom(event):
        raise RuntimeError("boom")

    monkeypatch.setattr(module, "decide", boom)
    event = {"hook_event_name": "PreToolUse", "tool_name": "Write",
             "tool_input": {"file_path": "/x/src/app.py"}, "session_id": SESSION}
    monkeypatch.setattr(sys, "stdin", types.SimpleNamespace(
        buffer=io.BytesIO(json.dumps(event).encode())))
    assert module.main() == 0
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err.startswith(NAME)
