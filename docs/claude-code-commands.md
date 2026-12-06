# Claude Code commands, by SDLC phase

Source: the official command reference, https://code.claude.com/docs/en/commands, and the
CLI reference, https://code.claude.com/docs/en/cli-reference (Claude Code 2.1.326).
This is the working set for an AI-driven SDLC, not the full list (the reference has 100+
commands). Try them: the **Exercise** column is a hands-on task
in this repo, and **Tried** is for your own notes.

Run the exercises from the repo root in a session started with
`claude --plugin-dir plugins/agentic-sdlc`, so the plugin is live.

## 1. Set up context

| Command | What it does | When to use it | Exercise | Tried |
|---|---|---|---|---|
| `/init` | Drafts a `CLAUDE.md` from the codebase | First session in a repo | Run it in a scratch copy and compare its draft with this repo's `CLAUDE.md` + `AGENTS.md` | |
| `/memory` | Opens `CLAUDE.md` files and auto memory for editing | Fixing a rule Claude keeps getting wrong | Open it and find which files are loaded | |
| `/context` | Shows what fills the context window | Before a long task; when answers degrade | Run `/context all` and find `AGENTS.md` in it (it loads via the `@AGENTS.md` import) | |
| `/doctor` | Checks the setup; `prompt-audit` flags stale or conflicting instructions | After changing settings or `CLAUDE.md` | Run `/doctor prompt-audit` | |
| `/add-dir <path>` | Adds another working directory to the session | Work spanning two repos | Add another repo, then ask about its `AGENTS.md` | |

## 2. Plan

| Command | What it does | When to use it | Exercise | Tried |
|---|---|---|---|---|
| `/plan [description]` | Enters plan mode (read-only until you approve) | Exploring an approach; a change to build goes through `/agentic-sdlc:dev`, which loads `plan-change` to write its plan without plan mode | `/plan add a test for the MEM-7 rule` and read the plan before approving | |
| Shift+Tab | Cycles permission modes, including plan mode | Same, from the keyboard | Cycle until `plan mode on` shows | |
| (ask Claude) | Lists the subagents Claude can delegate to (the `/agents` wizard is removed) | Checking which agents are available | Ask "List the agentic-sdlc agents you can delegate to" and find all four | |
| `/agentic-sdlc:dev [task, plan path or qa-results/ report]` | Starts the senior engineer: loads `small-change`, `plan-change` or `spec` for the task, gives the build and commit commands, runs QA in a separate headless session, and answers the findings of its report | Any change to build or fix, and when a QA report comes back | In a scratch repo: ask for a feature and see it load `plan-change`; later pass it a `qa.md` and read its answer per finding | |
| `/agentic-sdlc:plan-change [what to build]` | Plans with acceptance criteria and a Coverage table, gets the plan reviewed, and stops at Gate 1 with the build command to type | Normally loaded by `/agentic-sdlc:dev`; run it directly to skip the routing | In a scratch repo: ask it to "start building now" before approving and read the `plan_approval.py` denial | |
| `/agentic-sdlc:build-change <plan path>` | Typed as its own message, approves the plan (Gate 1) and builds it with a test per Coverage row, then starts `/agentic-sdlc:qa` in a separate headless session, answers its findings and runs it again, up to three runs, until none are left | After reading the plan and the review at Gate 1 | Type it, check the tests it added, then edit the plan and see the next write denied | |
| (agent) `agentic-sdlc:plan-reviewer` | Reviews a plan before building | After every plan | "Use agentic-sdlc:plan-reviewer on <plan file>" | |

## 3. Build

| Command | What it does | When to use it | Exercise | Tried |
|---|---|---|---|---|
| `/model [model]` | Switches model | Hard reasoning vs. quick edits | Switch to a smaller model for a rename, then back | |
| `/effort [level]` | Sets reasoning effort | Raise it for design, lower it for routine work | `/effort status` | |
| `/permissions` | Manages allow, ask and deny rules | Fewer prompts for safe commands; blocking risky ones | Find the `.env` deny rules from `.claude/settings.json` | |
| `/hooks` | Shows configured hooks by event | Checking a hook is wired | Find the plugin's five hooks: `commit_rules`, `explore_report_gate`, `lint_on_edit`, `plan_approval` (UserPromptExpansion), `team_gate`; after `plan-change` or `build-change` also `plan_approval` under PreToolUse; in a QA session also `qa_write_scope` and `qa_report_gate` | |
| `/skills` | Lists skills | Checking a skill loaded | Find `agentic-sdlc:audit` | |
| `/agentic-sdlc:small-change [what]` | Makes a small fix without spec or plan, checks its size, runs the local checks, hands off to `/agentic-sdlc:commit` | A typo or a one-function bug | In a scratch repo: ask for a typo fix, then for "user accounts with login" and see it edit nothing and give a `/agentic-sdlc:dev` line | |
| `/reload-plugins` | Reloads plugins without restarting | After editing an agent, skill or hook | Edit the verifier's description, reload, check `/agents` | |
| `/mcp` | Manages MCP servers | Adding tools such as a browser; turning a plugin's server off | Run it and find `plugin:agentic-sdlc:playwright`, the browser `explore` and `e2e-suite` drive | |
| `claude -w <name>` | Starts a session in a new git worktree | Parallel work without conflicts | (after the first commit) `claude -w try-feature` | |

## 4. Verify and review

| Command | What it does | When to use it | Exercise | Tried |
|---|---|---|---|---|
| `/agentic-sdlc:audit [repo]` | Scores a repo against the best practices | Before and after improving a repo | Run it on this repo, then on another repo | |
| `/agentic-sdlc:qa [task, or a plan path]` | In a session that did not write the change, starts the senior QA engineer: loads `test-change` for a built change, `e2e-suite` for browser tests or `triage-failures` for a failing run, and gives the `explore` command | `build-change` starts it headless after the build; run it yourself only for a change built another way | In a new session in a scratch copy of a built change: `/agentic-sdlc:qa <plan path>`, then ask it to edit an app file and read the denial | |
| `/agentic-sdlc:test-change [plan path]` | Tests a built change against its plan in a session that did not write it and writes `qa-results/<run>/qa.md` with a verdict | Normally loaded by `/agentic-sdlc:qa`; run it directly to skip the routing | In a QA session, check `/hooks` lists `qa_write_scope.py` and `qa_report_gate.py` | |
| `/agentic-sdlc:docs-setup` | Writes flow docs, architecture and an index from the code, installs the docs check | Once per repo, before the first feature | In a scratch copy of a small app: run it, read one flow doc's `## Files`, run `pre-commit install`, change a listed file and try to commit without the doc | |
| (agent) `agentic-sdlc:verifier` | Runs the documented checks, reports with evidence | Before saying "done" | "Use agentic-sdlc:verifier on this repo" | |
| (agent) `agentic-sdlc:rules-reviewer` | Checks a diff against the repo's written rules | Before committing | Give it `git diff` output of a small change | |
| `/diff` | Reviews working-tree changes | Before committing | Make a small edit and open it | |
| `/code-review` | Reviews the diff or a PR for bugs | Before merging | `/code-review low` on a small change | |
| `/security-review` | Security scan of pending changes | Before publishing | Run it once before the first push | |
| `/simplify` | Cleanup review that applies fixes | After a feature works | Run it on `audit.py` and read what it proposes | |

## 5. Manage the session

| Command | What it does | When to use it | Exercise | Tried |
|---|---|---|---|---|
| `/clear` | Starts an empty conversation | Between unrelated tasks | Clear after finishing one exercise | |
| `/compact [focus]` | Summarises the conversation to free context | Long sessions | `/compact keep the audit check ids` | |
| `/rewind` (Esc Esc) | Rewinds code and/or conversation | After a wrong turn | Make an edit, then rewind it | |
| `/resume`, `claude --continue` | Returns to an earlier session | Picking up yesterday's work | Exit, then `claude --continue` | |
| `/rename <name>` | Names the session | Finding it again later | `/rename toolkit-step-4` | |
| `/usage` (`/cost`) | Session cost and plan limits | Watching usage on long runs | Check it after a reviewer run | |
| `/status` | Version, model, account, setting sources | Debugging which settings apply | Find the "Setting sources" line | |

## 6. Automate and ship

| Command | What it does | When to use it | Exercise | Tried |
|---|---|---|---|---|
| `claude -p "<prompt>"` | Headless run that prints and exits | Scripts, batch jobs, fixture runs | `claude -p --plugin-dir plugins/agentic-sdlc "/agentic-sdlc:audit ."` | |
| `--allowedTools`, `--max-turns`, `--max-budget-usd` | Bound a headless run | Every unattended run | Re-run the above with `--max-turns 5` | |
| `--plugin-dir <path>` | Loads a plugin folder for one session | Developing a plugin | Already used for every exercise here | |
| `claude plugin validate --strict <path>` | Validates manifests and components | Before every release | Run it on `.` and on `plugins/agentic-sdlc` | |
| `claude plugin marketplace add` / `install` | Adds a marketplace, installs a plugin | Using a plugin for real | In a test repo: add the marketplace, install `agentic-sdlc`, run `/agentic-sdlc:audit` | |
| `/loop [interval] [prompt]` | Repeats a prompt while the session is open | Polling, babysitting a job | `/loop 5m check whether pytest passes` (then stop it) | |
| `/schedule` | Cloud scheduled routines | Recurring unattended jobs | Read only; not needed here | |

## Agent teams (experimental)

Start a team session from a new terminal with
`claude --plugin-dir plugins/agentic-sdlc --settings <file>`, where the file's `env` sets
`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, `CLAUDE_CODE_ENABLE_TODO_TOOLS=1` (the Task tools
are off by default on newer models) and `AGENTIC_SDLC_TEAM_GATE=1` (turns on `team_gate`).
Put them in `--settings` `env`, not a shell export: teammates do not inherit the shell's
environment. Teammates show in-process; `/list-agents` shows who can be messaged.
