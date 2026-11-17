# agentic-sdlc

Claude Code best practices as working parts for an AI-driven software lifecycle.

| Component | What it does |
|---|---|
| `agentic-sdlc:plan-reviewer` (agent) | Reviews a plan, spec or proposal (feature, bug fix, refactor, setup change) before work starts: verifies every file, function and command it names, checks it against the repo's rules, docs and spec, and flags over-engineering. Read-only. |
| `agentic-sdlc:rules-reviewer` (agent) | Reviews a change against the repo's own `CLAUDE.md`, `AGENTS.md` and `.claude/rules/`. Read-only. Pass it the diff. |
| `agentic-sdlc:verifier` (agent) | Runs the repo's documented checks and reports pass or fail with the command output as evidence. Never edits. |
| `/agentic-sdlc:audit [repo]` (skill) | Scores a repository against the Claude Code best-practice checklist and lists the gaps, most damaging first. |
| `/agentic-sdlc:spec [topic]` (skill) | Asks the questions that frame the work, drafts the details for review, and writes `docs/spec/SPEC.md` with checkable acceptance criteria, labelled assumptions and open questions. Never overwrites a file. |
| `/agentic-sdlc:ship [summary]` (skill) | Runs the repo's checks and the rules review, shows the exact files and message, and commits only after a human approves. Never pushes. Human-triggered only. |
| `/agentic-sdlc:triage-failures [run] [report]` (skill) | Groups a test run's failures by root cause into a short report (actual vs expected, screenshot, evidence, scope) with labelled guesses at cause and severity, and optional defect drafts. Reads JUnit XML, Playwright, Jest, pytest-json-report and Allure; other formats through a small JSON. Writes only into a fresh temp folder or the path you name. |
| `commit_rules` (PreToolUse hook, Bash and PowerShell) | Blocks a `git commit` whose message has a multi-line subject or non-ASCII text, and commit forms that skip hooks (`--no-verify`) or would open an editor and hang the session. |
| `lint_on_edit` (PostToolUse hook, Edit and Write) | Runs `ruff check` on a `.py` file right after it is edited and feeds findings back so they are fixed in the same turn. Silent if ruff is not installed. |
| `team_gate` (TaskCompleted hook) | For agent teams: refuses to mark a task complete until `docs/agent-team-run/evidence/task-<id>.md` names the command, exit code and output that prove it. **Off unless `AGENTIC_SDLC_TEAM_GATE=1`.** |

Templates in `templates/` set up a repo so the audit's memory and settings checks pass.
They are named `*.template` or `*.example` so nothing loads them where they are; copy each to its real
path and fill in the `<...>` lines:

| Template | Copy to |
|---|---|
| `CLAUDE.md.template` | `CLAUDE.md` (imports `AGENTS.md`, holds only Claude-specific lines) |
| `AGENTS.md.template` | `AGENTS.md` (commands, rules and style for every coding agent) |
| `CLAUDE.local.md.example` | `CLAUDE.local.md` (personal, git-ignored) |
| `gitignore.template` | `.gitignore` (merge into an existing one) |
| `claude/settings.json.template` | `.claude/settings.json` (secrets read-denied, `ask` before commit and push) |
| `claude/rules/testing.md.template` | `.claude/rules/testing.md` (loads only for `tests/**`) |

Live checks of the skills ran on Claude Sonnet and Opus.

Install:

```
claude plugin marketplace add TheodorGit/agentic-sdlc-toolkit
claude plugin install agentic-sdlc@agentic-sdlc-marketplace
```

The skill scripts and the hooks need Python 3.11+ and nothing else. The hooks run as `python`; where
only `python3` is on `PATH` they do not run (Claude Code reports the hook error and carries on). Source, docs and the full checklist:
https://github.com/TheodorGit/agentic-sdlc-toolkit
