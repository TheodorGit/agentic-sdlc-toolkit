"""review_scope.py: what the commit reviewers read, and which docs went stale."""

import subprocess
import sys

import pytest
from conftest import PLUGIN_ROOT

SCRIPT = PLUGIN_ROOT / "skills" / "commit" / "scripts" / "review_scope.py"


def scope(root):
    done = subprocess.run([sys.executable, str(SCRIPT)], cwd=root, capture_output=True)
    assert done.returncode == 0, done.stderr
    out = done.stdout.decode("utf-8")
    sections, name = {}, None
    for line in out.splitlines():
        if line.startswith("## "):
            name = line[3:].split(" (")[0]
            sections[name] = []
        elif name and line:
            sections[name].append(line)
    return sections


@pytest.fixture
def app(repo):
    repo.write("app/a.py", "a\n").write("app/b.py", "b\n").write("README.md", "docs\n")
    repo.stage().commit()
    return repo


def test_untracked_and_staged_added_files_are_read_in_full_and_not_in_the_diff(app):
    app.write("app/new.py", "n\n").write("app/staged.py", "s\n").stage("app/staged.py")
    got = scope(app.root)
    assert got["Read in full"] == ["app/new.py", "app/staged.py"]
    assert got["Diff"] == ["none"]


def test_identical_new_files_are_listed_after_the_first(app):
    for name in ("z", "y", "x"):
        app.write(f"data/{name}.txt", "same content\n")
    got = scope(app.root)
    assert got["Read in full"] == ["data/x.txt"]
    assert got["List only"] == ["data/y.txt - copy of data/x.txt",
                                "data/z.txt - copy of data/x.txt"]


def test_a_moved_file_is_a_copy_of_its_old_path_and_the_old_path_is_a_header_only(app):
    (app.root / "app/a.py").rename(app.root / "app/moved.py")
    got = scope(app.root)
    assert got["List only"] == ["app/moved.py - copy of app/a.py at HEAD"]
    assert got["Read in full"] == ["none"]
    assert "diff --git a/app/a.py b/app/a.py" in got["Diff"][0]
    assert not [line for line in got["Diff"] if line.startswith("-a")]


def test_lockfiles_and_binaries_are_listed_new_or_modified(app):
    app.write("yarn.lock", "v1\n").stage().commit()
    app.write("package-lock.json", "{}\n").write("img/logo.bin", "ab\0cd")
    app.write("yarn.lock", "v2\n").write("app/a.py", "a2\n")
    got = scope(app.root)
    assert got["List only"] == ["img/logo.bin - binary", "package-lock.json - lockfile",
                                "yarn.lock - lockfile"]
    assert got["Read in full"] == ["none"]
    assert "diff --git a/app/a.py b/app/a.py" in got["Diff"][0]
    assert not [line for line in got["Diff"] if "yarn.lock" in line]


def test_paths_marked_list_only_in_gitattributes_are_listed_new_or_modified(app):
    app.write(".gitattributes", "evals/** review-scope=list-only\nother/** review-scope=full\n")
    app.write("evals/case.md", "old\n").stage().commit()
    app.write("evals/case.md", "new\n").write("evals/new.md", "n\n").write("other/x.md", "x\n")
    got = scope(app.root)
    assert got["List only"] == ["evals/case.md - marked review-scope=list-only",
                                "evals/new.md - marked review-scope=list-only"]
    assert got["Read in full"] == ["other/x.md"]
    assert got["Diff"] == ["none"]


def test_modified_files_with_spaces_in_the_name_have_a_diff_section(app):
    app.write("my docs/read me.md", "x\n").stage().commit()
    app.write("my docs/read me.md", "y\n").write("app/b.py", "b2\n")
    diff = "\n".join(scope(app.root)["Diff"])
    assert diff.count("diff --git") == 2 and "+y" in diff and "+b2" in diff


def test_a_renamed_file_keeps_its_old_path_in_the_diff(app):
    app.git("mv", "app/a.py", "app/c.py")
    got = scope(app.root)
    assert got["Read in full"] == ["none"]
    assert "rename from app/a.py" in "\n".join(got["Diff"])


@pytest.fixture
def moved(repo):
    """plan_check.py moved from skills/dev/scripts to skills/plan-change/scripts."""
    repo.write("skills/dev/scripts/plan_check.py", "x\n").write("agents/ship.md", "a\n")
    repo.write("skills/ship/SKILL.md", "s\n").write("README.md", "docs\n")
    repo.stage().commit()
    (repo.root / "skills/plan-change/scripts").mkdir(parents=True)
    (repo.root / "skills/dev/scripts/plan_check.py").rename(
        repo.root / "skills/plan-change/scripts/plan_check.py")
    return repo


def test_a_doc_naming_a_removed_path_is_a_hit_but_a_shared_suffix_is_not(moved):
    moved.write("README.md", "old: `skills/dev/scripts/plan_check.py`\n"
                             "new: `skills/plan-change/scripts/plan_check.py`\n"
                             "bare: scripts/plan_check.py and plan_check.py\n")
    assert scope(moved.root)["Stale-doc hits"] == [
        "README.md:1: old: `skills/dev/scripts/plan_check.py`"]


def test_a_removed_skill_makes_its_command_and_backticked_name_hits(moved):
    (moved.root / "skills/ship/SKILL.md").unlink()
    moved.write("README.md", "run /agentic-sdlc:ship now\n`ship` skill\n"
                             "shipping and ship in prose\na ship-it flow\n")
    hits = scope(moved.root)["Stale-doc hits"]
    assert [h.split(": ")[0] for h in hits] == ["README.md:1", "README.md:2"]


def test_a_name_that_still_exists_as_another_component_is_not_searched(moved):
    (moved.root / "skills/ship/SKILL.md").unlink()
    moved.write("plugins/b/skills/ship/SKILL.md", "another plugin keeps the name\n")
    moved.write("README.md", "use /agentic-sdlc:ship\n")
    assert scope(moved.root)["Stale-doc hits"] == ["none"]


def test_plans_specs_and_the_design_brief_are_not_searched(moved):
    old = "skills/dev/scripts/plan_check.py\n"
    for rel in ("docs/plans/p.md", "docs/spec/s.md", "docs/design-brief.md"):
        moved.write(rel, old)
    moved.write("docs/log.md", "see " + old)
    assert scope(moved.root)["Stale-doc hits"] == [
        "docs/log.md:1: see skills/dev/scripts/plan_check.py"]


def test_no_commit_yet_makes_every_file_new_and_the_rest_none(repo):
    repo.write("a.py", "a\n").write("README.md", "a.py\n")
    got = scope(repo.root)
    assert got["Read in full"] == ["README.md", "a.py"]
    assert got["Diff"] == ["none"] and got["Stale-doc hits"] == ["none"]


def test_non_ascii_text_prints_when_stdout_is_a_pipe(moved):
    accented, dash = chr(233), chr(8212)
    moved.write("README.md", f"caf{accented} skills/dev/scripts/plan_check.py {dash} old\n")
    assert f"caf{accented}" in scope(moved.root)["Stale-doc hits"][0]


@pytest.mark.parametrize(("nul_at", "listed"), [(7998, True), (7999, True), (8000, False)])
def test_a_nul_byte_marks_a_file_binary_only_in_its_first_8000_bytes(app, nul_at, listed):
    app.write("data/blob.dat", "x" * nul_at + "\0" + "y")
    got = scope(app.root)
    assert ("data/blob.dat - binary" in got["List only"]) is listed
    assert ("data/blob.dat" in got["Read in full"]) is not listed


def test_a_modified_tracked_binary_is_listed_and_has_no_diff_section(app):
    app.write("img/a.bin", "ab\0cd").stage().commit()
    app.write("img/a.bin", "ab\0ce").write("app/a.py", "a2\n")
    got = scope(app.root)
    assert got["List only"] == ["img/a.bin - binary"]
    assert not [line for line in got["Diff"] if "img/a.bin" in line]


def test_a_lockfile_is_matched_by_its_exact_name_in_any_folder(app):
    app.write("web/pnpm-lock.yaml", "l\n").write("svc/go.sum", "g\n")
    app.write("web/package-lock.json.bak", "backup\n")
    got = scope(app.root)
    assert got["List only"] == ["svc/go.sum - lockfile", "web/pnpm-lock.yaml - lockfile"]
    assert got["Read in full"] == ["web/package-lock.json.bak"]


def test_new_files_equal_to_a_head_file_are_both_copies_at_head(app):
    app.write("copy/one.py", "a\n").write("copy/two.py", "a\n")
    got = scope(app.root)
    assert got["List only"] == ["copy/one.py - copy of app/a.py at HEAD",
                                "copy/two.py - copy of app/a.py at HEAD"]


def test_a_new_lockfile_equal_to_a_head_file_is_a_lockfile_not_a_copy(app):
    app.write("package-lock.json", "{}\n").stage().commit()
    app.write("sub/package-lock.json", "{}\n")
    assert scope(app.root)["List only"] == ["sub/package-lock.json - lockfile"]


def test_diff_sections_stay_with_their_paths_when_change_kinds_are_mixed(app):
    app.write("c/old.py", "old file\n").write("k/del.py", "d\n").write("m/yarn.lock", "v1\n")
    app.write("z/mod.py", "z\n").stage().commit()
    app.write("app/a.py", "a2\n").write("m/yarn.lock", "v2\n").write("z/mod.py", "z2\n")
    (app.root / "y").mkdir()
    app.git("mv", "c/old.py", "y/new.py")
    (app.root / "k/del.py").unlink()
    app.write("b2/added.py", "added\n").stage("b2/added.py").write("n/new.py", "untracked\n")
    got = scope(app.root)
    headers = sorted(line for line in got["Diff"] if line.startswith("diff --git"))
    assert headers == ["diff --git a/app/a.py b/app/a.py",
                       "diff --git a/c/old.py b/y/new.py",
                       "diff --git a/k/del.py b/k/del.py",
                       "diff --git a/z/mod.py b/z/mod.py"]
    assert "+a2" in got["Diff"] and "+z2" in got["Diff"] and "-d" not in got["Diff"]


def test_non_ascii_text_in_the_patch_prints_when_stdout_is_a_pipe(app):
    text = f"caf{chr(233)} {chr(8212)} na{chr(239)}ve"
    app.write("app/a.py", text + "\n")
    assert "+" + text in scope(app.root)["Diff"]


def test_rst_and_mdx_docs_are_searched_and_other_text_files_are_not(moved):
    old = "skills/dev/scripts/plan_check.py\n"
    moved.write("docs/a.rst", "rst " + old).write("docs/b.mdx", "mdx " + old)
    moved.write("notes.txt", "txt " + old)
    assert scope(moved.root)["Stale-doc hits"] == [
        "docs/a.rst:1: rst skills/dev/scripts/plan_check.py",
        "docs/b.mdx:1: mdx skills/dev/scripts/plan_check.py"]


def test_a_doc_that_is_a_copy_of_another_new_doc_is_not_searched(moved):
    old = "see skills/dev/scripts/plan_check.py\n"
    moved.write("docs/x.md", old).write("docs/y.md", old)
    assert scope(moved.root)["Stale-doc hits"] == [
        "docs/x.md:1: see skills/dev/scripts/plan_check.py"]


def test_a_removed_path_needs_a_boundary_on_both_sides(moved):
    moved.write("README.md", "mydev/scripts/plan_check.py\n"
                             "dev/scripts/plan_check.pyc\n"
                             "dev/scripts/plan_check.py_old\n"
                             "(dev/scripts/plan_check.py).\n")
    assert scope(moved.root)["Stale-doc hits"] == ["README.md:4: (dev/scripts/plan_check.py)."]


def test_a_removed_agent_or_hook_is_a_hit_even_when_a_skill_keeps_the_name(repo):
    repo.write("agents/review.md", "a\n").write("hooks/guard.py", "g\n")
    repo.write("skills/review/SKILL.md", "s\n").write("README.md", "docs\n")
    repo.stage().commit()
    (repo.root / "agents/review.md").unlink()
    (repo.root / "hooks/guard.py").unlink()
    repo.write("README.md", "the `review` agent\nthe `guard` hook\nthe review step\n")
    hits = scope(repo.root)["Stale-doc hits"]
    assert hits == ["README.md:1: the `review` agent", "README.md:2: the `guard` hook"]


def test_a_removed_hook_config_or_readme_is_not_a_component(repo):
    repo.write("p/hooks/hooks.json", "{}\n").write("p/hooks/x.py", "x\n")
    repo.write("p/agents/README.md", "r\n").write("docs/guide.md", "docs\n")
    repo.stage().commit()
    (repo.root / "p/hooks/hooks.json").unlink()
    (repo.root / "p/agents/README.md").unlink()
    repo.write("docs/guide.md", "the /hooks command, p/hooks/x.py, `hooks`, see /README\n"
                                "config: p/hooks/hooks.json\n")
    assert scope(repo.root)["Stale-doc hits"] == ["docs/guide.md:2: config: p/hooks/hooks.json"]


def test_a_hook_config_that_stays_does_not_stand_in_for_a_removed_hook_of_that_name(repo):
    repo.write("p/hooks/hooks.py", "h\n").write("p/hooks/hooks.json", "{}\n")
    repo.write("docs/guide.md", "docs\n").stage().commit()
    (repo.root / "p/hooks/hooks.py").unlink()
    repo.write("docs/guide.md", "the `hooks` hook\n")
    assert scope(repo.root)["Stale-doc hits"] == ["docs/guide.md:1: the `hooks` hook"]


def test_hit_line_numbers_count_newlines_only(moved):
    moved.write("README.md", f"one{chr(0x2028)}still line one\n"
                             "skills/dev/scripts/plan_check.py\n")
    assert scope(moved.root)["Stale-doc hits"] == [
        "README.md:2: skills/dev/scripts/plan_check.py"]


def test_a_submodule_log_diff_config_does_not_break_the_scope(tmp_path):
    from conftest import RepoBuilder

    sub = RepoBuilder(tmp_path / "sub")
    sub.write("f.txt", "1\n").stage().commit()
    main = RepoBuilder(tmp_path / "main")
    main.write("a.py", "a\n").stage()
    main.git("-c", "protocol.file.allow=always", "submodule", "add", "-q", str(sub.root), "sub")
    main.stage().commit()
    main.write("sub/f.txt", "2\n").write("a.py", "a2\n")
    main.git("-C", "sub", "-c", "user.name=T", "-c", "user.email=t@example.invalid",
             "-c", "commit.gpgsign=false", "commit", "-qam", "two")
    main.git("config", "diff.submodule", "log")
    done = subprocess.run([sys.executable, str(SCRIPT)], cwd=main.root, capture_output=True,
                          text=True, encoding="utf-8")
    assert (done.returncode, done.stderr) == (0, "")
    assert "+a2" in done.stdout


def test_new_files_with_non_ascii_names_are_read_in_full_or_listed_as_copies(app):
    cafe, naive = f"docs/caf{chr(233)}.md", f"docs/na{chr(239)}ve.md"
    app.write(cafe, "same\n").write(naive, "same\n")
    got = scope(app.root)
    assert got["Read in full"] == [cafe]
    assert got["List only"] == [f"{naive} - copy of {cafe}"]


def test_a_modified_file_with_a_non_ascii_name_has_its_diff_section(app):
    app.write(f"docs/caf{chr(233)}.md", "x\n").stage().commit()
    app.write(f"docs/caf{chr(233)}.md", "y\n").write("app/b.py", "b2\n")
    diff = scope(app.root)["Diff"]
    assert "+y" in diff and "+b2" in diff


def test_an_intent_to_add_file_is_read_in_full_and_has_no_diff_section(app):
    app.write("app/later.py", "later\n").git("add", "-N", "app/later.py")
    got = scope(app.root)
    assert got["Read in full"] == ["app/later.py"]
    assert got["Diff"] == ["none"]


def test_a_staged_near_copy_stays_read_in_full_when_git_config_detects_copies(app):
    body = "".join(f"line {n}\n" for n in range(20))
    app.write("lib/base.py", body).stage().commit()
    app.git("config", "diff.renames", "copies")
    app.write("lib/base.py", body + "more\n")
    app.write("lib/clone.py", body + "clone\n").stage("lib/clone.py")
    assert scope(app.root)["Read in full"] == ["lib/clone.py"]


def test_a_staged_rename_makes_its_old_path_a_stale_doc_hit(repo):
    repo.write("skills/dev/scripts/plan_check.py", "x\n").write("README.md", "docs\n")
    repo.stage().commit()
    (repo.root / "skills/plan-change/scripts").mkdir(parents=True)
    repo.git("mv", "skills/dev/scripts/plan_check.py", "skills/plan-change/scripts/plan_check.py")
    repo.write("README.md", "see skills/dev/scripts/plan_check.py\n")
    assert scope(repo.root)["Stale-doc hits"] == [
        "README.md:1: see skills/dev/scripts/plan_check.py"]


def test_a_removed_command_makes_its_slash_and_backticked_name_hits(repo):
    repo.write("commands/deploy.md", "d\n").write("README.md", "docs\n").stage().commit()
    (repo.root / "commands/deploy.md").unlink()
    repo.write("README.md", "run /deploy now\nthe `deploy` command\nredeploy it\n")
    hits = scope(repo.root)["Stale-doc hits"]
    assert hits == ["README.md:1: run /deploy now", "README.md:2: the `deploy` command"]


def test_a_patch_with_fewer_sections_than_changed_paths_exits_2(app, monkeypatch, capsys):
    from conftest import _load

    module = _load("review_scope", SCRIPT)
    real_git = module.git

    def git_without_patch(root, *args):
        return b"" if args[0] == "diff" and "--name-status" not in args else real_git(root, *args)

    app.write("app/a.py", "a2\n")
    monkeypatch.chdir(app.root)
    monkeypatch.setattr(module, "git", git_without_patch)
    assert module.main() == 2
    err = capsys.readouterr().err
    assert err.startswith("review_scope.py: git diff gave 0 file sections for 1 changed paths")
    assert len(err.strip().splitlines()) == 1


def test_a_force_added_ignored_file_is_read_in_full(app):
    app.write(".gitignore", "*.log\n").stage().commit()
    app.write("keep.log", "kept\n").git("add", "-f", "keep.log")
    assert scope(app.root)["Read in full"] == ["keep.log"]


def test_a_hit_in_a_crlf_doc_has_its_line_number_and_no_carriage_return(moved):
    (moved.root / "README.md").write_bytes(b"intro\r\nsee skills/dev/scripts/plan_check.py\r\n")
    done = subprocess.run([sys.executable, str(SCRIPT)], cwd=moved.root, capture_output=True)
    assert b"\nREADME.md:2: see skills/dev/scripts/plan_check.py\n" in done.stdout


@pytest.mark.skipif(sys.platform == "win32", reason="symlinks need extra rights on Windows")
def test_a_file_replaced_by_a_symlink_has_its_diff_section(app):
    (app.root / "app/a.py").unlink()
    (app.root / "app/a.py").symlink_to("b.py")
    app.write("app/b.py", "b2\n")
    diff = scope(app.root)["Diff"]
    assert "diff --git a/app/a.py b/app/a.py" in diff
    assert "+b2" in diff


def test_a_new_binary_equal_to_a_head_file_is_binary_not_a_copy(app):
    app.write("img/a.bin", "ab\0cd").stage().commit()
    app.write("img/b.bin", "ab\0cd")
    assert scope(app.root)["List only"] == ["img/b.bin - binary"]


def test_identical_new_lockfiles_are_each_a_lockfile_not_a_copy(app):
    app.write("a/yarn.lock", "v1\n").write("b/yarn.lock", "v1\n")
    got = scope(app.root)
    assert got["List only"] == ["a/yarn.lock - lockfile", "b/yarn.lock - lockfile"]
    assert got["Read in full"] == ["none"]


def test_a_new_file_equal_to_a_new_lockfile_is_read_in_full(app):
    app.write("package-lock.json", "{}\n").write("x/config.json", "{}\n")
    got = scope(app.root)
    assert got["List only"] == ["package-lock.json - lockfile"]
    assert got["Read in full"] == ["x/config.json"]


@pytest.mark.skipif(sys.platform == "win32", reason='Windows file names cannot hold "')
def test_a_new_file_whose_name_starts_with_a_quote_is_read_in_full(app):
    app.write('"README.md"', "authored text\n")
    got = scope(app.root)
    assert got["Read in full"] == ['"README.md"']
    assert got["List only"] == ["none"]


def test_diff_sections_stay_with_their_paths_under_a_diff_order_file(app, tmp_path_factory):
    order = tmp_path_factory.mktemp("order") / "order.txt"
    order.write_text("yarn.lock\nREADME.md\napp/b.py\n", encoding="utf-8")
    app.write("yarn.lock", "v1\n").stage().commit()
    app.git("config", "diff.orderFile", str(order))
    app.write("yarn.lock", "v2\n").write("README.md", "docs2\n").write("app/a.py", "a2\n")
    got = scope(app.root)
    headers = [line for line in got["Diff"] if line.startswith("diff --git")]
    assert headers == ["diff --git a/README.md b/README.md", "diff --git a/app/a.py b/app/a.py"]
    assert got["List only"] == ["yarn.lock - lockfile"]


def test_a_color_always_config_does_not_change_the_scope(app):
    app.write("yarn.lock", "v1\n").stage().commit()
    app.git("config", "color.ui", "always")
    app.git("config", "color.diff", "always")
    app.write("yarn.lock", "v2\n").write("app/a.py", "a2\n").write("app/new.py", "n\n")
    got = scope(app.root)
    assert got["Read in full"] == ["app/new.py"]
    assert got["List only"] == ["yarn.lock - lockfile"]
    assert [line for line in got["Diff"] if line.startswith("diff --git")] == [
        "diff --git a/app/a.py b/app/a.py"]


def test_outside_git_exits_2_with_one_stderr_line(tmp_path):
    done = subprocess.run([sys.executable, str(SCRIPT)], cwd=tmp_path, capture_output=True,
                          text=True)
    assert done.returncode == 2 and done.stderr.startswith("review_scope.py:")
    assert len(done.stderr.strip().splitlines()) == 1
