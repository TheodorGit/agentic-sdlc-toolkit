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


def test_stale_doc_hits_in_a_readme_may_be_edited_but_not_in_a_skill(repo):
    repo.write("skills/old/SKILL.md", "s\n").write("app/a.py", "a\n")
    repo.write("skills/x/SKILL.md", "see /agentic-sdlc:old\n")
    repo.write("README.md", "run /agentic-sdlc:old\n").stage().commit()
    (repo.root / "skills/old/SKILL.md").unlink()
    assert snap(repo.root, "save").returncode == 0
    repo.write("README.md", "run /agentic-sdlc:new\n")
    assert snap(repo.root, "compare").returncode == 0
    assert snap(repo.root, "save").returncode == 0
    repo.write("skills/x/SKILL.md", "see /agentic-sdlc:new\n")
    done = snap(repo.root, "compare")
    assert done.returncode == 1 and "skills/x/SKILL.md" in done.stdout


@pytest.mark.parametrize(("rel", "code"), [
    ("README.md", 0), ("plugins/p/README.md", 0), ("CONTRIBUTING.md", 0),
    ("docs/guide.md", 0), ("docs/sub/deep.md", 0),
    ("AGENTS.md", 1), ("CLAUDE.md", 1), ("docs/CLAUDE.md", 1),
    ("plugins/p/guide.md", 1), ("skills/x/SKILL.md", 1), ("docs/notes.rst", 1)])
def test_only_doc_shaped_hit_files_may_be_edited(repo, rel, code):
    repo.write("old/gone.py", "g\n").write(rel, "see old/gone.py\n").stage().commit()
    (repo.root / "old/gone.py").unlink()
    assert snap(repo.root, "save").returncode == 0
    repo.write(rel, "see new/gone.py\n")
    assert snap(repo.root, "compare").returncode == code


@pytest.mark.parametrize("rel", ["docs/other.md", "app/a.py"])
def test_a_file_without_a_hit_may_not_be_edited_when_other_files_have_hits(repo, rel):
    repo.write("old/gone.py", "g\n").write("docs/guide.md", "see old/gone.py\n")
    repo.write(rel, "x\n").stage().commit()
    (repo.root / "old/gone.py").unlink()
    assert snap(repo.root, "save").returncode == 0
    repo.write(rel, "edited\n")
    done = snap(repo.root, "compare")
    assert done.returncode == 1 and rel in done.stdout


def test_save_and_compare_work_in_a_repo_with_no_commit(repo):
    repo.write("app/a.py", "a\n").write("docs/flows/f.md", "f\n")
    assert snap(repo.root, "save").returncode == 0
    repo.write("docs/flows/f.md", "f2\n")
    done = snap(repo.root, "compare")
    assert (done.returncode, done.stdout.strip()) == (0, "changed docs: docs/flows/f.md")


def test_a_hit_readme_and_a_flow_doc_changed_together_pass(repo):
    repo.write("old/gone.py", "g\n").write("README.md", "see old/gone.py\n")
    repo.write("docs/flows/f.md", "f\n").stage().commit()
    (repo.root / "old/gone.py").unlink()
    assert snap(repo.root, "save").returncode == 0
    repo.write("README.md", "see new/gone.py\n").write("docs/flows/f.md", "f2\n")
    done = snap(repo.root, "compare")
    assert (done.returncode, done.stdout.strip()) == (0, "changed docs: README.md, docs/flows/f.md")


def test_commit_allows_exactly_its_three_script_commands():
    from conftest import audit

    text = (PLUGIN_ROOT / "skills/commit/SKILL.md").read_text(encoding="utf-8")
    allowed = str(audit.parse_frontmatter(text)["allowed-tools"])
    for script in ('snapshot.py" save', 'snapshot.py" compare', 'review_scope.py"'):
        command = f'python "${{CLAUDE_SKILL_DIR}}/scripts/{script}'
        assert command in text.split("---", 2)[2]
        # Claude on Windows may pick either shell tool for the same command
        assert f"Bash({command})" in allowed and f"PowerShell({command})" in allowed
    assert "Bash(python *)" not in allowed
