"""Templates: copied under their real names they pass the audit's memory and settings checks."""

import json
import shutil

from conftest import PLUGIN_ROOT
from test_manifests import PUSH_FORMS

TEMPLATES = PLUGIN_ROOT / "templates"
REAL_NAMES = {
    "CLAUDE.md.template": "CLAUDE.md",
    "AGENTS.md.template": "AGENTS.md",
    "CLAUDE.local.md.example": "CLAUDE.local.md",
    "gitignore.template": ".gitignore",
    "claude/settings.json.template": ".claude/settings.json",
    "claude/rules/testing.md.template": ".claude/rules/testing.md",
    "pre-commit-config.yaml.template": ".pre-commit-config.yaml",
}


def template_files():
    return sorted(p.relative_to(TEMPLATES).as_posix() for p in TEMPLATES.rglob("*") if p.is_file())


def test_every_template_has_a_real_name():
    assert template_files() == sorted(REAL_NAMES)


def test_no_live_files_under_templates():
    # A real CLAUDE.md, AGENTS.md or .gitignore here would load as rules or ignore files.
    assert all(p.suffix in (".template", ".example") for p in TEMPLATES.rglob("*") if p.is_file())


def test_templates_are_ascii():
    bad = [rel for rel in template_files() if any(b > 127 for b in (TEMPLATES / rel).read_bytes())]
    assert not bad, bad


def test_agents_template_has_the_engineering_standard():
    # plan-reviewer and the dev skill judge plans against this section by its heading.
    text = (TEMPLATES / "AGENTS.md.template").read_text(encoding="utf-8")
    standard = text.split("\n## Engineering standard\n", 1)[1].split("\n## ", 1)[0]
    assert "simplest design" in standard and "not for taste" in standard


def test_set_up_repo_passes_memory_and_settings_checks(repo):
    for template, real in REAL_NAMES.items():
        target = repo.root / real
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(TEMPLATES / template, target)
    results = repo.results()
    wanted = [f"MEM-{n}" for n in range(1, 8)] + [f"SET-{n}" for n in range(1, 5)]
    failing = {rid: results[rid].detail for rid in wanted if results[rid].status != "pass"}
    assert not failing, failing


def test_settings_template_denies_secrets_but_not_the_example():
    from conftest import audit

    deny = json.loads((TEMPLATES / "claude/settings.json.template").read_text(
        encoding="utf-8"))["permissions"]["deny"]
    for secret in (".env", ".env.local", ".env.production.local", ".env.production"):
        assert audit._deny_covers(deny, secret), secret
    assert not audit._deny_covers(deny, ".env.example")


def test_settings_template_asks_before_commit_and_every_push_form():
    settings = json.loads((TEMPLATES / "claude/settings.json.template").read_text(encoding="utf-8"))
    ask = settings["permissions"]["ask"]
    for tool in ("Bash", "PowerShell"):
        assert f"{tool}(git commit *)" in ask
        assert all(f"{tool}({form})" in ask for form in PUSH_FORMS)


def test_templates_hand_a_built_change_to_qa():
    gitignore = (TEMPLATES / "gitignore.template").read_text(encoding="utf-8").splitlines()
    assert "qa-results/" in gitignore
    assert "/agentic-sdlc:qa" in (TEMPLATES / "CLAUDE.md.template").read_text(encoding="utf-8")


def test_claude_template_names_the_gate_1_command_and_the_headless_qa():
    text = " ".join((TEMPLATES / "CLAUDE.md.template").read_text(encoding="utf-8").split())
    assert "`/agentic-sdlc:build-change <plan path>` as its own message" in text
    assert "`/agentic-sdlc:commit` asks \"Run QA first?\"" in text
    assert "runs `/agentic-sdlc:qa <plan path>` itself in a separate headless session" in text
    assert "When `dev` reports" not in text
