# agentic-sdlc-toolkit

A Claude Code plugin that turns Anthropic's documented Claude Code best practices into
working parts for an AI-driven software development lifecycle: agents that review plans
and changes, a verifier that proves results with command output, a skill that scores
any repository against the best practices, and hooks that enforce the rules a team
writes down.

> Status: work in progress. Every component is checked in a real
> session before it counts as done (see [docs/verification-log.md](docs/verification-log.md)).

## What is in it

| Component | Type | What it does |
|---|---|---|
| `agentic-sdlc:plan-reviewer` | agent | Reviews a plan, spec or proposal before work starts, on Opus; verifies every file and command it names, checks that the pages a plan cites say what it claims, that each acceptance criterion has a Coverage row, the repo's rules and its engineering standard, and flags over-engineering |
| `agentic-sdlc:rules-reviewer` | agent | Reviews a change against the repo's own `CLAUDE.md`, `AGENTS.md` and `.claude/rules/` |
| `agentic-sdlc:verifier` | agent | Runs the repo's documented checks and reports pass or fail with the output as evidence |
| `/agentic-sdlc:audit` | skill + script | Scores a repo against the best-practice checklist and explains the gaps |
| `/agentic-sdlc:spec` | skill | Asks the framing questions, drafts the details for review, writes a spec with checkable acceptance criteria and, for UI work, a UI contract the plan must cover |
| `agentic-sdlc:docs-updater` | agent | Updates the flow docs, architecture and docs index to match a change, and fixes lines of reference docs that name a removed path or component; run by `commit`, edits nothing else |
| `/agentic-sdlc:docs-setup` | skill + script | Writes flow docs, architecture and an index from the code and installs `docs_check.py`, a git `commit-msg` check that keeps flow docs changing with the code |
| `/agentic-sdlc:commit` | skill | Updates the docs, runs the checks and the rules review (the reviewers read the files the change wrote and only list copies, lockfiles and binaries), then commits only after a human approves the files and message; never pushes, and says to run `/security-review` before the push |
| `/agentic-sdlc:dev` | skill | The senior engineer: brings the engineering standard (`skills/dev/reference.md`) and loads the skill for the task, `small-change`, `plan-change` or `spec`; gives the build and commit commands; runs QA in a separate headless session and fixes the findings of its report; never commits |
| `/agentic-sdlc:plan-change` | skill + script | Interviews when vague, writes a plan with acceptance criteria and a Coverage table (`plan_check.py`), gets it reviewed by `plan-reviewer`, and stops at Gate 1; writes nothing outside `docs/plans/` until approved |
| `/agentic-sdlc:build-change` | skill | Typed by the person, it is the Gate 1 approval: builds the plan to the engineering standard with a test per Coverage row, then starts `qa` in a separate headless session, answers its findings and runs it again, up to three runs; never commits |
| `/agentic-sdlc:small-change` | skill + script | Makes a small fix without spec or plan: estimates it against size limits before editing and measures it after, splits anything bigger, runs the local checks and hands off to `commit`; never commits |
| `/agentic-sdlc:triage-failures` | skill + script | Groups a test run's failures by root cause into a short report with screenshots and optional defect drafts |
| `/agentic-sdlc:explore` | skill + script | Explores a running web app in a headless browser, one charter per flow the current change touches (every flow with `--all`), and reports confirmed bugs with steps, expected vs actual and screenshots; human-triggered |
| `/agentic-sdlc:e2e-suite` | skill + script | Writes Playwright e2e tests to Playwright's best practices with locators taken from the live page, or reviews a suite against the same checklist |
| `/agentic-sdlc:qa` | skill | The senior QA engineer, in a separate session (`build-change` starts it headless): brings the testing standard (`skills/qa/reference.md`) and loads the skill for the task, `test-change` for a built change; gives the `explore` command; never edits app code |
| `/agentic-sdlc:test-change` | skill + script | Tests a built change against its plan in a session that did not write it: reviews the criteria, analyses risk, designs tests by technique, writes and runs the missing ones, and writes `qa-results/<run>/qa.md` with a verdict computed by `qa_check.py` |
| `playwright` | MCP server | `@playwright/mcp`, pinned, headless and isolated: the browser the two skills drive |
| `templates/` | files | `CLAUDE.md`, `AGENTS.md`, `.gitignore`, `.claude/settings.json`, a path-scoped rule that pass the audit's setup checks, and `.pre-commit-config.yaml` (gitleaks and the docs check) |
| `commit_rules` | PreToolUse hook | Blocks commits with a multi-line subject or non-ASCII text, `--no-verify`, or a form that opens an editor |
| `explore_report_gate` | PreToolUse hook | Holds explore's report until the run's charter files pass `explore_check.py`; blocks hand-written writes to its `check.log` and `scope.json` |
| `qa_write_scope` | PreToolUse hook (skill-scoped) | In a QA session, allows Write, Edit and NotebookEdit only on test files, `qa-results/`, `explore-results/`, the temp folder and the scratchpad |
| `qa_report_gate` | PreToolUse hook (skill-scoped) | Holds `qa-results/<run>/qa.md` until `qa_check.py` passes on it |
| `plan_approval` | UserPromptExpansion hook + PreToolUse hook (skill-scoped) | Gate 1: records the plan when the person types `/agentic-sdlc:build-change <plan>` and it passes `plan_check.py`; until then, and again after the plan is edited, blocks writes in the repo outside `docs/plans/` |
| `lint_on_edit` | PostToolUse hook | Runs ruff on each edited `.py` file and feeds findings back in the same turn |
| `team_gate` | TaskCompleted hook | Opt-in agent-team gate: no task completes without named verification evidence |

## Install

```
claude plugin marketplace add TheodorGit/agentic-sdlc-toolkit
claude plugin install agentic-sdlc@agentic-sdlc-marketplace
```

## Work on the plugin

Start Claude Code in this repo with the plugin loaded from its folder, so the copy you are
editing is live:

```
claude --plugin-dir plugins/agentic-sdlc
```

Run `/reload-plugins` after each edit. If the plugin is also installed for your user, disable
that copy first or its hooks fire twice:

```
claude plugin disable agentic-sdlc@agentic-sdlc-marketplace
```

To start an agent-team session, see [docs/AI_SDLC.md](docs/AI_SDLC.md#agent-teams-with-team_gate).

## Docs

Start at [docs/INDEX.md](docs/INDEX.md). The checklist the audit enforces, with a source
link for every item, is [docs/BEST_PRACTICES.md](docs/BEST_PRACTICES.md).

## License

MIT
