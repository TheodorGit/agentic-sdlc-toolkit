"""This repo's own manifests and component frontmatter, checked without the Claude CLI.

claude plugin validate --strict also runs in CI, but it has a reported gap where broken
skill and agent frontmatter passes, so these checks do not rely on it.
"""

import json

from conftest import PLUGIN_ROOT, ROOT, audit

PLUGIN = json.loads((PLUGIN_ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
MARKET = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
AGENT_FIELDS = {"name", "description", "tools", "disallowedTools", "model", "permissionMode",
                "maxTurns", "skills", "mcpServers", "hooks", "memory", "effort", "isolation",
                "omitClaudeMd", "background", "color", "initialPrompt"}
SKILL_FIELDS = {"name", "description", "when_to_use", "disable-model-invocation",
                "user-invocable", "allowed-tools", "context", "agent", "model", "paths",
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


def test_settings_json_is_valid():
    settings = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
    assert settings["attribution"] == {"commit": "", "pr": ""}
