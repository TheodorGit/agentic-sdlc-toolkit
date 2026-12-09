"""This repo's own manifests and component frontmatter, checked without the Claude CLI.

claude plugin validate --strict also runs in CI, but it has a reported gap where broken
skill and agent frontmatter passes, so these checks do not rely on it.
"""

import importlib.util
import json
import re

from conftest import PLUGIN_ROOT, ROOT, audit

PLUGIN = json.loads((PLUGIN_ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
MARKET = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
AGENT_FIELDS = {"name", "description", "tools", "disallowedTools", "model", "permissionMode",
                "maxTurns", "skills", "mcpServers", "hooks", "memory", "effort", "isolation",
                "omitClaudeMd", "background", "color", "initialPrompt"}
SKILL_FIELDS = {"name", "description", "when_to_use", "disable-model-invocation",
                "user-invocable", "allowed-tools", "disallowed-tools", "context", "agent",
                "model", "paths", "hooks",
                "argument-hint", "license", "compatibility", "metadata"}


def test_plugin_manifest():
    assert audit.PLUGIN_NAME.match(PLUGIN["name"])
    assert not PLUGIN["name"].startswith(audit.RESERVED_PLUGIN_PREFIXES)
    assert audit.SEMVER.match(PLUGIN["version"])
    assert PLUGIN["description"] and PLUGIN["author"]["name"]


def test_marketplace_lists_this_plugin():
    assert MARKET["owner"]["name"]
    [entry] = MARKET["plugins"]
    assert entry["name"] == PLUGIN["name"]
    assert (ROOT / entry["source"]).resolve() == PLUGIN_ROOT.resolve()


def test_manifest_dirs_hold_only_manifests():
    assert sorted(p.name for p in (ROOT / ".claude-plugin").iterdir()) == ["marketplace.json"]
    assert sorted(p.name for p in (PLUGIN_ROOT / ".claude-plugin").iterdir()) == ["plugin.json"]


def test_plugin_ships_no_dev_files():
    shipped = {p.name for p in PLUGIN_ROOT.iterdir()}
    assert not shipped & {"CLAUDE.md", "tests", ".venv", ".git", "pyproject.toml"}


def test_agent_frontmatter():
    agents = sorted((PLUGIN_ROOT / "agents").glob("*.md"))
    assert agents
    for path in agents:
        meta = audit.parse_frontmatter(path.read_text(encoding="utf-8"))
        assert meta, f"{path.name}: no frontmatter"
        assert meta["name"] == path.stem
        assert set(meta) <= AGENT_FIELDS, f"{path.name}: unknown {set(meta) - AGENT_FIELDS}"
        assert len(meta["description"]) > 40


def test_skill_frontmatter():
    skills = sorted((PLUGIN_ROOT / "skills").glob("*/SKILL.md"))
    assert skills
    for path in skills:
        meta = audit.parse_frontmatter(path.read_text(encoding="utf-8"))
        assert meta, f"{path}: no frontmatter"
        assert meta.get("name", path.parent.name) == path.parent.name
        assert set(meta) <= SKILL_FIELDS, f"{path}: unknown {set(meta) - SKILL_FIELDS}"
        assert len(meta["description"]) > 40


def test_hooks_json_is_wired_to_tested_scripts():
    hooks = json.loads((PLUGIN_ROOT / "hooks/hooks.json").read_text(encoding="utf-8"))
    assert hooks["hooks"], "hooks.json needs the top-level 'hooks' wrapper"
    results = {r.id: r for r in audit.check_hooks(audit.Repo(ROOT))}
    assert results["HK-1"].status == audit.PASS, results["HK-1"].detail
    assert results["HK-2"].status == audit.PASS, results["HK-2"].detail
    for event, text, base in audit._hook_commands(audit.Repo(ROOT)):
        for ref in audit.SCRIPT_REF.findall(text):
            assert audit._resolve_script(audit.Repo(ROOT), base, ref).is_file(), (event, ref)


PUSH_FORMS = ("git push", "git push *", "git -C * push", "git -C * push *")


def test_settings_json_is_valid():
    settings = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
    assert "Bash(git commit *)" in settings["permissions"]["ask"]  # a human approves each commit


def test_every_push_form_asks_first():
    settings = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
    ask = settings["permissions"]["ask"]
    missing = [f"{tool}({form})" for tool in ("Bash", "PowerShell") for form in PUSH_FORMS
               if f"{tool}({form})" not in ask]
    assert not missing, f"push must ask first; missing ask rules: {missing}"


def test_commit_skill_is_human_triggered_only():
    # Not named ship: the built-in /ship pushes, so typing /ship must never mean this skill.
    assert not (PLUGIN_ROOT / "skills/ship").exists()
    text = (PLUGIN_ROOT / "skills/commit/SKILL.md").read_text(encoding="utf-8")
    meta = audit.parse_frontmatter(text)
    assert meta["disable-model-invocation"] is True  # it commits, so only a person starts it
    assert "push" not in str(meta["allowed-tools"])
    body = text.split("---", 2)[2]
    assert "/security-review" in body and "git remote set-head origin" in body


def test_docs_updater_edits_but_never_runs_commands():
    meta = audit.parse_frontmatter((PLUGIN_ROOT / "agents/docs-updater.md").read_text(
        encoding="utf-8"))
    tools = set(audit.tool_names(meta["tools"]))
    assert {"Edit", "Write"} <= tools
    assert not tools & {"Bash", "PowerShell", "NotebookEdit"}
    assert "review" not in meta["name"]  # it writes, so it must not count as a reviewer (AGT-4)


def test_docs_setup_copies_the_check_with_one_exact_command():
    text = (PLUGIN_ROOT / "skills/docs-setup/SKILL.md").read_text(encoding="utf-8")
    allowed = str(audit.parse_frontmatter(text)["allowed-tools"])
    command = 'cp "${CLAUDE_SKILL_DIR}/scripts/docs_check.py" scripts/docs_check.py'
    assert f"Bash({command})" in allowed and command in text.split("---", 2)[2]
    assert "Write" not in allowed and "Bash(cp *)" not in allowed


def _components():
    paths = sorted((PLUGIN_ROOT / "agents").glob("*.md"))
    paths += sorted((PLUGIN_ROOT / "skills").glob("*/SKILL.md"))
    return [(p, audit.parse_frontmatter(p.read_text(encoding="utf-8"))) for p in paths]


def test_descriptions_are_in_third_person():
    # Anthropic's skill authoring guide: "Always write in third person."
    bad = [f"{p.parent.name}/{p.name}: {meta['description'].split()[0]}"
           for p, meta in _components() if not meta["description"].split()[0].endswith("s")]
    assert not bad, bad


def test_model_per_job():
    # Planning and review run on Opus, execution on Sonnet, whatever model the session uses.
    models = {(p.parent.name if p.name == "SKILL.md" else p.stem): meta.get("model")
              for p, meta in _components()}
    assert {name: models[name] for name in ("plan-reviewer", "rules-reviewer", "verifier",
                                            "docs-updater")} == {
        "plan-reviewer": "opus", "rules-reviewer": "opus", "verifier": "sonnet",
        "docs-updater": "sonnet"}
    assert all(models[name] == "opus" for name in ("dev", "spec", "small-change", "qa",
                                                   "test-change", "plan-change"))
    assert models["build-change"] == "sonnet"  # it executes a plan already approved


def test_skill_script_commands_are_allowed_in_both_shells():
    # Claude on Windows may run the same python command with the Bash or the PowerShell tool.
    for path, meta in _components():
        allowed = [a.strip() for a in str(meta.get("allowed-tools", "")).split("), ")]
        for entry in allowed:
            if entry.startswith("Bash(python") and "${CLAUDE_SKILL_DIR}" in entry:
                twin = "PowerShell(" + entry[len("Bash("):]
                assert any(a.rstrip(")") == twin.rstrip(")") for a in allowed), (path, entry)


def test_audit_skill_only_runs_its_own_script_and_never_edits():
    meta = audit.parse_frontmatter((PLUGIN_ROOT / "skills/audit/SKILL.md").read_text(
        encoding="utf-8"))
    allowed, disallowed = str(meta["allowed-tools"]), str(meta["disallowed-tools"])
    assert 'Bash(python "${CLAUDE_SKILL_DIR}/scripts/audit.py" *)' in allowed
    assert "Bash(python *)" not in allowed and "Write" not in allowed
    assert {"Edit", "Write", "NotebookEdit"} <= {t.strip() for t in disallowed.split(",")}


def test_spec_and_plan_reviewer_use_the_same_labels():
    # The spec skill tells the plan what to write; plan-reviewer checks for the same strings.
    files = ["skills/spec/SKILL.md", "skills/plan-change/SKILL.md", "agents/plan-reviewer.md",
             "templates/CLAUDE.md.template"]
    texts = {f: (PLUGIN_ROOT / f).read_text(encoding="utf-8") for f in files}
    labels = ("Spec:", "## Coverage", "UI contract", "Acceptance criteria", "AC-1", "UI-1")
    missing = [(f, label) for f, text in texts.items() for label in labels if label not in text]
    assert not missing, missing


def test_commit_adds_alone_and_skips_staged_rename_old_paths():
    # `git add` fails on a staged rename's old path, and a commit run after a failed add holds
    # only what was staged before, not the approved change.
    body = (PLUGIN_ROOT / "skills/commit/SKILL.md").read_text(encoding="utf-8").split("---", 2)[2]

    def section(n):
        return " ".join(body.split(f"## {n}.", 1)[1].split("\n## ", 1)[0].split())

    collect, step7 = section(2), section(8)
    assert "`R` in the index column" in collect and "only the new path goes in" in collect
    assert "never joined with `;` or `&&`" in step7
    assert "on its own. If it exits non-zero, stop" in step7
    assert "Never run `git commit` after a failed `git add`" in step7


def test_commit_home_folder_pattern():
    text = (PLUGIN_ROOT / "skills/commit/SKILL.md").read_text(encoding="utf-8")
    pattern = re.compile(re.search(r"\(pattern\s+`([^`]+)`\)", text).group(1), re.I)
    for hit in (r"C:\Users\a", "/home/a", "~/.claude", r"~\x", "$HOME/x", r"%USERPROFILE%\x"):
        assert pattern.search(hit), hit
    for clean in ("docs/plans/x.md", "<toolkit>/plugins"):
        assert not pattern.search(clean), clean


def _docs_section(text):
    return text.split("\n## Docs\n", 1)[1].split("\n## ", 1)[0]


def test_agents_template_names_doc_kinds():
    text = (PLUGIN_ROOT / "templates/AGENTS.md.template").read_text(encoding="utf-8")
    [intent] = [b for b in _docs_section(text).split("\n- ") if "Intent docs" in b]
    assert "`docs/spec/`" in intent and "`docs/plans/`" in intent
    assert "Code, comments and reference docs state what is true now" in text


def test_every_doc_has_a_kind():
    named = re.findall(r"`([^`]+)`", _docs_section((ROOT / "AGENTS.md").read_text(
        encoding="utf-8")))
    missing = [str(ROOT / n) for n in named if not (ROOT / n).exists()]
    assert not missing, f"AGENTS.md ## Docs names paths that do not exist: {missing}"
    docs = [p.relative_to(ROOT).as_posix() for p in (ROOT / "docs").rglob("*.md")]
    unsorted = [d for d in docs if d not in named
                and not any(n.endswith("/") and d.startswith(n) for n in named)]
    assert not unsorted, f"add these to a kind in AGENTS.md ## Docs: {unsorted}"


def test_rules_reviewer_reads_specs_and_plans_as_targets():
    text = (PLUGIN_ROOT / "agents/rules-reviewer.md").read_text(encoding="utf-8")
    grading = text.split("## Grading", 1)[1].split("\n## ", 1)[0]
    assert "`docs/spec/`" in grading and "`docs/plans/`" in grading


def test_rule_readers_start_without_claude_md():
    # A subagent's CLAUDE.md copy is the one loaded at session start; these read the files.
    for name in ("rules-reviewer", "plan-reviewer", "verifier"):
        meta = audit.parse_frontmatter((PLUGIN_ROOT / f"agents/{name}.md").read_text(
            encoding="utf-8"))
        assert meta.get("omitClaudeMd") is True, name
    text = (PLUGIN_ROOT / "agents/rules-reviewer.md").read_text(encoding="utf-8")
    assert "with the Read tool, in every review" in text and "(read: " in text


MCP_PREFIX = "mcp__plugin_agentic-sdlc_playwright"
# Tools that send local files out, run code or reach past the page always ask first.
MCP_ALWAYS_ASK = ("browser_file_upload", "browser_evaluate", "browser_run_code",
                  "browser_install", "browser_drop")


def test_playwright_mcp_server_is_pinned_headless_and_isolated():
    config = json.loads((PLUGIN_ROOT / ".mcp.json").read_text(encoding="utf-8"))
    [(name, server)] = config["mcpServers"].items()
    assert name == "playwright" and server["command"] == "npx"
    [package] = [a for a in server["args"] if a.startswith("@playwright/mcp")]
    assert re.fullmatch(r"@playwright/mcp@\d+\.\d+\.\d+", package), package
    assert {"--headless", "--isolated"} <= set(server["args"])


def test_skills_preapprove_only_named_browser_tools():
    for path, meta in _components():
        entries = [e.strip() for e in str(meta.get("allowed-tools", "")).split(",")]
        mcp = [e for e in entries if e.startswith("mcp__")]
        assert all(e.startswith(MCP_PREFIX + "__browser_") for e in mcp), (path, mcp)
        assert not [e for e in mcp if "*" in e or any(t in e for t in MCP_ALWAYS_ASK)], (
            path, mcp)
        assert MCP_PREFIX not in entries, path  # the whole server


def test_browser_skill_never_preapproves_edits():
    meta = audit.parse_frontmatter((PLUGIN_ROOT / "skills/e2e-suite/SKILL.md").read_text(
        encoding="utf-8"))
    allowed = {e.strip() for e in str(meta["allowed-tools"]).split(",")}
    assert not allowed & {"Edit", "Write", "NotebookEdit"}


def test_no_agent_gets_browser_tools():
    for path, meta in _components():
        if path.parent.name == "agents":
            assert "mcp__" not in str(meta.get("tools", "")), path.name


DEV = PLUGIN_ROOT / "skills/dev"
PLAN_CHANGE = PLUGIN_ROOT / "skills/plan-change"
BUILD_CHANGE = PLUGIN_ROOT / "skills/build-change"
PLAN_CHECK = '"${CLAUDE_SKILL_DIR}/scripts/plan_check.py"'
APPROVAL_HOOK = 'python "${CLAUDE_PLUGIN_ROOT}/hooks/plan_approval.py"'
QA_RUN = ('claude -p "/agentic-sdlc:qa <plan path>" --plugin-dir "${CLAUDE_PLUGIN_ROOT}" '
          "--max-turns 100 --allowedTools Read Glob Grep Skill Agent Edit Write Bash "
          "--disallowedTools AskUserQuestion")
COMMIT_NEXT = "`Next: run /agentic-sdlc:commit <one-line summary>.`"
GIT_WRITES = ("git add", "git commit", "git push")


def _forbids_git_writes(body):
    # Each git write is named only in a line that forbids it.
    for command in GIT_WRITES:
        lines = [line for line in body.splitlines() if command in line]
        assert lines and all(re.search(r"\b(not|never)\b", line, re.I) for line in lines), command


def test_dev_role_skill():
    meta, raw, body = _frontmatter(DEV / "SKILL.md")
    assert meta["name"] == "dev" and meta["model"] == "opus"
    assert "disable-model-invocation" not in meta  # Claude may start it: it never commits
    assert "hooks" not in raw
    assert meta["argument-hint"] == "[task, plan path or qa-results/ report]"
    assert {e.strip() for e in str(meta["allowed-tools"]).split(",")} == {"Read", "Glob", "Grep"}
    assert meta["description"].startswith("Acts as the team's senior engineer")
    for name in ("small-change", "plan-change", "spec", "docs-setup"):
        assert f"Load `agentic-sdlc:{name}` with the Skill tool" in body, name
    for command in ("`/agentic-sdlc:build-change <plan path>`",
                    "`/agentic-sdlc:commit <one-line summary>`", "[reference.md](reference.md)",
                    "## Fixing QA findings"):
        assert command in body, command
    assert "open a new session" not in body  # QA starts at the commit or by a typed command
    fixing = body.split("## Fixing QA findings", 1)[1].split("\n## ", 1)[0]
    for kind in ("`code`", "`test`", "`criteria`", "`gap`", "agentic-sdlc:plan-change",
                 COMMIT_NEXT, "Do not run the repo's full checks", "Start no QA run"):
        assert kind in fixing, kind
    _forbids_git_writes(body)


def test_dev_reference_is_the_engineering_standard():
    text = (DEV / "reference.md").read_text(encoding="utf-8")
    titles = [re.sub(r"^\d+\.\s*", "", t.split("\n", 1)[0].strip().lower())
              for t in text.split("\n## ")[1:]]
    for name in ("understand", "design", "fit the code", "write it to be read", "errors",
                 "tests", "scope", "evidence", "answering a review"):
        assert [t for t in titles if t.startswith(name)], f"{name}: missing"
    assert len(text.splitlines()) < 200
    # CC-BY requires attribution; the owner's rule allows no book or all-rights-reserved text.
    assert "CC-BY 3.0" in text and "https://github.com/google/eng-practices" in text
    for banned in ("martinfowler", "12factor", "Software Engineering at Google"):
        assert banned not in text, banned


def test_plan_change_task_skill():
    meta, raw, body = _frontmatter(PLAN_CHANGE / "SKILL.md")
    assert meta["name"] == "plan-change" and meta["model"] == "opus"
    assert "disable-model-invocation" not in meta  # dev loads it with the Skill tool
    assert meta["argument-hint"] == "[what to build, or a docs/spec/ path]"
    allowed = {e.strip() for e in str(meta["allowed-tools"]).split(",")}
    assert allowed == {"Read", "Glob", "Grep"} | {
        f"{tool}({python} {PLAN_CHECK} *)" for tool in ("Bash", "PowerShell")
        for python in ("python", "python3")}
    assert _hook_commands_in(raw) == [APPROVAL_HOOK]
    approval = ("`Approve by typing, as its own message: /agentic-sdlc:build-change <plan path>. "
                "To change the plan, say what to change.`")
    for needle in ("agentic-sdlc:plan-reviewer", f"python {PLAN_CHECK} <plan path>", approval,
                   "AskUserQuestion", "Do not use plan mode", "end the turn"):
        assert needle in body, needle
    _forbids_git_writes(body)


def test_build_change_task_skill():
    meta, raw, body = _frontmatter(BUILD_CHANGE / "SKILL.md")
    assert meta["name"] == "build-change" and meta["model"] == "sonnet"
    assert str(meta["disable-model-invocation"]).lower() == "true"  # typing it is the approval
    assert meta["argument-hint"] == "[plan path]"
    assert {e.strip() for e in str(meta["allowed-tools"]).split(",")} == {
        "Read", "Glob", "Grep"} | {f"{tool}({python} {SIZE_CHECK_PLUGIN})" for tool in (
            "Bash", "PowerShell") for python in ("python", "python3")}
    assert _hook_commands_in(raw) == [APPROVAL_HOOK]
    # No QA run: the commit offers it. The build measures a small change and runs its own tests.
    flat_body = " ".join(body.split())
    for needle in ("${CLAUDE_PLUGIN_ROOT}/skills/dev/reference.md", f"python {SIZE_CHECK_PLUGIN}",
                   "starts `Small change:`", '"Keep the edit"',
                   "The repo's full checks run once, at the commit", COMMIT_NEXT):
        assert needle in flat_body, needle
    assert "starts no QA run" in " ".join(str(meta["description"]).split())
    for gone in ("claude -p", "run_in_background", "QA in a separate session",
                 "Stop after three QA runs"):
        assert gone not in body, gone
    assert "open a new session" not in body
    _forbids_git_writes(body)


def test_plan_approval_is_wired():
    hooks = json.loads((PLUGIN_ROOT / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]
    [entry] = hooks["UserPromptExpansion"]
    assert entry["matcher"] == "agentic-sdlc:build-change"
    [hook] = entry["hooks"]
    assert hook["command"] == APPROVAL_HOOK and hook["timeout"] == 30
    assert "plan_approval" not in json.dumps(hooks.get("PreToolUse", []))  # skill-scoped only
    assert (PLAN_CHANGE / "scripts/plan_check.py").is_file()  # the hook's one dependency
    assert not (DEV / "scripts").exists()


SMALL = PLUGIN_ROOT / "skills/small-change"
SIZE_CHECK = '"${CLAUDE_SKILL_DIR}/scripts/size_check.py"'
SIZE_CHECK_PLUGIN = '"${CLAUDE_PLUGIN_ROOT}/skills/small-change/scripts/size_check.py"'
PLAN_CHECK_PLUGIN = '"${CLAUDE_PLUGIN_ROOT}/skills/plan-change/scripts/plan_check.py"'


def test_small_change_never_commits():
    # The commit skill stays the only commit path, so the docs check, rules review and Gate 2
    # still apply.
    text = (SMALL / "SKILL.md").read_text(encoding="utf-8")
    meta = audit.parse_frontmatter(text)
    assert "disable-model-invocation" not in meta  # Claude may start it: it never commits
    assert meta.get("model") == "opus"  # it judges the size before it plans
    allowed = {e.strip() for e in str(meta["allowed-tools"]).split(",")}
    expected = {"Read", "Glob", "Grep", "Bash(git status --porcelain)",
                "PowerShell(git status --porcelain)"}
    expected |= {f"{tool}({python} {SIZE_CHECK} *)" for tool in ("Bash", "PowerShell")
                 for python in ("python", "python3")}
    expected |= {f"{tool}({python} {PLAN_CHECK_PLUGIN} *)" for tool in ("Bash", "PowerShell")
                 for python in ("python", "python3")}
    assert allowed == expected
    assert not [e for e in allowed if re.search(r"\b(add|commit|push)\b", e)]
    body = text.split("---", 2)[2]
    assert "/agentic-sdlc:commit" in body and f"python {SIZE_CHECK}" in body
    _forbids_git_writes(body)


def test_small_change_reads_the_engineering_standard_before_planning():
    text = (SMALL / "SKILL.md").read_text(encoding="utf-8")
    step = text.split("## 4. Write the short plan", 1)[1].split("\n## ", 1)[0]
    plan_check = step.index("plan_check.py")
    for needle in ("${CLAUDE_PLUGIN_ROOT}/skills/dev/reference.md", "`AGENTS.md`", "`CLAUDE.md`"):
        assert -1 < step.find(needle) < plan_check, needle


def test_small_change_writes_a_short_plan_and_stops_at_gate_1():
    _, raw, body = _frontmatter(SMALL / "SKILL.md")
    assert _hook_commands_in(raw) == [APPROVAL_HOOK]  # no code edit before the approval
    approval = ("`Approve by typing, as its own message: /agentic-sdlc:build-change <plan path>. "
                "To change the plan, say what to change.`")
    flat_body = " ".join(body.split())
    for needle in ("`Small change: <n> code files, ~<n> lines, no always-too-big item.`",
                   "Write the short plan", "`docs/plans/<slug>.md`",
                   f"python {PLAN_CHECK_PLUGIN} <plan path>",
                   "agentic-sdlc:plan-reviewer", approval, "end the turn", '"Short plan"',
                   '"Full plan (plan-change)"',
                   "load `agentic-sdlc:plan-change` with the Skill tool",
                   "Offer no slices", "write no `QA:` entry", "## Sources"):
        assert needle in flat_body, needle
    for gone in ("make the smallest edit", "Make the change", "Later:", "Split it"):
        assert gone not in body, gone


def test_small_change_description_is_broad():
    meta, _, _ = _frontmatter(SMALL / "SKILL.md")
    description = " ".join(str(meta["description"]).split())
    assert "any fix or change that might be small" in description
    assert "sends anything bigger to plan-change" in description
    assert "ask the user before starting" not in description


def test_dev_routes_a_possibly_small_change_without_asking():
    body = (DEV / "SKILL.md").read_text(encoding="utf-8")
    assert "without asking the person first" in body
    assert "ask the person rather than guess" not in body


def test_commit_offers_qa_before_collecting_the_change():
    text = (PLUGIN_ROOT / "skills/commit/SKILL.md").read_text(encoding="utf-8")
    step = " ".join(text.split("## 1. Offer QA", 1)[1].split("\n## ", 1)[0].split())
    for needle in ("git status --porcelain=v1 --branch --untracked-files=all",
                   'python "${CLAUDE_SKILL_DIR}/scripts/qa_fresh.py"', "Exit 0",
                   "Exit 2: an error. Stop and show it.", '"Run QA first?"',
                   '"Run QA (separate session)"', '"Skip QA"', QA_RUN, "run_in_background",
                   "line 1 is `Plan: <plan path>`", "`Next: run /agentic-sdlc:dev <report path>.`",
                   "QA tests against a plan; to test anyway, type /agentic-sdlc:qa in a new "
                   "session", "`QA:` entry"):
        assert needle in step, needle
    assert step.index("qa_fresh.py") < step.index("Run QA first?")
    assert "QA: skipped by the person" in text
    assert "do not run it again" in " ".join(text.split("## 4. Run the checks", 1)[1].split())


def test_no_component_points_to_the_build_changes_removed_qa_section():
    hits = [p.relative_to(PLUGIN_ROOT).as_posix() for p in PLUGIN_ROOT.rglob("*")
            if p.suffix in (".md", ".json", ".py") and p.is_file()
            and "QA in a separate session" in p.read_text(encoding="utf-8")]
    assert hits == []


def test_small_change_limit_line_matches_template():
    spec = importlib.util.spec_from_file_location("size_check", SMALL / "scripts/size_check.py")
    size_check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(size_check)
    template = (PLUGIN_ROOT / "templates/AGENTS.md.template").read_text(encoding="utf-8")
    [line] = [x for x in template.splitlines() if "Small change limit:" in x]
    match = size_check.PATTERN.search(line)
    assert match, line
    assert (int(match.group(1)), int(match.group(2))) == (size_check.DEFAULT_FILES,
                                                          size_check.DEFAULT_LINES)


def test_every_component_has_a_best_practices_row():
    rows = [line for line in (ROOT / "docs/BEST_PRACTICES.md").read_text(
        encoding="utf-8").splitlines() if line.startswith("|")]
    names = [p.stem if p.parent.name == "agents" else p.parent.name for p, _ in _components()]
    names += [p.stem for p in sorted((PLUGIN_ROOT / "hooks").glob("*.py"))]
    forms = ("`{}`", "`{}.py`", "`/agentic-sdlc:{}`")
    missing = [n for n in names if not any(f.format(n) in row for row in rows for f in forms)]
    assert not missing, f"no docs/BEST_PRACTICES.md row names: {missing}"


def test_every_best_practice_row_names_an_enforcer():
    # AGENTS.md: a practice gets a row only when something enforces it; "manual" alone is not.
    rows = [line for line in (ROOT / "docs/BEST_PRACTICES.md").read_text(
        encoding="utf-8").splitlines() if line.startswith("| ") and not line.startswith(
            "| Practice ")]
    bare = [row for row in rows if row.rstrip(" |").rsplit("|", 1)[1].strip().lower()
            in ("", "manual")]
    assert rows and not bare, bare


def test_component_plans_have_a_sources_section():
    component = re.compile(r"plugins/agentic-sdlc/(agents|skills|hooks)/")
    missing = [p.name for p in sorted((ROOT / "docs/plans").glob("*.md"))
               if component.search(text := p.read_text(encoding="utf-8"))
               and not re.search(r"^## Sources\s*$", text, re.MULTILINE)]
    assert not missing, f"plans that change a component need ## Sources (AGENTS.md): {missing}"


def test_plan_reviewer_checks_sources():
    text = (PLUGIN_ROOT / "agents/plan-reviewer.md").read_text(encoding="utf-8")
    tools = set(audit.tool_names(audit.parse_frontmatter(text)["tools"]))
    assert "WebFetch" in tools and not tools & audit.WRITE_TOOLS
    assert "## Sources" in text and "copied exactly" in text
    # Read plus WebFetch can carry file contents out in a URL; the per-domain prompt stays on.
    for path in (ROOT / ".claude/settings.json",
                 PLUGIN_ROOT / "templates/claude/settings.json.template"):
        allow = json.loads(path.read_text(encoding="utf-8"))["permissions"].get("allow", [])
        assert not {"WebFetch", "WebFetch(domain:*)"} & set(allow), path.name


QA = PLUGIN_ROOT / "skills/qa"
TEST_CHANGE = PLUGIN_ROOT / "skills/test-change"
SCOPE_HOOK = 'python "${CLAUDE_PLUGIN_ROOT}/hooks/qa_write_scope.py"'
GATE_HOOK = 'python "${CLAUDE_PLUGIN_ROOT}/hooks/qa_report_gate.py"'


def _frontmatter(path):
    text = path.read_text(encoding="utf-8")
    raw, body = text.split("\n---", 1)
    return audit.parse_frontmatter(text), raw, body


def _hook_commands_in(raw):
    assert "PreToolUse:" in raw
    assert re.search(r"matcher:\s*[\"']?Write\|Edit\|NotebookEdit[\"']?\s*$", raw, re.M)
    return re.findall(r"command:\s*(python .+?)\s*$", raw, re.M)


def test_qa_role_skill():
    meta, raw, body = _frontmatter(QA / "SKILL.md")
    assert meta["name"] == "qa" and meta["model"] == "opus"
    assert str(meta["disable-model-invocation"]).lower() == "true"
    assert meta["argument-hint"] == "[task, or a plan path]"
    assert {e.strip() for e in str(meta["allowed-tools"]).split(",")} == {"Read", "Glob", "Grep"}
    assert _hook_commands_in(raw) == [SCOPE_HOOK]
    for needle in ("test-change", "e2e-suite", "reference.md"):
        assert needle in body, needle


def test_qa_reference_is_the_testing_standard():
    text = (QA / "reference.md").read_text(encoding="utf-8")
    sections = {}
    for chunk in text.split("\n## ")[1:]:
        title, _, rest = chunk.partition("\n")
        sections[re.sub(r"^\d+\.\s*", "", title.strip().lower())] = rest
    for name in ("criteria review", "risk analysis", "techniques", "level", "judging a test"):
        assert [title for title in sections if title.startswith(name)], f"{name}: missing"
    # Owner rule: the testing standard is written in this repo's own words, quoting no book.
    assert "Google" not in text and "abseil" not in text
    assert len(text.splitlines()) < 200


def test_test_change_task_skill():
    meta, raw, body = _frontmatter(TEST_CHANGE / "SKILL.md")
    assert meta["name"] == "test-change" and meta["model"] == "opus"
    assert "disable-model-invocation" not in meta  # qa loads it with the Skill tool
    assert meta["argument-hint"] == "[plan path]"
    git = ("git status --porcelain --untracked-files=all", "git diff HEAD")
    assert {e.strip() for e in str(meta["allowed-tools"]).split(",")} == {
        "Read", "Glob", "Grep", *(f"{tool}({cmd})" for tool in ("Bash", "PowerShell")
                                  for cmd in git)}
    assert _hook_commands_in(raw) == [SCOPE_HOOK, GATE_HOOK]
    assert "${CLAUDE_PLUGIN_ROOT}/skills/qa/reference.md" in body
    assert ("`Next, in the Dev session: /agentic-sdlc:dev <qa.md path>, then "
            "/agentic-sdlc:commit.`") in body


def test_qa_hooks_run_only_where_a_qa_skill_ran():
    hooks = json.loads((PLUGIN_ROOT / "hooks/hooks.json").read_text(encoding="utf-8"))
    text = json.dumps(hooks)
    assert "qa_write_scope" not in text and "qa_report_gate" not in text
    for name in ("qa_write_scope.py", "qa_report_gate.py"):
        assert (PLUGIN_ROOT / "hooks" / name).is_file()
    assert (TEST_CHANGE / "scripts/qa_check.py").is_file()  # the report gate's one dependency
