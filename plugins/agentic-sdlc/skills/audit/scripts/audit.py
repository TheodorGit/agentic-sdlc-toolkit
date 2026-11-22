"""Score a repository against Claude Code best practices. Standard library only."""

from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path, PureWindowsPath

DOCS = "https://code.claude.com/docs/en/"
PASS, FAIL, NA, MANUAL = "pass", "fail", "n/a", "manual"

CLAUDE_MD_MAX_LINES = 200
SKILL_MD_MAX_LINES = 500
SKILL_LISTING_MAX_CHARS = 1536
WRITE_TOOLS = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit", "Bash", "PowerShell"})
PLUGIN_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
RESERVED_PLUGIN_PREFIXES = ("claude-", "anthropic-")
SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
SCRIPT_REF = re.compile(r"[\w./\\${}:\"-]+\.(?:py|sh|js|mjs|cjs|ps1)\b")
SKIP_DIRS = frozenset({".git", ".venv", "venv", "node_modules", "__pycache__", ".tox"})
DOCS_CHECK = Path(__file__).resolve().parents[2] / "docs-setup" / "scripts" / "docs_check.py"
DOCS_CHECK_COPY = "scripts/docs_check.py"
PRE_COMMIT_CONFIG = ".pre-commit-config.yaml"

MANUAL_CHECKS = [
    ("MAN-1", "Memory", "CLAUDE.md holds only what Claude cannot infer from the code",
     "best-practices"),
    ("MAN-2", "Workflow", "Plans are reviewed before building, and results are verified "
     "with command output", "best-practices"),
    ("MAN-3", "Security", "Plugins and MCP servers are reviewed before they are installed",
     "security"),
    ("MAN-4", "Security", "Untrusted code runs in the sandbox, a devcontainer or a VM",
     "security"),
]


@dataclass
class Result:
    id: str
    area: str
    title: str
    status: str
    detail: str = ""
    source: str = ""


def parse_frontmatter(text: str) -> dict | None:
    """Parse the simple YAML subset used in agent, skill and rule frontmatter."""
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    data: dict = {}
    key = None
    for raw in text[3:end].splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if raw[0] in " \t" and key is not None:
            item = raw.strip()
            if item.startswith("- "):
                if not isinstance(data[key], list):
                    data[key] = []
                data[key].append(_scalar(item[2:]))
            elif isinstance(data[key], str):
                data[key] = f"{data[key]} {item}".strip()
            continue
        name, sep, value = raw.partition(":")
        if not sep:
            continue
        key = name.strip()
        value = value.strip()
        if value in ("", "|", ">", "|-", ">-"):
            data[key] = ""
        elif value.startswith("[") and value.endswith("]"):
            data[key] = [_scalar(v) for v in value[1:-1].split(",") if v.strip()]
        else:
            data[key] = _scalar(value)
    return data


def _scalar(value: str):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    if value.lower() in ("true", "false"):
        return value.lower() == "true"
    return value


def tool_names(value) -> list[str]:
    items = value if isinstance(value, list) else str(value or "").split(",")
    return [str(item).split("(")[0].strip() for item in items if str(item).strip()]


class Repo:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.is_git = self._git("rev-parse", "--is-inside-work-tree").stdout.strip() == "true"
        self.plugin_roots = [p.parent.parent for p in self.files("**/.claude-plugin/plugin.json")]
        self.marketplace = self.root / ".claude-plugin" / "marketplace.json"
        self._test_text: str | None = None

    def _git(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(self.root), *args],
                              capture_output=True, text=True)

    def ignored(self, rel: str) -> bool:
        # Only the repo's own ignore rules protect every clone; the user's global excludes
        # file (default ~/.config/git/ignore) exists on this machine alone.
        return self._git("-c", "core.excludesFile=", "check-ignore", "-q", rel).returncode == 0

    def tracked(self, rel: str) -> bool:
        return self._git("ls-files", "--error-unmatch", rel).returncode == 0

    def text(self, rel: str) -> str:
        return (self.root / rel).read_text(encoding="utf-8")

    def rel(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    def files(self, pattern: str) -> list[Path]:
        return sorted(p for p in self.root.glob(pattern)
                      if not SKIP_DIRS.intersection(p.relative_to(self.root).parts))

    def json(self, rel: str):
        return json.loads(self.text(rel))


def _has_test(repo: Repo, stem: str) -> bool:
    """True if any test_*.py file in the repo mentions the script's file stem."""
    if repo._test_text is None:
        repo._test_text = "\n".join(p.read_text(encoding="utf-8", errors="ignore")
                                    for p in repo.files("**/test_*.py"))
    return stem in repo._test_text


def _committable(repo: Repo, rel: str) -> tuple[str, str]:
    if not repo.is_git:
        return NA, "not a git repository"
    if repo.ignored(rel):
        return FAIL, f"{rel} is git-ignored, so it cannot be shared"
    return PASS, "tracked" if repo.tracked(rel) else "not ignored (untracked yet)"


def check_memory(repo: Repo) -> list[Result]:
    src = DOCS + "memory"
    out = []
    claude_rel = next((r for r in ("CLAUDE.md", ".claude/CLAUDE.md")
                       if (repo.root / r).is_file()), None)
    out.append(Result("MEM-1", "Memory", "Project CLAUDE.md exists",
                      PASS if claude_rel else FAIL, claude_rel or "no CLAUDE.md", src))
    if claude_rel:
        lines = len(repo.text(claude_rel).splitlines())
        out.append(Result("MEM-2", "Memory", f"CLAUDE.md is under {CLAUDE_MD_MAX_LINES} lines",
                          PASS if lines < CLAUDE_MD_MAX_LINES else FAIL, f"{lines} lines", src))
        status, detail = _committable(repo, claude_rel)
        out.append(Result("MEM-3", "Memory", "CLAUDE.md can be committed", status, detail, src))
    agents_md = (repo.root / "AGENTS.md").is_file()
    if agents_md and claude_rel:
        imported = re.search(r"^@(?:\./)?AGENTS\.md\s*$", repo.text(claude_rel), re.M)
        out.append(Result("MEM-4", "Memory", "CLAUDE.md imports AGENTS.md",
                          PASS if imported else FAIL,
                          "@AGENTS.md found" if imported else
                          "Claude reads AGENTS.md only via an @AGENTS.md import "
                          "when CLAUDE.md exists", src))
    if agents_md:
        status, detail = _committable(repo, "AGENTS.md")
        out.append(Result("MEM-5", "Memory", "AGENTS.md can be committed", status, detail, src))
    if repo.is_git:
        ok = repo.ignored("CLAUDE.local.md")
        out.append(Result("MEM-6", "Memory", "CLAUDE.local.md is git-ignored",
                          PASS if ok else FAIL,
                          "" if ok else "add CLAUDE.local.md to .gitignore", src))
    rules = repo.files(".claude/rules/**/*.md")
    if rules:
        bad = []
        for path in rules:
            meta = parse_frontmatter(path.read_text(encoding="utf-8"))
            if meta is not None and not meta.get("paths"):
                bad.append(repo.rel(path))
        out.append(Result("MEM-7", "Memory", "Path-scoped rules declare their paths",
                          FAIL if bad else PASS,
                          ("frontmatter without paths: " + ", ".join(bad)) if bad
                          else f"{len(rules)} rule file(s)", src))
    return out


def _deny_covers(deny: list[str], name: str) -> bool:
    for rule in deny:
        match = re.fullmatch(r"Read\((.+)\)", rule.strip())
        if not match:
            continue
        spec = match.group(1)
        for prefix in ("./", "**/", "/"):
            if spec.startswith(prefix):
                spec = spec[len(prefix):]
        if fnmatch.fnmatchcase(name, spec):
            return True
    return False


def check_settings(repo: Repo) -> list[Result]:
    src = DOCS + "settings"
    rel = ".claude/settings.json"
    if not (repo.root / rel).is_file():
        return [Result("SET-1", "Settings", "Shared .claude/settings.json exists", FAIL,
                       "no .claude/settings.json: team permissions and hooks are not shared",
                       src)]
    out = []
    try:
        settings = repo.json(rel)
    except json.JSONDecodeError as exc:
        return [Result("SET-1", "Settings", "Shared .claude/settings.json exists", FAIL,
                       f"invalid JSON: {exc}", src)]
    status, detail = _committable(repo, rel)
    out.append(Result("SET-1", "Settings", "Shared .claude/settings.json exists",
                      status if status != NA else PASS, detail, src))
    if repo.is_git:
        ok = repo.ignored(".claude/settings.local.json")
        out.append(Result("SET-2", "Settings", ".claude/settings.local.json is git-ignored",
                          PASS if ok else FAIL,
                          "" if ok else "personal overrides could be committed", src))
    deny = settings.get("permissions", {}).get("deny", [])
    covered = _deny_covers(deny, ".env") and _deny_covers(deny, ".env.local")
    # A Read deny also blocks Edit and Write, so a broad glob locks out the shared example file.
    blocks_example = _deny_covers(deny, ".env.example")
    if not covered:
        detail = ('add "Read(./.env)", "Read(./.env.local)" and the other secret .env files to '
                  "permissions.deny (not .env.example, which is shared)")
    elif blocks_example:
        detail = ("a deny rule also matches .env.example, so Claude cannot read or write the "
                  "shared example file; deny the secret .env files by name instead of a glob "
                  "such as Read(./.env.*)")
    else:
        detail = ""
    out.append(Result("SET-3", "Settings",
                      "Secrets are read-denied (.env and .env.local), .env.example is not",
                      PASS if covered and not blocks_example else FAIL, detail,
                      DOCS + "permissions"))
    plans = settings.get("plansDirectory")
    inside = False
    # A repo's settings may be written on Windows and audited elsewhere, so a Windows or
    # POSIX anchor (C:/, C:\, /, \\server) means absolute on every OS.
    if isinstance(plans, str) and plans.strip() and not PureWindowsPath(plans).anchor:
        target = (repo.root / plans).resolve()
        inside = target == repo.root or repo.root in target.parents
    out.append(Result("SET-4", "Settings", "Plan mode saves plans in the repo",
                      PASS if inside else FAIL,
                      f"plansDirectory: {plans}" if inside else
                      'add "plansDirectory": "docs/plans" (a path inside the repo), so plans '
                      "are reviewed and committed with the change instead of staying in "
                      "~/.claude/plans/", src))
    return out


def _agent_files(repo: Repo) -> list[Path]:
    files = repo.files(".claude/agents/*.md")
    for plugin in repo.plugin_roots:
        files += sorted(plugin.glob("agents/*.md"))
    return files


def check_agents(repo: Repo) -> list[Result]:
    src = DOCS + "sub-agents"
    files = _agent_files(repo)
    if not files:
        return []
    metas = {repo.rel(p): parse_frontmatter(p.read_text(encoding="utf-8")) or {}
             for p in files}

    def failing(predicate) -> list[str]:
        return [rel for rel, meta in metas.items() if not predicate(meta)]

    def result(rid: str, title: str, bad: list[str], hint: str) -> Result:
        return Result(rid, "Agents", title, FAIL if bad else PASS,
                      f"{hint}: {', '.join(bad)}" if bad else f"{len(metas)} agent(s)", src)

    reviewers = {rel: meta for rel, meta in metas.items() if "review" in str(meta.get("name"))}
    write_bad = [rel for rel, meta in reviewers.items()
                 if not meta.get("tools") or WRITE_TOOLS.intersection(tool_names(meta["tools"]))]
    out = [
        result("AGT-1", "Every agent has a name and a description",
               failing(lambda m: m.get("name") and ":" not in str(m["name"])
                       and m.get("description")), "missing or invalid"),
        result("AGT-2", "Every agent restricts its tools",
               failing(lambda m: m.get("tools") or m.get("disallowedTools")),
               "inherits every tool"),
        result("AGT-3", "Every agent sets its model explicitly",
               failing(lambda m: m.get("model")), "no model field"),
    ]
    if reviewers:
        out.append(Result("AGT-4", "Agents", "Reviewer agents have no write tools",
                          FAIL if write_bad else PASS,
                          ("write tools or unrestricted: " + ", ".join(write_bad)) if write_bad
                          else f"{len(reviewers)} reviewer(s)", src))
    return out


def _skill_dirs(repo: Repo) -> list[Path]:
    dirs = [p.parent for p in repo.files(".claude/skills/*/SKILL.md")]
    for plugin in repo.plugin_roots:
        dirs += [p.parent for p in sorted(plugin.glob("skills/*/SKILL.md"))]
    return dirs


def check_skills(repo: Repo) -> list[Result]:
    src = DOCS + "skills"
    dirs = _skill_dirs(repo)
    if not dirs:
        return []
    named, long_desc, long_file, unreferenced, py_scripts = [], [], [], [], []
    for skill in dirs:
        text = (skill / "SKILL.md").read_text(encoding="utf-8")
        meta = parse_frontmatter(text) or {}
        rel = repo.rel(skill)
        if not meta.get("description") or meta.get("name", skill.name) != skill.name:
            named.append(rel)
        listing = len(str(meta.get("description", ""))) + len(str(meta.get("when_to_use", "")))
        if listing > SKILL_LISTING_MAX_CHARS:
            long_desc.append(f"{rel} ({listing} chars)")
        if len(text.splitlines()) >= SKILL_MD_MAX_LINES:
            long_file.append(rel)
        scripts = skill / "scripts"
        if scripts.is_dir():
            unreferenced += [repo.rel(f) for f in sorted(scripts.iterdir())
                             if f.is_file() and f.name not in text]
            py_scripts += sorted(f for f in scripts.glob("*.py") if f.is_file())

    def result(rid: str, title: str, bad: list[str], hint: str) -> Result:
        return Result(rid, "Skills", title, FAIL if bad else PASS,
                      f"{hint}: {', '.join(bad)}" if bad else f"{len(dirs)} skill(s)", src)

    out = []
    if py_scripts:
        untested = [repo.rel(f) for f in py_scripts if not _has_test(repo, f.stem)]
        out.append(Result(
            "SKL-5", "Skills", "Every Python skill script has tests", FAIL if untested else PASS,
            ("no test mentions: " + ", ".join(untested) if untested
             else f"{len(py_scripts)} .py script(s)") + "; non-Python scripts are not checked",
            src))
    return [
        result("SKL-1", "Every skill has a description and a name matching its folder",
               named, "fix"),
        result("SKL-2", f"Skill descriptions fit the {SKILL_LISTING_MAX_CHARS}-character "
               "listing", long_desc, "too long"),
        result("SKL-3", f"SKILL.md files are under {SKILL_MD_MAX_LINES} lines", long_file,
               "move detail into reference files"),
        result("SKL-4", "Bundled scripts are referenced from SKILL.md", unreferenced,
               "not mentioned in SKILL.md"),
        *out,
    ]


def _hook_commands(repo: Repo) -> list[tuple[str, str, Path]]:
    """Return (event, command text, base dir) for every command hook the repo configures."""
    sources = []
    if (repo.root / ".claude/settings.json").is_file():
        try:
            sources.append((repo.json(".claude/settings.json").get("hooks", {}), repo.root))
        except json.JSONDecodeError:
            pass
    for plugin in repo.plugin_roots:
        hooks_file = plugin / "hooks" / "hooks.json"
        if hooks_file.is_file():
            sources.append((json.loads(hooks_file.read_text(encoding="utf-8")).get("hooks", {}),
                            plugin))
    commands = []
    for hooks, base in sources:
        for event, groups in hooks.items():
            for group in groups:
                for hook in group.get("hooks", []):
                    if hook.get("type", "command") == "command":
                        text = " ".join([str(hook.get("command", ""))]
                                        + [str(a) for a in hook.get("args", [])])
                        commands.append((event, text, base))
    return commands


def _resolve_script(repo: Repo, base: Path, ref: str) -> Path:
    ref = ref.strip("\"'")
    for var in ("${CLAUDE_PLUGIN_ROOT}", "$CLAUDE_PLUGIN_ROOT"):
        ref = ref.replace(var, str(base))
    for var in ("${CLAUDE_PROJECT_DIR}", "$CLAUDE_PROJECT_DIR"):
        ref = ref.replace(var, str(repo.root))
    path = Path(ref.replace("\"", ""))
    return path if path.is_absolute() else repo.root / path


def check_hooks(repo: Repo) -> list[Result]:
    src = DOCS + "hooks"
    commands = _hook_commands(repo)
    refs = [(event, ref, base) for event, text, base in commands
            for ref in SCRIPT_REF.findall(text)]
    if not refs:
        return []
    unanchored = sorted({ref for _, ref, _ in refs
                         if "CLAUDE_PROJECT_DIR" not in ref and "CLAUDE_PLUGIN_ROOT" not in ref})
    untested, loop_risk = [], []
    for event, ref, base in refs:
        script = _resolve_script(repo, base, ref)
        if not _has_test(repo, script.stem):
            untested.append(script.name)
        if event in ("Stop", "SubagentStop") and script.is_file():
            if "stop_hook_active" not in script.read_text(encoding="utf-8", errors="ignore"):
                loop_risk.append(script.name)
    out = [
        Result("HK-1", "Hooks", "Hook commands use $CLAUDE_PROJECT_DIR or ${CLAUDE_PLUGIN_ROOT}",
               FAIL if unanchored else PASS,
               ("relative script paths: " + ", ".join(unanchored)) if unanchored
               else f"{len(refs)} script reference(s)", src),
        Result("HK-2", "Hooks", "Every hook script has tests",
               FAIL if untested else PASS,
               ("no test mentions: " + ", ".join(sorted(set(untested)))) if untested else "",
               DOCS + "hooks-guide"),
    ]
    if any(event in ("Stop", "SubagentStop") for event, _, _ in refs):
        out.append(Result("HK-3", "Hooks", "Stop hooks check stop_hook_active",
                          FAIL if loop_risk else PASS,
                          ("can loop forever: " + ", ".join(loop_risk)) if loop_risk else "",
                          src))
    return out


def check_git(repo: Repo) -> list[Result]:
    title, src = "The folder is a git repository", "https://git-scm.com/docs/git-init"
    if not repo.is_git:
        return [Result("GIT-2", "Git", title, FAIL,
                       "not a git repository: run git init; MEM-3, MEM-5, MEM-6 and SET-2 check "
                       "what git ignores and are skipped until then", src)]
    return [Result("GIT-2", "Git", title, PASS, "git work tree", src), *check_git_hooks(repo)]


def check_git_hooks(repo: Repo) -> list[Result]:
    # Hooks are per-clone state that a CI checkout never has, so GIT-1 is reported, not scored.
    if not (repo.root / PRE_COMMIT_CONFIG).is_file():
        return []
    title = "Pre-commit hooks are installed in this clone"
    src = "https://pre-commit.com/#install"
    hooks_path = repo._git("config", "--get", "core.hooksPath").stdout.strip()
    if hooks_path:
        return [Result("GIT-1", "Git", title, MANUAL,
                       f"core.hooksPath is set ({hooks_path}): pre-commit install refuses while "
                       "it is; run git config --unset core.hooksPath, then pre-commit install",
                       src)]
    hooks_dir = Path(repo._git("rev-parse", "--git-path", "hooks").stdout.strip())
    if not hooks_dir.is_absolute():
        hooks_dir = repo.root / hooks_dir
    wanted = ["pre-commit"]
    if "commit-msg" in repo.text(PRE_COMMIT_CONFIG):
        wanted.append("commit-msg")
    missing = [name for name in wanted if not (hooks_dir / name).is_file()]
    detail = (f"missing: {', '.join(missing)}; run pre-commit install" if missing
              else f"installed: {', '.join(wanted)}")
    return [Result("GIT-1", "Git", title, MANUAL, detail, src)]


def _load_docs_check():
    spec = importlib.util.spec_from_file_location("agentic_sdlc_docs_check", DOCS_CHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_docs(repo: Repo) -> list[Result]:
    src = "agentic-sdlc docs-setup skill"
    out = []
    flows = repo.root / "docs" / "flows"
    if flows.is_dir():
        parse_files = _load_docs_check().parse_files
        problems, docs = [], repo.files("docs/flows/*.md")
        for path in docs:
            rel = repo.rel(path)
            try:
                entries = parse_files(path.read_text(encoding="utf-8"))
            except UnicodeDecodeError:
                problems.append(f"{rel}: not UTF-8")
                continue
            if not entries:
                problems.append(f"{rel}: no entries in a '## Files' section")
            gone = [e for e in entries if not any(ch in e for ch in "*?[")
                    and not (repo.root / e).exists()]
            if gone:
                problems.append(f"{rel}: missing {', '.join(gone)}")
        out.append(Result("DOC-1", "Docs", "Flow docs list existing files",
                          FAIL if problems else PASS,
                          "; ".join(problems) or f"{len(docs)} flow doc(s)", src))
    copy = repo.root / DOCS_CHECK_COPY
    config = repo.root / PRE_COMMIT_CONFIG
    referenced = config.is_file() and DOCS_CHECK_COPY in repo.text(PRE_COMMIT_CONFIG)
    if copy.is_file() or referenced:
        title = "The copied docs check matches the plugin's"
        if not copy.is_file():
            status, detail = FAIL, (f"{PRE_COMMIT_CONFIG} runs {DOCS_CHECK_COPY}, which is "
                                    "missing, so every commit fails; re-run docs-setup")
        else:
            # git may check the copy out with CRLF line endings on Windows
            same = (copy.read_bytes().replace(b"\r\n", b"\n")
                    == DOCS_CHECK.read_bytes().replace(b"\r\n", b"\n"))
            status, detail = ((PASS, "identical") if same else
                              (FAIL, f"{DOCS_CHECK_COPY} differs from the plugin's copy; "
                               "re-run docs-setup to update it"))
        out.append(Result("DOC-2", "Docs", title, status, detail, src))
    return out


def _plugin_problems(manifest: dict) -> list[str]:
    name, version = str(manifest.get("name", "")), str(manifest.get("version", ""))
    problems = []
    if not PLUGIN_NAME.match(name):
        problems.append(f"name {name!r} is not kebab-case")
    if name.startswith(RESERVED_PLUGIN_PREFIXES):
        problems.append(f"name {name!r} uses a reserved prefix")
    if not SEMVER.match(version):
        problems.append(f"{name}: version missing or not semver, so updates cannot ship")
    return problems


def _marketplace_problems(repo: Repo) -> list[str]:
    market = json.loads(repo.marketplace.read_text(encoding="utf-8"))
    problems = []
    if not market.get("name") or not market.get("owner", {}).get("name"):
        problems.append("marketplace needs name and owner.name")
    for entry in market.get("plugins", []):
        source = entry.get("source")
        if not isinstance(source, str):
            continue
        if not source.startswith("./") or ".." in source:
            problems.append(f"{entry.get('name')}: relative source must start with ./")
            continue
        target = repo.root / source / ".claude-plugin" / "plugin.json"
        if not target.is_file():
            problems.append(f"{entry.get('name')}: no plugin.json at {source}")
        elif json.loads(target.read_text(encoding="utf-8")).get("name") != entry.get("name"):
            problems.append(f"{entry.get('name')}: entry name differs from plugin.json")
    return problems


def _validate(claude: str, target: Path) -> str:
    """Return '' when claude plugin validate --strict passes, else the tail of its output."""
    done = subprocess.run([claude, "plugin", "validate", "--strict", str(target)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode == 0:
        return ""
    tail = (done.stdout + done.stderr)[-400:]
    return tail.encode("ascii", "replace").decode("ascii")


def check_plugin(repo: Repo, run_validate: bool) -> list[Result]:
    has_market = repo.marketplace.is_file()
    if not repo.plugin_roots and not has_market:
        return []
    src = DOCS + "plugins-reference"
    out = []
    if repo.plugin_roots:
        problems = [p for root in repo.plugin_roots for p in _plugin_problems(
            json.loads((root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")))]
        out.append(Result("PLG-1", "Plugin", "Every plugin.json has a valid name and a version",
                          FAIL if problems else PASS,
                          "; ".join(problems) or f"{len(repo.plugin_roots)} plugin(s)", src))
    if has_market:
        problems = _marketplace_problems(repo)
        out.append(Result("PLG-2", "Plugin", "Marketplace entries match their plugins",
                          FAIL if problems else PASS, "; ".join(problems),
                          DOCS + "plugin-marketplaces"))
    claude = shutil.which("claude")
    if not run_validate or not claude:
        out.append(Result("PLG-3", "Plugin", "claude plugin validate --strict passes", MANUAL,
                          "skipped" if not run_validate else "claude CLI not on PATH", src))
        return out
    targets = ([repo.root] if has_market else []) + [
        r for r in repo.plugin_roots if r != repo.root]
    failures = {repo.rel(t) if t != repo.root else ".": _validate(claude, t) for t in targets}
    failures = {k: v for k, v in failures.items() if v}
    out.append(Result("PLG-3", "Plugin", "claude plugin validate --strict passes",
                      FAIL if failures else PASS,
                      " | ".join(f"{k}: {v}" for k, v in failures.items())
                      or f"{len(targets)} target(s)", src))
    return out


def audit(root: Path, run_validate: bool = True) -> list[Result]:
    repo = Repo(root)
    results = (check_memory(repo) + check_settings(repo) + check_agents(repo)
               + check_skills(repo) + check_hooks(repo) + check_docs(repo)
               + check_git(repo) + check_plugin(repo, run_validate))
    results += [Result(rid, area, title, MANUAL, "", DOCS + page)
                for rid, area, title, page in MANUAL_CHECKS]
    return results


def score(results: list[Result]) -> tuple[int, int, int]:
    passed = sum(r.status == PASS for r in results)
    scored = sum(r.status in (PASS, FAIL) for r in results)
    return passed, scored, round(100 * passed / scored) if scored else 100


def to_markdown(root: Path, results: list[Result]) -> str:
    passed, scored, pct = score(results)
    manual = [r for r in results if r.status == MANUAL]
    lines = [f"# Claude Code best-practice audit: {root.resolve().name}", "",
             f"Score: {passed}/{scored} ({pct}%), counting only checks a file can show. "
             f"{len(manual)} manual check(s) are listed separately and not scored.", "",
             "| ID | Area | Check | Result | Detail |", "|---|---|---|---|---|"]
    for r in results:
        if r.status in (PASS, FAIL):
            detail = r.detail.replace("|", "/").replace("\n", " ")
            lines.append(f"| {r.id} | {r.area} | {r.title} | {r.status.upper()} | {detail} |")
    lines += ["", "## Manual checks (not scored)", ""]
    lines += [f"- {r.id} {r.title}" + (f": {r.detail}" if r.detail else "") + f" ({r.source})"
              for r in manual]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", nargs="?", default=".", help="repository to audit")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    parser.add_argument("--min-score", type=int, default=0,
                        help="exit 1 when the score is below this percentage")
    parser.add_argument("--no-validate", action="store_true",
                        help="skip running claude plugin validate")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")  # Windows consoles cannot print every character
    root = Path(args.repo)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    results = audit(root, run_validate=not args.no_validate)
    passed, scored, pct = score(results)
    if args.json:
        print(json.dumps({"repo": str(root.resolve()), "passed": passed, "scored": scored,
                          "score": pct, "results": [asdict(r) for r in results]}, indent=2))
    else:
        print(to_markdown(root, results))
    return 1 if pct < args.min_score else 0


if __name__ == "__main__":
    sys.exit(main())
