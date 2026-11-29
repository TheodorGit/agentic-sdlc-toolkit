# agentic-sdlc

Claude Code best practices as working parts for an AI-driven software lifecycle.

| Component | What it does |
|---|---|
| `agentic-sdlc:plan-reviewer` (agent) | Reviews a plan, spec or proposal (feature, bug fix, refactor, setup change) before work starts: verifies every file, function and command it names, checks that the pages a plan cites say what it claims, checks it against the repo's rules, docs and spec, checks that a plan has checkable acceptance criteria with a `## Coverage` row each, judges simplicity against the repo's `## Engineering standard`, and flags over-engineering. Runs on Opus (`model: opus`). Read-only. |
| `agentic-sdlc:rules-reviewer` (agent) | Reviews a change against the repo's own `CLAUDE.md`, `AGENTS.md` and `.claude/rules/`. Read-only. Pass it the diff. Runs on Opus (`model: opus`). |
| `agentic-sdlc:verifier` (agent) | Runs the repo's documented checks and reports pass or fail with the command output as evidence. Never edits. Runs on Sonnet (`model: sonnet`). |
| `/agentic-sdlc:audit [repo]` (skill) | Scores a repository against the Claude Code best-practice checklist and lists the gaps, most damaging first. |
| `/agentic-sdlc:spec [topic]` (skill) | Asks the questions that frame the work, drafts the details for review, and writes `docs/spec/<date>-<topic>.md` with checkable acceptance criteria, a numbered UI contract for UI work, labelled assumptions and open questions. The plan built from it, by `/agentic-sdlc:dev` in a fresh session, cites it with `Spec:` and covers each item. Never overwrites a file. Runs on Opus (`model: opus`) when started as `/agentic-sdlc:spec`. |
| `agentic-sdlc:docs-updater` (agent) | Updates `docs/flows/*.md`, `docs/architecture.md` and the docs index to match a change, or says why no change is needed. Run by `commit`; may edit only those files. Runs on Sonnet (`model: sonnet`). |
| `/agentic-sdlc:docs-setup` (skill) | Writes one flow doc per user flow (each with a `## Files` list), `docs/architecture.md`, a docs index and, for a UI, a design brief, from the code. Installs `scripts/docs_check.py`, a git `commit-msg` check run by pre-commit with no Claude in it: a commit that changes a listed file needs its flow doc staged or a `Docs-checked: <reason>` line. Never commits or overwrites a doc. |
| `/agentic-sdlc:commit [summary]` (skill) | Updates the flow docs (when `docs/flows/` exists), runs the repo's checks and the rules review, shows the exact files, docs and message, and commits only after a human approves. Never pushes; at Gate 3 it prints the push command and says to run `/security-review` first. Human-triggered only. Not the built-in `/ship`, which pushes and opens a pull request. |
| `/agentic-sdlc:dev [what to build, or a spec path]` (skill) | Takes a change bigger than a small change from the request to a built, tested change. Routes a small request to `small-change` and a big feature with no spec to `/agentic-sdlc:spec`. Otherwise interviews when the request is vague, writes `docs/plans/<slug>.md` with `## Acceptance criteria` (or `Spec: <path>`), a `## UI contract` for UI work and a `## Coverage` row per item, which the bundled `plan_check.py` checks, sends it to `plan-reviewer`, shows each finding and what it did about it, and stops for approval (Gate 1). After approval it builds with a test per Coverage row, runs the repo's local checks and hands off to `/agentic-sdlc:commit`. Never stages, commits or pushes; Claude may start it. Runs on Opus (`model: opus`) when started as `/agentic-sdlc:dev`. |
| `/agentic-sdlc:small-change [what to change]` (skill) | Makes a small, clearly bounded change or fix without a spec or plan. Its `size_check.py` measures the change against the limits (3 code files and 100 changed lines, or the repo's `Small change limit:` line in `AGENTS.md`) and flags what is always too big (deleted files, dependencies, CI, migrations). Over the limits it edits nothing and offers smaller slices plus a `/agentic-sdlc:dev` line. Within them it runs the repo's local checks and hands off to `/agentic-sdlc:commit`. Asks when a size is near a limit or the tree already has changes. Never stages, commits or pushes; Claude may start it for a clearly small fix. Runs on Opus (`model: opus`) when started as `/agentic-sdlc:small-change`, since it judges the size and the slices before it edits; when Claude starts it on its own it runs on the session's model. |
| `/agentic-sdlc:triage-failures [run] [report]` (skill) | Groups a test run's failures by root cause into a short report (actual vs expected, screenshot, evidence, scope) with labelled guesses at cause and severity, and optional defect drafts. Reads JUnit XML, Playwright, Jest, pytest-json-report and Allure; other formats through a small JSON. Writes only into a fresh temp folder or the path you name. |
| `/agentic-sdlc:explore [url] [focus] [--all] [--base REF] [--defects]` (skill) | Explores a running web app through the `playwright` MCP server, one charter per flow doc the current change touches (`explore_check.py --scope` maps the changed and untracked files against `HEAD`, or `--base`, to each flow doc's `## Files`; `--all` charters every flow), applying nine numbered test heuristics to each (inputs, markup, state, roles, variety, search, navigation, signals, lockout last), and writes `explore-results/<date>-<n>/explore.md`: confirmed bugs (each reproduced twice) with steps, expected vs actual, screenshots and console or network evidence, a coverage table with each charter's heuristics checklist, and optional defect drafts. Each charter's plan and results go in a JSON file that the bundled `explore_check.py` checks before and after testing, and the `explore_report_gate` hook holds the report until the check passes. Write is not pre-approved, so an interactive run asks about twice per charter. Runs on Opus (`model: opus`). Asks before acting on anything other than localhost. Never edits code. Human-triggered only. |
| `/agentic-sdlc:e2e-suite [write\|review] [target]` (skill) | Writes Playwright Test or pytest-playwright tests to Playwright's best practices, taking each locator from a live snapshot of the page, then lints them and runs them twice; or reviews a suite against the same checklist and reports `file:line` findings. Bundles `e2e_lint.py`, which catches fixed waits, `networkidle`, XPath and position selectors, forced clicks, manual assertions, missing awaits and literal passwords. |
| `playwright` (MCP server) | `@playwright/mcp@0.0.86`, headless, with an in-memory browser profile (`--isolated`). Starts in every session where the plugin is on; turn it off in `/mcp`. The skills pre-approve only the browser tools they need; upload, evaluate and code execution always ask. Writes page snapshots to `.playwright-mcp/` in the repo. |
| `commit_rules` (PreToolUse hook, Bash and PowerShell) | Blocks a `git commit` whose message has a multi-line subject or non-ASCII text, and commit forms that skip hooks (`--no-verify`) or would open an editor and hang the session. |
| `explore_report_gate` (PreToolUse hook, Write) | Blocks a Write of `explore-results/<run>/explore.md` until `explore_check.py --gate` passes on that run's charter files and the report holds the coverage table the script prints, and blocks any Write of the run's `check.log` or `scope.json`, which only the script writes. With a `scope.json`, the check also rejects a touched flow skipped for any reason other than `outside the focus`. Other files pass at once; a broken check never blocks. |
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
| `pre-commit-config.yaml.template` | `.pre-commit-config.yaml` (gitleaks and the docs check; then run `pre-commit install`) |

Install:

```
claude plugin marketplace add TheodorGit/agentic-sdlc-toolkit
claude plugin install agentic-sdlc@agentic-sdlc-marketplace
```

The skill scripts and the hooks need Python 3.11+ and nothing else. The `playwright` MCP
server needs Node.js 18+ (`npx`) and a browser Playwright can drive (Chrome by default; on
Linux `npx playwright install chrome --with-deps`). The hooks run as `python`; where
only `python3` is on `PATH` they do not run (Claude Code reports the hook error and carries on). Source, docs and the full checklist:
https://github.com/TheodorGit/agentic-sdlc-toolkit
