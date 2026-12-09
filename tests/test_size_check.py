"""small-change's size_check.py, run in throwaway git repos as the skill runs it."""

import os
import subprocess
import sys

import pytest
from conftest import PLUGIN_ROOT, RepoBuilder

SCRIPT = PLUGIN_ROOT / "skills/small-change/scripts/size_check.py"
APP = "".join(f"def f{n}():\n    return {n}\n" for n in range(5))


def size(root, *args):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
    proc = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=root, capture_output=True,
                          env=env, timeout=60)
    return (proc.returncode, proc.stdout.decode("utf-8"),
            proc.stderr.decode("utf-8", errors="replace"))


@pytest.fixture
def project(repo: RepoBuilder) -> RepoBuilder:
    repo.write("app.py", APP).write("tests/test_app.py", "def test_ok():\n    assert True\n")
    repo.write("AGENTS.md", "# Rules\n\n## Commands\n- Tests: `python -m pytest -q`\n")
    return repo.stage().commit("Start")


def lines(text):
    return [line.strip() for line in text.splitlines()]


def test_within_the_limits(project):
    project.write("app.py", APP.replace("return 1", "return 11"))
    code, out, err = size(project.root)
    assert (code, err) == (0, "")
    assert "Limits: 3 code files, 100 lines (default)" in out
    assert "Code files: 1 of 3" in lines(out)
    assert "app.py +1 -1" in lines(out)
    assert "Lines: 2 of 100" in lines(out)
    assert lines(out)[-1] == "Verdict: within the limits"


def test_clean_tree(project):
    code, out, _ = size(project.root)
    assert code == 0 and "Code files: 0 of 3" in lines(out) and "Lines: 0 of 100" in lines(out)


def test_over_the_file_limit(project):
    for name in ("a.py", "b.py", "c.py", "d.py"):
        project.write(name, "x = 1\n")
    code, out, _ = size(project.root)
    assert code == 1
    assert "Code files: 4 of 3" in lines(out)
    assert lines(out)[-1] == "Verdict: over: 4 code files (limit 3)"


def test_over_the_line_limit(project):
    project.write("app.py", APP + "".join(f"y{n} = {n}\n" for n in range(120)))
    code, out, _ = size(project.root)
    assert code == 1
    assert "Lines: 120 of 100" in lines(out)
    assert lines(out)[-1] == "Verdict: over: 120 lines (limit 100)"


def test_untracked_files_count_their_lines(project):
    project.write("helpers.py", "a = 1\nb = 2\nc = 3")  # the last line still counts
    code, out, _ = size(project.root)
    assert code == 0 and "helpers.py +3 -0 (new)" in lines(out)


def test_tests_and_docs_are_not_code_files(project):
    project.write("tests/test_app.py", "def test_ok():\n    assert 1\n\n\ndef test_two():\n"
                                       "    assert 2\n")
    project.write("README.md", "# App\n" * 50).write("docs/guide.txt", "x\n" * 50)
    project.write("web/button.spec.ts", "it('x', () => {})\n")
    code, out, _ = size(project.root)
    assert code == 0
    assert "Code files: 0 of 3" in lines(out)
    assert "Lines: 7 of 100" in lines(out)  # 6 test lines + 1 spec line; docs are not counted
    assert "README.md (doc, not counted)" in lines(out)
    assert "tests/test_app.py +5 -1 (test)" in lines(out)
    assert "web/button.spec.ts +1 -0 (test, new)" in lines(out)


@pytest.mark.parametrize("change, reason", [
    (lambda r: (r.root / "app.py").unlink(), "deleted: app.py"),
    (lambda r: r.write("requirements.txt", "requests\n"), "dependency file: requirements.txt"),
    (lambda r: r.write("package.json", "{}\n"), "dependency file: package.json"),
    (lambda r: r.write("poetry.lock", "x\n"), "dependency file: poetry.lock"),
    (lambda r: r.write(".github/workflows/ci.yml", "on: push\n"),
     "CI or build config: .github/workflows/ci.yml"),
    (lambda r: r.write("Dockerfile", "FROM python\n"), "CI or build config: Dockerfile"),
    (lambda r: r.write("app/migrations/0001_init.py", "x = 1\n"),
     "migration: app/migrations/0001_init.py"),
])
def test_always_too_big_paths(project, change, reason):
    change(project)
    code, out, _ = size(project.root)
    assert code == 1
    assert f"Always too big: {reason}" in lines(out)
    assert lines(out)[-1].startswith("Verdict: over:") and reason in lines(out)[-1]


def test_a_moved_file_shows_as_deleted(project):
    project.git("mv", "app.py", "main.py")
    code, out, _ = size(project.root)
    assert code == 1 and "Always too big: deleted: app.py" in lines(out)


def test_agents_md_override(project):
    project.write("AGENTS.md", "## Rules\n- Small change limit: 1 code files, 20 lines "
                               "(/agentic-sdlc:small-change sends anything bigger to a full "
                               "plan).\n")
    project.stage().commit("Limit")
    project.write("a.py", "x = 1\n").write("b.py", "y = 2\n")
    code, out, _ = size(project.root)
    assert code == 1
    assert "Limits: 1 code files, 20 lines (AGENTS.md)" in lines(out)
    assert "Code files: 2 of 1" in lines(out)


def test_a_malformed_override_keeps_the_defaults(project):
    project.write("AGENTS.md", "- Small change limit: two files\n").stage().commit("Bad limit")
    code, out, _ = size(project.root)
    assert code == 0
    assert "Limits: 3 code files, 100 lines (default)" in lines(out)
    assert any(line.startswith("AGENTS.md: the 'Small change limit:' line does not match")
               for line in lines(out))


def test_baseline_is_saved_subtracted_and_cleared(project):
    project.write("app.py", APP.replace("return 1", "return 11"))
    code, out, _ = size(project.root, "--save-baseline")
    assert code == 0 and "Baseline saved: 1 file" in out
    project.write("helpers.py", "a = 1\n")
    code, out, _ = size(project.root)
    assert code == 0
    assert any(line.startswith("Baseline: subtracted") for line in lines(out))
    assert "Code files: 1 of 3" in lines(out) and "helpers.py +1 -0 (new)" in lines(out)
    assert not any(line.startswith("app.py") for line in lines(out))
    project.write("app.py", APP.replace("return 1", "return 11").replace("return 2", "return 22"))
    assert "app.py +1 -1" in lines(size(project.root)[1])  # only what changed since the save
    code, out, _ = size(project.root, "--clear-baseline")
    assert code == 0 and "Baseline cleared" in out
    assert not any(line.startswith("Baseline: subtracted") for line in lines(size(project.root)[1]))


def test_baseline_file_lives_inside_git(project):
    size(project.root, "--save-baseline")
    assert (project.root / ".git" / "agentic-sdlc-small-change.json").is_file()
    assert project.git("status", "--porcelain").stdout == ""


def test_a_repo_without_commits(repo):
    repo.write("app.py", "x = 1\n")
    code, out, _ = size(repo.root)
    assert code == 0 and "app.py +1 -0 (new)" in lines(out)


def test_not_a_git_work_tree(tmp_path):
    code, out, err = size(tmp_path)
    assert code == 2 and out == "" and err.startswith("size_check.py: not a git work tree")


def test_both_baseline_flags_is_a_usage_error(project):
    assert size(project.root, "--save-baseline", "--clear-baseline")[0] == 2


def test_non_ascii_paths_print_as_utf8(project):
    project.write("caf\u00e9.py", "x = 1\n")
    code, out, _ = size(project.root)
    assert code == 0 and "caf\u00e9.py +1 -0 (new)" in lines(out)
