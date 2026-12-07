"""commit_rules.py and lint_on_edit.py, run as Claude Code runs them: JSON piped as UTF-8 bytes."""

import json
import os
import shutil
import subprocess
import sys

import pytest
from conftest import PLUGIN_ROOT, ROOT

COMMIT_RULES = PLUGIN_ROOT / "hooks" / "commit_rules.py"
LINT_ON_EDIT = PLUGIN_ROOT / "hooks" / "lint_on_edit.py"
EM = "\u2014"


def _env(**overrides):
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    env.update(overrides)
    return env


def _run(script, data, env):
    proc = subprocess.run([sys.executable, str(script)], input=data, capture_output=True,
                          env=env, timeout=60)
    return (proc.returncode, proc.stdout.decode("utf-8", errors="replace"),
            proc.stderr.decode("utf-8", errors="replace"))


def run_commit(command, cwd, tool="Bash", raw=None):
    event = {"hook_event_name": "PreToolUse", "session_id": "s", "cwd": str(cwd),
             "tool_name": tool, "tool_input": {"command": command}}
    data = raw if raw is not None else json.dumps(event, ensure_ascii=False).encode("utf-8")
    return _run(COMMIT_RULES, data, _env())


def run_lint(file_path, project, env=None, raw=None):
    event = {"hook_event_name": "PostToolUse", "session_id": "s", "cwd": str(project),
             "tool_name": "Write", "tool_input": {"file_path": str(file_path), "content": ""},
             "tool_response": {"success": True}}
    data = raw if raw is not None else json.dumps(event, ensure_ascii=False).encode("utf-8")
    return _run(LINT_ON_EDIT, data, env if env is not None else _env())


# --- commit_rules.py: the "Cases the tests must cover" table ---------------------------

ALLOWED = [
    "ls -la",
    "git status",
    'git commit -m "Add commit rules hook"',
    'git commit -m "Add hook" -m "Body line."',
    'git commit --message="Add hook"',
    'git commit -am "Add hook"',
    "git commit --fixup HEAD",
    "git commit --amend --no-edit",
    "git commit --no-edit",
    "git commit -C HEAD",
    'grep -rn "git commit" .',
    "echo git commit",
    'git commit-tree HEAD^{tree} -m "x"',
    'git -c user.name=x commit -m "Add hook"',
    'head -n 5 file && git commit -m "Add hook"',
    "git commit -m \"$(cat <<'EOF'\nAdd hook\nEOF\n)\"",
    'git commit -m "Add $(echo x) hook"',
    'git commit -m "Add $(echo\nx) hook"',
    'git commit -m "Run `make` now"',
    'git commit -m "Fix" --trailer "Reviewed-by: Reviewer <reviewer@example.com>"',
    'git commit -m "Fix" -m "Co-Authored-By: Claude <noreply@anthropic.com>"',
    'git commit --author "Author <author@example.com>" -m "Fix"',
    'git commit -m "Fix" -- -n',
]

BLOCKED = [
    'git commit -m "Add hook\nand tests"',
    f'git commit -m "Add hook {EM} with em dash"',
    'git commit --no-verify -m "Fix"',
    'git commit -nm "Fix"',
    f'git -C some/dir commit -m "Bad {EM} subject"',
    f'cd x && git commit -m "Bad {EM} subject"',
    f'git add . ; git commit -m "Bad {EM} subject"',
    f"git commit -m \"$(cat <<'EOF'\nBad {EM} subject\nEOF\n)\"",
    'git commit -m "Add $(echo x) hook\nand tests"',
    'git commit -m "Run `make`\nand tests"',
    f'git commit -m "Fix" --trailer "Reviewed-by: Reviewer {EM} here"',
]

OPENS_EDITOR = [
    "git commit",
    "git commit --amend",
    "git commit -c HEAD",
]


@pytest.mark.parametrize("command", ALLOWED)
def test_commit_allowed(tmp_path, command):
    # Empty stderr proves the command was parsed, not let through by fail-open.
    assert run_commit(command, tmp_path) == (0, "", "")


@pytest.mark.parametrize("command", BLOCKED)
def test_commit_blocked(tmp_path, command):
    code, out, err = run_commit(command, tmp_path)
    assert code == 2
    assert err.strip()
    assert "use -m" not in err  # the message was parsed; not mistaken for a missing one
    assert out == ""  # exit 2 or decision JSON, never both


@pytest.mark.parametrize("command", OPENS_EDITOR)
def test_commit_that_opens_an_editor_says_use_m(tmp_path, command):
    code, out, err = run_commit(command, tmp_path)
    assert code == 2
    assert "use -m" in err
    assert out == ""


def test_commit_file_clean(repo):
    repo.write("msg.txt", "Add commit rules hook\n\nBody line.\n")
    assert run_commit("git commit -F msg.txt", repo.root) == (0, "", "")


def test_commit_file_with_em_dash(repo):
    repo.write("msg.txt", f"Add hook {EM} with em dash\n")
    code, out, err = run_commit("git commit -F msg.txt", repo.root)
    assert code == 2 and err.strip() and out == ""


@pytest.mark.parametrize("text, expected", [
    ("Add commit rules hook\n", 0),
    (f"Bad {EM} subject\n", 2),
])
def test_commit_file_is_read_relative_to_dash_c_dir(repo, text, expected):
    repo.write("sub/msg.txt", text)
    code, _, _ = run_commit("git -C sub commit -F msg.txt", repo.root)
    assert code == expected


def test_commit_file_from_heredoc(tmp_path):
    command = "git commit -F - <<'EOF'\nAdd commit rules hook\n\nBody line.\nEOF\n"
    assert run_commit(command, tmp_path) == (0, "", "")


def test_commit_heredoc_with_em_dash_is_blocked(tmp_path):
    command = f"git commit -F - <<'EOF'\nBad {EM} subject\nEOF\n"
    code, _, err = run_commit(command, tmp_path)
    assert code == 2 and err.strip()


def test_commit_powershell_here_string(tmp_path):
    command = "git commit -m @'\nAdd hook\n'@"
    assert run_commit(command, tmp_path, tool="PowerShell") == (0, "", "")


def test_commit_powershell_here_string_with_em_dash_is_blocked(tmp_path):
    command = "git commit -m @'\nBad " + EM + " subject\n'@"
    code, out, err = run_commit(command, tmp_path, tool="PowerShell")
    assert code == 2 and err.strip() and out == ""


def test_commit_powershell_backtick_escape(tmp_path):
    command = 'git commit -m "Add `"quoted`" hook"'
    assert run_commit(command, tmp_path, tool="PowerShell") == (0, "", "")


def test_commit_unbalanced_quote_fails_open_with_a_note(tmp_path):
    code, out, err = run_commit('git commit -m "unbalanced', tmp_path)
    assert code == 0 and out == ""
    assert err.startswith("commit_rules.py:")


@pytest.mark.parametrize("raw", [b"not json", b"[1, 2]", b"", b"\xff\xfe broken"])
def test_commit_malformed_input_fails_open_with_a_note(tmp_path, raw):
    code, out, err = run_commit("", tmp_path, raw=raw)
    assert code == 0 and out == ""
    assert err.startswith("commit_rules.py:")


# --- lint_on_edit.py: the case table ---------------------------------------------------

def _ruff_available():
    return bool(shutil.which("ruff") or (ROOT / ".venv" / "Scripts" / "ruff.exe").exists()
                or (ROOT / ".venv" / "bin" / "ruff").exists())


needs_ruff = pytest.mark.skipif(not _ruff_available(), reason="ruff not installed")


def test_lint_ignores_non_python_files(tmp_path):
    path = tmp_path / "notes.md"
    path.write_text("import os\n", encoding="utf-8")
    code, out, err = run_lint(path, tmp_path, env=_env(CLAUDE_PROJECT_DIR=str(ROOT)))
    assert (code, out, err) == (0, "", "")


def test_lint_without_ruff_is_quiet(tmp_path):
    path = tmp_path / "bad.py"
    path.write_text("import os\n", encoding="utf-8")
    env = _env(PATH="", CLAUDE_PROJECT_DIR=str(tmp_path))  # tmp_path has no .venv
    code, out, err = run_lint(path, tmp_path, env=env)
    assert (code, out, err) == (0, "", "")


def test_lint_missing_file_is_quiet(tmp_path):
    code, out, err = run_lint(tmp_path / "gone.py", tmp_path,
                            env=_env(CLAUDE_PROJECT_DIR=str(ROOT)))
    assert (code, out, err) == (0, "", "")


def _ruff_env(project):
    """An env where ruff is on PATH, so a temp project without a .venv still finds it."""
    ruff = shutil.which("ruff") or next(
        str(p) for p in (ROOT / ".venv" / "Scripts" / "ruff.exe", ROOT / ".venv" / "bin" / "ruff")
        if p.exists())
    return _env(CLAUDE_PROJECT_DIR=str(project),
                PATH=os.path.dirname(ruff) + os.pathsep + os.environ.get("PATH", ""))


@pytest.fixture
def project(tmp_path):
    (tmp_path / "proj").mkdir()
    (tmp_path / "outside").mkdir()
    return tmp_path / "proj"


@needs_ruff
def test_lint_clean_file(project):
    path = project / "clean.py"
    path.write_text("VALUE = 1\n", encoding="utf-8")
    code, out, err = run_lint(path, project, env=_ruff_env(project))
    assert (code, out, err) == (0, "", "")


@needs_ruff
def test_lint_unused_import_blocks_with_f401(project):
    path = project / "bad.py"
    path.write_text("import os\n", encoding="utf-8")
    code, out, _ = run_lint(path, project, env=_ruff_env(project))
    assert code == 0
    decision = json.loads(out)
    assert decision["decision"] == "block"
    assert decision["reason"].startswith("ruff found problems in ")
    assert "F401" in decision["reason"]


@needs_ruff
def test_lint_relative_path_inside_the_project_blocks(project):
    (project / "bad.py").write_text("import os\n", encoding="utf-8")
    code, out, _ = run_lint("bad.py", project, env=_ruff_env(project))
    assert code == 0 and "F401" in json.loads(out)["reason"]


@needs_ruff
def test_lint_file_outside_the_project_is_quiet(project):
    path = project.parent / "outside" / "bad.py"
    path.write_text("import os\n", encoding="utf-8")
    assert run_lint(path, project, env=_ruff_env(project)) == (0, "", "")


@needs_ruff
def test_lint_path_leaving_the_project_through_dotdot_is_quiet(project):
    (project.parent / "outside" / "bad.py").write_text("import os\n", encoding="utf-8")
    path = project / ".." / "outside" / "bad.py"
    assert run_lint(path, project, env=_ruff_env(project)) == (0, "", "")


@needs_ruff
def test_lint_sibling_folder_whose_name_starts_with_the_project_name_is_quiet(project):
    sibling = project.parent / (project.name + "2")
    sibling.mkdir()
    (sibling / "bad.py").write_text("import os\n", encoding="utf-8")
    assert run_lint(sibling / "bad.py", project, env=_ruff_env(project)) == (0, "", "")


@needs_ruff
@pytest.mark.skipif(not os.path.exists(str(ROOT).swapcase()), reason="case-sensitive paths")
def test_lint_project_dir_given_in_another_case_still_blocks_inside_the_project(project):
    (project / "bad.py").write_text("import os\n", encoding="utf-8")
    env = _ruff_env(project)
    env["CLAUDE_PROJECT_DIR"] = str(project).swapcase()
    code, out, _ = run_lint(project / "bad.py", project, env=env)
    assert code == 0 and "F401" in json.loads(out)["reason"]


@needs_ruff
def test_lint_file_inside_cwd_blocks_when_project_dir_is_unset(project):
    (project / "bad.py").write_text("import os\n", encoding="utf-8")
    env = _ruff_env(project)
    del env["CLAUDE_PROJECT_DIR"]
    code, out, _ = run_lint(project / "bad.py", project, env=env)
    assert code == 0 and "F401" in json.loads(out)["reason"]


@pytest.mark.parametrize("raw", [b"not json", b"[1, 2]", b"", b"\xff\xfe broken"])
def test_lint_malformed_input_fails_open_with_a_note(tmp_path, raw):
    code, out, err = run_lint("", tmp_path, raw=raw)
    assert code == 0 and out == ""
    assert err.startswith("lint_on_edit.py:")
