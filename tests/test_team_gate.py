"""team_gate.py, run as Claude Code runs it: hook JSON piped in as UTF-8 bytes."""

import json
import os
import subprocess
import sys

import pytest
from conftest import PLUGIN_ROOT

GATE = PLUGIN_ROOT / "hooks" / "team_gate.py"
GOOD = "Task: {subject}\nCommand: pytest -q\nExit code: 0\nOutput:\n12 passed in 0.4s\n"


def run_gate(project, task_id="7", subject="Write hooks", opt_in=True, raw=None):
    env = {k: v for k, v in os.environ.items()
           if k not in ("AGENTIC_SDLC_TEAM_GATE", "CLAUDE_PROJECT_DIR")}
    if opt_in:
        env["AGENTIC_SDLC_TEAM_GATE"] = "1"
    event = {"hook_event_name": "TaskCompleted", "session_id": "s", "cwd": str(project),
             "task_id": task_id, "task_subject": subject}
    data = raw if raw is not None else json.dumps(event, ensure_ascii=False).encode("utf-8")
    proc = subprocess.run([sys.executable, str(GATE)], input=data, capture_output=True,
                          env=env, timeout=30)
    return proc.returncode, proc.stderr.decode("utf-8", errors="replace")


def evidence(project, task_id, text):
    path = project / "docs" / "agent-team-run" / "evidence" / f"task-{task_id}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def test_does_nothing_without_opt_in(tmp_path):
    assert run_gate(tmp_path, opt_in=False) == (0, "")


def test_blocks_when_evidence_file_is_missing(tmp_path):
    code, err = run_gate(tmp_path)
    assert code == 2
    assert "docs/agent-team-run/evidence/task-7.md" in err
    assert "Exit code: 0" in err  # the required format is shown


def test_passes_with_complete_evidence(tmp_path):
    evidence(tmp_path, "7", GOOD.format(subject="Write hooks"))
    assert run_gate(tmp_path) == (0, "")


def test_blocks_when_subject_does_not_match(tmp_path):
    evidence(tmp_path, "7", GOOD.format(subject="gate-probe"))  # leftover file, reused id
    code, err = run_gate(tmp_path)
    assert code == 2 and "must be exactly 'Write hooks'" in err


@pytest.mark.parametrize("drop, message", [
    ("Command: pytest -q\n", "no 'Command:' line"),
    ("Exit code: 0\n", "no 'Exit code: 0' line"),
    ("Task: Write hooks\n", "no 'Task: Write hooks' line"),
])
def test_blocks_when_a_line_is_missing(tmp_path, drop, message):
    evidence(tmp_path, "7", GOOD.format(subject="Write hooks").replace(drop, ""))
    code, err = run_gate(tmp_path)
    assert code == 2 and message in err


def test_blocks_on_a_failing_exit_code(tmp_path):
    text = GOOD.format(subject="Write hooks").replace("Exit code: 0", "Exit code: 1")
    evidence(tmp_path, "7", text)
    code, err = run_gate(tmp_path)
    assert code == 2 and "no 'Exit code: 0' line" in err


def test_blocks_on_empty_output(tmp_path):
    text = GOOD.format(subject="Write hooks").replace("12 passed in 0.4s\n", "\n   \n")
    evidence(tmp_path, "7", text)
    code, err = run_gate(tmp_path)
    assert code == 2 and "'Output:' block is empty" in err


@pytest.mark.parametrize("task_id", ["../../etc", "a b", "", "x/y"])
def test_blocks_unsafe_task_ids(tmp_path, task_id):
    code, err = run_gate(tmp_path, task_id=task_id)
    assert code == 2 and "cannot be used in an evidence file name" in err


def test_project_dir_env_wins_over_cwd(tmp_path):
    project, elsewhere = tmp_path / "project", tmp_path / "elsewhere"
    elsewhere.mkdir()
    evidence(project, "7", GOOD.format(subject="Write hooks"))
    env = {**os.environ, "AGENTIC_SDLC_TEAM_GATE": "1", "CLAUDE_PROJECT_DIR": str(project)}
    event = {"task_id": "7", "task_subject": "Write hooks", "cwd": str(elsewhere)}
    proc = subprocess.run([sys.executable, str(GATE)], input=json.dumps(event).encode(),
                          capture_output=True, env=env, timeout=30)
    assert proc.returncode == 0


@pytest.mark.parametrize("raw", [b"not json", b"[1, 2]", b"", b"\xff\xfe broken"])
def test_malformed_input_fails_open_with_a_note(tmp_path, raw):
    code, err = run_gate(tmp_path, raw=raw)
    assert code == 0 and err.startswith("team_gate.py:")


def test_non_ascii_subject_round_trips(tmp_path):
    subject = "Check caf\u00e9 hook \u2014 na\u00efve test"
    evidence(tmp_path, "9", GOOD.format(subject=subject))
    assert run_gate(tmp_path, task_id="9", subject=subject) == (0, "")
    code, err = run_gate(tmp_path, task_id="10", subject=subject)
    assert code == 2 and subject in err
