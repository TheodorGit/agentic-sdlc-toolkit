"""snapshot.py, the commit skill's before/after check on what docs-updater changed."""

import subprocess
import sys

import pytest
from conftest import PLUGIN_ROOT

SCRIPT = PLUGIN_ROOT / "skills" / "commit" / "scripts" / "snapshot.py"


def snap(root, *args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=root, capture_output=True,
                          text=True)


@pytest.fixture
def app(repo):
    repo.write("app/a.py", "a\n").write("docs/flows/f.md", "f\n").write("docs/README.md", "i\n")
    repo.write("docs/design-brief.md", "b\n").write(".gitignore", "build/\n")
    repo.stage().commit()
    repo.write("app/a.py", "a2\n").write("app/new.py", "n\n")  # the change being shipped
    assert snap(repo.root, "save").returncode == 0
    return repo


def test_docs_only_changes_pass_and_are_named(app):
    app.write("docs/flows/f.md", "f2\n").write("docs/flows/new.md", "n\n")
    app.write("docs/architecture.md", "x\n").write("build/out.txt", "ignored\n")
    done = snap(app.root, "compare")
    assert done.returncode == 0, done.stdout
    assert "docs/architecture.md, docs/flows/f.md, docs/flows/new.md" in done.stdout


def test_no_change_passes(app):
    done = snap(app.root, "compare")
    assert (done.returncode, done.stdout.strip()) == (0, "changed docs: none")


@pytest.mark.parametrize("rel", ["app/a.py", "app/other.py", "docs/design-brief.md",
                                 "docs/plans/p.md", "docs/spec/s.md", "README.md"])
def test_change_outside_the_allowed_docs_fails(app, rel):
    app.write(rel, "edited by the agent\n")
    done = snap(app.root, "compare")
    assert done.returncode == 1 and f"OUTSIDE the docs the docs-updater may edit: {rel}" in \
        done.stdout


def test_deleting_a_file_counts_as_a_change(app):
    (app.root / "app/new.py").unlink()
    done = snap(app.root, "compare")
    assert done.returncode == 1 and "app/new.py" in done.stdout


def test_compare_consumes_the_snapshot(app):
    assert snap(app.root, "compare").returncode == 0
    done = snap(app.root, "compare")
    assert done.returncode == 2 and "no snapshot saved" in done.stderr


def test_bad_usage_and_non_git_dir(tmp_path):
    assert snap(tmp_path, "nope").returncode == 2
    done = snap(tmp_path, "save")
    assert done.returncode == 2 and done.stderr.startswith("snapshot.py:")


def test_commit_allows_exactly_the_two_snapshot_commands():
    from conftest import audit

    text = (PLUGIN_ROOT / "skills/commit/SKILL.md").read_text(encoding="utf-8")
    allowed = str(audit.parse_frontmatter(text)["allowed-tools"])
    for mode in ("save", "compare"):
        command = f'python "${{CLAUDE_SKILL_DIR}}/scripts/snapshot.py" {mode}'
        assert command in text.split("---", 2)[2]
        # Claude on Windows may pick either shell tool for the same command
        assert f"Bash({command})" in allowed and f"PowerShell({command})" in allowed
    assert "Bash(python *)" not in allowed
