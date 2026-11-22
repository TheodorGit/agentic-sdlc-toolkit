"""Each audit check: one repo that passes it, one that fails it."""

from conftest import ROOT, audit

GOOD_SETTINGS = {
    "permissions": {"deny": ["Read(./.env)", "Read(./.env.local)", "Read(./.env.*.local)"]},
}
REVIEWER = "---\nname: x-reviewer\ndescription: Reviews.\ntools: Read, Grep\nmodel: inherit\n---\n"


def test_empty_repo_fails_memory_and_settings(repo):
    r = repo.results()
    assert r["MEM-1"].status == "fail"
    assert r["SET-1"].status == "fail"
    assert "MEM-2" not in r


def test_claude_md_too_long_fails(repo):
    repo.write("CLAUDE.md", "line\n" * 200)
    assert repo.results()["MEM-2"].status == "fail"
    repo.write("CLAUDE.md", "line\n" * 199)
    assert repo.results()["MEM-2"].status == "pass"


def test_ignored_claude_and_agents_md_fail(repo):
    repo.write("CLAUDE.md", "@AGENTS.md\n").write("AGENTS.md", "rules\n")
    repo.write(".gitignore", "CLAUDE.md\nAGENTS.md\n")
    r = repo.results()
    assert r["MEM-3"].status == "fail"
    assert r["MEM-5"].status == "fail"


def test_info_exclude_counts_as_ignored(repo):
    repo.write("AGENTS.md", "rules\n")
    (repo.root / ".git" / "info" / "exclude").write_text("AGENTS.md\n", encoding="utf-8")
    assert repo.results()["MEM-5"].status == "fail"


def test_agents_md_must_be_imported(repo):
    repo.write("CLAUDE.md", "# notes\n").write("AGENTS.md", "rules\n")
    assert repo.results()["MEM-4"].status == "fail"
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    assert repo.results()["MEM-4"].status == "pass"


def test_claude_local_md_must_be_ignored(repo):
    assert repo.results()["MEM-6"].status == "fail"
    repo.write(".gitignore", "CLAUDE.local.md\n")
    assert repo.results()["MEM-6"].status == "pass"


def test_only_the_repos_own_ignore_rules_count(repo, tmp_path_factory, monkeypatch):
    home = tmp_path_factory.mktemp("home")
    (home / "git").mkdir()
    (home / "git" / "ignore").write_text("CLAUDE.local.md\n**/.claude/settings.local.json\n",
                                         encoding="utf-8")
    (home / "gitconfig").write_text("", encoding="utf-8")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))  # git's default global excludes path
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / "gitconfig"))
    repo.json(".claude/settings.json", GOOD_SETTINGS)
    r = repo.results()
    assert (r["MEM-6"].status, r["SET-2"].status) == ("fail", "fail")
    repo.write(".gitignore", "CLAUDE.local.md\n.claude/settings.local.json\n")
    r = repo.results()
    assert (r["MEM-6"].status, r["SET-2"].status) == ("pass", "pass")


def test_rules_with_frontmatter_need_paths(repo):
    repo.write(".claude/rules/api.md", "---\ndescription: api\n---\nrule\n")
    assert repo.results()["MEM-7"].status == "fail"
    repo.write(".claude/rules/api.md", '---\npaths:\n  - "src/api/**"\n---\nrule\n')
    assert repo.results()["MEM-7"].status == "pass"


def test_settings_checks_pass_with_good_settings(repo):
    repo.json(".claude/settings.json", GOOD_SETTINGS)
    repo.write(".gitignore", ".claude/settings.local.json\n")
    r = repo.results()
    assert [r[i].status for i in ("SET-1", "SET-2", "SET-3")] == ["pass"] * 3


def test_env_deny_needs_both_forms(repo):
    repo.json(".claude/settings.json", {"permissions": {"deny": ["Read(./.env)"]}})
    assert repo.results()["SET-3"].status == "fail"
    repo.json(".claude/settings.json", {"permissions": {"deny": ["Read(./.env)",
                                                                 "Read(./.env.local)"]}})
    assert repo.results()["SET-3"].status == "pass"


def test_env_deny_glob_that_blocks_the_example_fails(repo):
    for broad in (["Read(./.env*)"], ["Read(./.env)", "Read(./.env.*)"]):
        repo.json(".claude/settings.json", {"permissions": {"deny": broad}})
        r = repo.results()["SET-3"]
        assert r.status == "fail" and ".env.example" in r.detail, broad


def test_plans_directory_must_be_inside_the_repo(repo):
    assert repo.json(".claude/settings.json", GOOD_SETTINGS).results()["SET-4"].status == "fail"
    for bad in ("C:/Users/x/plans", "C:\\Users\\x\\plans", "\\\\server\\share\\plans",
                "/abs/plans", "../outside", ""):
        repo.json(".claude/settings.json", {**GOOD_SETTINGS, "plansDirectory": bad})
        assert repo.results()["SET-4"].status == "fail", bad
    repo.json(".claude/settings.json", {**GOOD_SETTINGS, "plansDirectory": "docs/plans"})
    r = repo.results()["SET-4"]
    assert r.status == "pass" and r.detail == "plansDirectory: docs/plans"


def test_invalid_settings_json_fails(repo):
    repo.write(".claude/settings.json", "{not json")
    assert repo.results()["SET-1"].status == "fail"


def test_agent_checks(repo):
    repo.write(".claude/agents/a.md", "---\nname: a\ndescription: Does a.\n---\nbody\n")
    r = repo.results()
    assert r["AGT-1"].status == "pass"
    assert r["AGT-2"].status == "fail"
    assert r["AGT-3"].status == "fail"
    assert "AGT-4" not in r


def test_inherit_model_counts_as_explicit(repo):
    repo.write(".claude/agents/r.md", REVIEWER)
    r = repo.results()
    assert r["AGT-3"].status == "pass"
    assert r["AGT-4"].status == "pass"


def test_reviewer_with_write_tool_or_no_tools_fails(repo):
    repo.write(".claude/agents/r.md", REVIEWER.replace("Read, Grep", "Read, Edit"))
    assert repo.results()["AGT-4"].status == "fail"
    repo.write(".claude/agents/r.md", REVIEWER.replace("tools: Read, Grep\n", ""))
    assert repo.results()["AGT-4"].status == "fail"


def test_reviewer_with_websearch_passes(repo):
    repo.write(".claude/agents/r.md", REVIEWER.replace("Read, Grep", "Read, Grep, WebSearch"))
    assert repo.results()["AGT-4"].status == "pass"


def test_list_form_tools_are_parsed(repo):
    repo.write(".claude/agents/r.md", REVIEWER.replace("tools: Read, Grep\n",
                                                       "tools:\n  - Read\n  - Bash\n"))
    assert repo.results()["AGT-4"].status == "fail"


def test_skill_checks(repo):
    repo.write(".claude/skills/s/SKILL.md", "---\nname: other\n---\nbody\n")
    repo.write(".claude/skills/s/scripts/run.py", "")
    r = repo.results()
    assert r["SKL-1"].status == "fail"
    assert r["SKL-4"].status == "fail"
    repo.write(".claude/skills/s/SKILL.md",
               "---\nname: s\ndescription: Does s.\n---\nRun scripts/run.py\n")
    r = repo.results()
    assert r["SKL-1"].status == "pass"
    assert r["SKL-4"].status == "pass"


def test_skill_python_scripts_need_tests(repo):
    repo.write(".claude/skills/s/SKILL.md",
               "---\nname: s\ndescription: Does s.\n---\nRun scripts/run.py and scripts/b.js\n")
    repo.write(".claude/skills/s/scripts/run.py", "")
    repo.write(".claude/skills/s/scripts/b.js", "")
    r = repo.results()["SKL-5"]
    assert r.status == "fail" and "scripts/run.py" in r.detail and "b.js" not in r.detail
    assert "non-Python scripts are not checked" in r.detail
    repo.write("tests/test_run.py", "# covers run.py\n")
    r = repo.results()["SKL-5"]
    assert r.status == "pass" and r.detail.startswith("1 .py script(s)")


def test_skill_without_python_scripts_has_no_skl5(repo):
    repo.write(".claude/skills/s/SKILL.md", "---\nname: s\ndescription: S.\n---\nscripts/b.js\n")
    repo.write(".claude/skills/s/scripts/b.js", "")
    assert "SKL-5" not in repo.results()


def test_skill_description_limit(repo):
    repo.write(".claude/skills/s/SKILL.md", f"---\ndescription: {'x' * 1537}\n---\n")
    assert repo.results()["SKL-2"].status == "fail"


def test_hook_checks(repo):
    hook = {"type": "command", "command": "python .claude/hooks/stop.py"}
    repo.json(".claude/settings.json", {"hooks": {"Stop": [{"hooks": [hook]}]}})
    repo.write(".claude/hooks/stop.py", "print('hi')\n")
    r = repo.results()
    assert r["HK-1"].status == "fail"
    assert r["HK-2"].status == "fail"
    assert r["HK-3"].status == "fail"
    hook["command"] = 'python "$CLAUDE_PROJECT_DIR/.claude/hooks/stop.py"'
    repo.json(".claude/settings.json", {"hooks": {"Stop": [{"hooks": [hook]}]}})
    repo.write(".claude/hooks/stop.py", "if data.get('stop_hook_active'): pass\n")
    repo.write("tests/test_stop.py", "# covers stop.py\n")
    r = repo.results()
    assert [r[i].status for i in ("HK-1", "HK-2", "HK-3")] == ["pass"] * 3


def test_plugin_name_rules(repo):
    repo.json(".claude-plugin/plugin.json", {"name": "claude-tools"})
    r = repo.results()["PLG-1"]
    assert r.status == "fail" and "reserved" in r.detail and "version" in r.detail
    repo.json(".claude-plugin/plugin.json", {"name": "good-tools", "version": "1.0.0"})
    assert repo.results()["PLG-1"].status == "pass"


def test_marketplace_rules(repo):
    repo.json(".claude-plugin/plugin.json", {"name": "p", "version": "1.0.0"})
    repo.json(".claude-plugin/marketplace.json",
              {"name": "m", "plugins": [{"name": "q", "source": "./"}]})
    r = repo.results()["PLG-2"]
    assert r.status == "fail" and "owner" in r.detail and "differs" in r.detail
    repo.json(".claude-plugin/marketplace.json",
              {"name": "m", "owner": {"name": "o"}, "plugins": [{"name": "p", "source": "./"}]})
    assert repo.results()["PLG-2"].status == "pass"


def test_plugin_in_subfolder_is_found(repo):
    repo.json(".claude-plugin/marketplace.json",
              {"name": "m", "owner": {"name": "o"},
               "plugins": [{"name": "p", "source": "./plugins/p"}]})
    repo.json("plugins/p/.claude-plugin/plugin.json", {"name": "p", "version": "1.0.0"})
    repo.write("plugins/p/agents/a.md", "---\nname: a\ndescription: A.\n---\n")
    repo.write("plugins/p/skills/s/SKILL.md", "---\ndescription: S.\n---\n")
    r = repo.results()
    assert r["PLG-1"].status == "pass" and r["PLG-2"].status == "pass"
    assert r["AGT-2"].status == "fail"
    assert r["SKL-1"].status == "pass"


def test_marketplace_source_without_plugin_fails(repo):
    repo.json(".claude-plugin/marketplace.json",
              {"name": "m", "owner": {"name": "o"},
               "plugins": [{"name": "p", "source": "./plugins/p"}]})
    assert "no plugin.json" in repo.results()["PLG-2"].detail


def test_plugin_hook_resolves_against_its_plugin_root(repo):
    repo.json("plugins/p/.claude-plugin/plugin.json", {"name": "p", "version": "1.0.0"})
    repo.json("plugins/p/hooks/hooks.json", {"hooks": {"Stop": [{"hooks": [
        {"type": "command", "command": "python \"${CLAUDE_PLUGIN_ROOT}/hooks/stop.py\""}]}]}})
    repo.write("plugins/p/hooks/stop.py", "print('no guard')\n")
    r = repo.results()
    assert r["HK-1"].status == "pass"
    assert r["HK-3"].status == "fail"


PRE_COMMIT = "default_install_hook_types: [pre-commit, commit-msg]\nrepos: []\n"
FLOW = "# Todos\n\n## Files\n- `app/todos.py`\n- `app/models/*.py`\n- `app/static/`\n"


def test_git1_is_manual_and_names_missing_hooks(repo):
    assert "GIT-1" not in repo.results()  # no pre-commit config
    repo.write(".pre-commit-config.yaml", PRE_COMMIT)
    r = repo.results()["GIT-1"]
    assert r.status == "manual"
    assert r.detail == "missing: pre-commit, commit-msg; run pre-commit install"
    repo.write(".git/hooks/pre-commit", "#!/bin/sh\n")
    assert repo.results()["GIT-1"].detail.startswith("missing: commit-msg;")
    repo.write(".git/hooks/commit-msg", "#!/bin/sh\n")
    assert repo.results()["GIT-1"].detail == "installed: pre-commit, commit-msg"


def test_git1_without_commit_msg_stage_needs_only_pre_commit(repo):
    repo.write(".pre-commit-config.yaml", "repos: []\n").write(".git/hooks/pre-commit", "x\n")
    assert repo.results()["GIT-1"].detail == "installed: pre-commit"


def test_git1_names_core_hookspath(repo):
    repo.write(".pre-commit-config.yaml", PRE_COMMIT)
    repo.git("config", "core.hooksPath", ".githooks")
    detail = repo.results()["GIT-1"].detail
    assert "core.hooksPath is set (.githooks)" in detail and "--unset" in detail


def test_git1_in_a_worktree_reads_the_shared_hooks_dir(repo, tmp_path_factory):
    repo.write(".pre-commit-config.yaml", PRE_COMMIT).stage().commit()
    repo.write(".git/hooks/pre-commit", "x\n").write(".git/hooks/commit-msg", "x\n")
    worktree = tmp_path_factory.mktemp("wt") / "wt"
    repo.git("worktree", "add", "-q", str(worktree))
    results = {r.id: r for r in audit.audit(worktree, run_validate=False)}
    assert results["GIT-1"].detail == "installed: pre-commit, commit-msg"


def test_git1_is_never_scored(repo):
    repo.write(".pre-commit-config.yaml", PRE_COMMIT)
    results = audit.audit(repo.root, run_validate=False)
    _, scored, _ = audit.score(results)
    assert scored == sum(r.status in ("pass", "fail") for r in results)


def test_doc1_flow_docs_list_existing_files(repo):
    assert "DOC-1" not in repo.results()
    repo.write("docs/flows/todos.md", FLOW).write("docs/flows/empty.md", "# Empty\n")
    r = repo.results()["DOC-1"]
    assert r.status == "fail"
    assert "todos.md: missing app/todos.py, app/static/" in r.detail
    assert "empty.md: no entries" in r.detail
    repo.write("docs/flows/empty.md", FLOW).write("app/todos.py", "").write("app/static/a.js", "")
    r = repo.results()["DOC-1"]
    assert r.status == "pass" and r.detail == "2 flow doc(s)"  # globs are not checked


def test_doc2_copy_must_match_the_plugin_script(repo):
    assert "DOC-2" not in repo.results()
    original = audit.DOCS_CHECK.read_bytes()
    (repo.root / "scripts").mkdir()
    (repo.root / "scripts/docs_check.py").write_bytes(original)
    assert repo.results()["DOC-2"].status == "pass"
    crlf = original.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    (repo.root / "scripts/docs_check.py").write_bytes(crlf)
    assert repo.results()["DOC-2"].status == "pass"  # git's CRLF checkout on Windows
    (repo.root / "scripts/docs_check.py").write_bytes(original + b"# local edit\n")
    r = repo.results()["DOC-2"]
    assert r.status == "fail" and "re-run docs-setup" in r.detail


def test_doc2_fails_when_the_config_runs_a_missing_copy(repo):
    repo.write(".pre-commit-config.yaml", PRE_COMMIT + "# entry: python scripts/docs_check.py\n")
    r = repo.results()["DOC-2"]
    assert r.status == "fail" and "every commit fails" in r.detail


def test_markdown_prints_manual_details(repo):
    repo.write(".pre-commit-config.yaml", PRE_COMMIT)
    repo.json(".claude-plugin/plugin.json", {"name": "p", "version": "1.0.0"})
    text = audit.to_markdown(repo.root, audit.audit(repo.root, run_validate=False))
    assert "- GIT-1 Pre-commit hooks are installed in this clone: missing: pre-commit" in text
    assert "- PLG-3 claude plugin validate --strict passes: skipped (" in text
    assert "- MAN-1 CLAUDE.md holds only what Claude cannot infer from the code (" in text


def test_validate_skipped_is_manual_not_scored(repo):
    repo.json(".claude-plugin/plugin.json", {"name": "p", "version": "1.0.0"})
    results = audit.audit(repo.root, run_validate=False)
    assert {r.id: r.status for r in results}["PLG-3"] == "manual"
    _, scored, _ = audit.score(results)
    assert scored == sum(r.status in ("pass", "fail") for r in results)


def test_manual_items_never_count(repo):
    results = audit.audit(repo.root, run_validate=False)
    manual = [r for r in results if r.status == "manual"]
    assert len(manual) >= 4
    _, scored, _ = audit.score(results)
    assert scored == len(results) - len(manual) - sum(r.status == "n/a" for r in results)


def test_frontmatter_parser():
    meta = audit.parse_frontmatter(
        "---\nname: a\ndescription: Says: things\ntools: [Read, Grep]\nflag: true\n---\n")
    assert meta == {"name": "a", "description": "Says: things", "tools": ["Read", "Grep"],
                    "flag": True}
    assert audit.parse_frontmatter("no frontmatter") is None


def test_cli_min_score_exit_code(repo, capsys):
    assert audit.main([str(repo.root), "--no-validate", "--min-score", "100"]) == 1
    assert audit.main([str(repo.root), "--no-validate", "--json"]) == 0
    assert '"score"' in capsys.readouterr().out


def test_toolkit_scores_100_on_itself():
    results = audit.audit(ROOT, run_validate=False)
    failing = [f"{r.id}: {r.detail}" for r in results if r.status == "fail"]
    assert not failing, failing


def test_git2_fails_outside_a_git_repo(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    (tmp_path / "CLAUDE.md").write_text("# notes\n", encoding="utf-8")
    results = audit.audit(tmp_path, run_validate=False)
    r = {x.id: x for x in results}["GIT-2"]
    assert r.status == "fail" and "git init" in r.detail
    assert audit.score(results)[2] < 100


def test_git2_passes_in_a_git_repo(repo):
    assert repo.results()["GIT-2"].status == "pass"
