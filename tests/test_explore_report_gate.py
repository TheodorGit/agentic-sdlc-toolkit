"""explore_report_gate.py, run as Claude Code runs it: hook JSON piped in as UTF-8 bytes."""

import importlib.util
import io
import json
import subprocess
import sys
import types

import pytest
from conftest import PLUGIN_ROOT
from test_explore_check import Run, coverage, filled

HOOK = PLUGIN_ROOT / "hooks/explore_report_gate.py"
NAME = "explore_report_gate.py:"
BLOCK = "explore.md is blocked until explore_check.py --gate passes"


def gate(file_path, content="", tool="Write", hook=HOOK, raw=None, cwd=None):
    event = {"hook_event_name": "PreToolUse", "tool_name": tool,
             "tool_input": {"file_path": file_path, "content": content}}
    data = raw if raw is not None else json.dumps(event, ensure_ascii=False).encode("utf-8")
    proc = subprocess.run([sys.executable, str(hook)], input=data, capture_output=True,
                          cwd=cwd, timeout=60)
    assert proc.stdout == b""
    return proc.returncode, proc.stderr.decode("utf-8")


@pytest.mark.parametrize("raw", [b"not json", b"[1, 2]", b"", b"\xff\xfe broken"])
def test_row1_malformed_input_fails_open(raw):
    code, err = gate("", raw=raw)
    assert code == 0 and err.startswith(NAME)


@pytest.mark.parametrize("event", [
    {"tool_name": "Edit", "tool_input": {"file_path": "/x/explore-results/r1/explore.md"}},
    {"tool_name": "Write", "tool_input": {}},
    {"tool_name": "Write", "tool_input": {"file_path": 5}},
    {"tool_name": "Write", "tool_input": "x"},
])
def test_row2_not_a_write_with_a_path(event):
    assert gate("", raw=json.dumps(event).encode()) == (0, "")


@pytest.mark.parametrize("path", [
    "/x/notes/explore.md",
    "/x/explore-results/explore.md",
    "/x/explore-results/r1/sub/explore.md",
    "/x/explore-results/r1/explore.md.bak",
    "/x/explore-results/r1/explore.md/../notes.md",
    r"C:\x\explore-results\r1\charters\01-a.json",
])
def test_row3_other_paths_pass_untouched(path):
    assert gate(path) == (0, "")


@pytest.mark.parametrize("path", [
    "/x/explore-results/r1/check.log",
    r"C:\X\Explore-Results\r1\Check.log",
    "explore-results/r1/check.log",
    "/x/explore-results/r1/sub/../check.log",
])
def test_row4_check_log_is_never_written_by_hand(path):
    code, err = gate(path)
    assert code == 2 and "check.log is written only by explore_check.py" in err


@pytest.mark.parametrize("path", [
    "/x/explore-results/r1/scope.json",
    r"C:\X\Explore-Results\r1\Scope.json",
    "/x/explore-results/r1/sub/../scope.json",
])
def test_row4_scope_json_is_never_written_by_hand(path):
    code, err = gate(path)
    assert code == 2 and "scope.json is written only by explore_check.py --scope" in err


def stub_hook(tmp_path, script=None, timeout=None):
    """A copy of the hook beside a stub check script; the hook finds it from its own path."""
    plugin = tmp_path / "plugin"
    (plugin / "hooks").mkdir(parents=True)
    text = HOOK.read_text(encoding="utf-8")
    if timeout is not None:
        assert "TIMEOUT = 20\n" in text
        text = text.replace("TIMEOUT = 20\n", f"TIMEOUT = {timeout}\n")
    (plugin / "hooks" / HOOK.name).write_text(text, encoding="utf-8")
    if script is not None:
        scripts = plugin / "skills" / "explore" / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "explore_check.py").write_text(script, encoding="utf-8")
    return plugin / "hooks" / HOOK.name


def report_path(tmp_path):
    return str(tmp_path / "explore-results" / "r1" / "explore.md")


def test_row5_missing_check_script_fails_open(tmp_path):
    code, err = gate(report_path(tmp_path), hook=stub_hook(tmp_path))
    assert code == 0 and err.startswith(NAME)


def test_row6_a_slow_check_fails_open(tmp_path):
    hook = stub_hook(tmp_path, "import time\ntime.sleep(30)\n", timeout=1)
    code, err = gate(report_path(tmp_path), hook=hook)
    assert code == 0 and err.startswith(NAME) and "timed out" in err


@pytest.mark.parametrize("script, exit_code", [
    ("import sys\nsys.exit(3)\n", "3"),
    ("import sys\nsys.exit(1)\n", "1"),
    ("import sys\nprint('   ')\nsys.exit(1)\n", "1"),
    ("import sys\nprint('x')\nsys.exit(2)\n", "2"),
])
def test_row9_an_unexpected_check_result_fails_open(tmp_path, script, exit_code):
    code, err = gate(report_path(tmp_path), hook=stub_hook(tmp_path, script))
    assert code == 0 and err.startswith(NAME) and f"exit {exit_code}" in err


def test_row7_a_passing_run_lets_the_report_through(tmp_path):
    run = Run(tmp_path).done()
    report = f"# Explore\n\n## Coverage\n\n{coverage(run)}\n"
    assert gate(str(run.path / "explore.md"), report) == (0, "")


def test_row8_problems_block_the_report(tmp_path):
    run = Run(tmp_path).done()
    run.write("charters/02-b.json", {"status": "skipped", "reason": ""})
    code, err = gate(str(run.path / "explore.md"), "# Explore\n")
    assert code == 2 and err.startswith(BLOCK)
    assert "charters/02-b.json: reason: a skipped charter needs a non-empty reason" in err


def test_row8_a_missing_run_folder_blocks(tmp_path):
    folder = r"C:\no-such-explore-x\explore-results\r9"
    code, err = gate(folder + r"\explore.md", "# Explore\n", cwd=tmp_path)
    assert code == 2 and f"{folder}: run folder not found" in err
    assert not list(tmp_path.rglob("check.log"))


def test_row8_caps_the_problem_lines(tmp_path):
    run = Run(tmp_path).list({"charters": [
        {"file": f"f{n:02}.json", "charter": f"C{n}", "source": "s"} for n in range(45)]})
    code, err = gate(str(run.path / "explore.md"), "# Explore\n")
    lines = err.splitlines()
    assert code == 2 and lines[0].startswith(BLOCK)
    assert len([line for line in lines if ": not found;" in line]) == 40
    assert lines[-1] == "... 5 more"


def test_row8_non_ascii_problem_text_round_trips(tmp_path):
    target = "\u05e9\u05dd \U0001F600"
    data = filled()
    data["heuristics"]["H-1"]["items"][0].update(target=target, result="")
    run = Run(tmp_path).done().write("charters/01-a.json", data)
    code, err = gate(str(run.path / "explore.md"), "# Explore\n")
    assert code == 2 and target in err


def test_row10_an_error_in_the_hook_fails_open(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("explore_report_gate", HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def boom(event):
        raise RuntimeError("boom")

    monkeypatch.setattr(module, "decide", boom)
    event = {"tool_name": "Write", "tool_input": {"file_path": "/x/explore-results/r/explore.md"}}
    monkeypatch.setattr(sys, "stdin", types.SimpleNamespace(
        buffer=io.BytesIO(json.dumps(event).encode())))
    assert module.main() == 0
    assert capsys.readouterr().err.startswith(NAME)
