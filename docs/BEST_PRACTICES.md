# Claude Code best practices, and how this toolkit enforces them

Source: the official Claude Code docs at `https://code.claude.com/docs/en/<page>`, read
2026-11-10, unless a row gives its own date. **Enforced by** names the `/agentic-sdlc:audit`
check id, a component, or "manual" (a person has to judge it).

Sources that are not code.claude.com pages:
- `skill-authoring`: Anthropic, Skill authoring best practices,
  https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices (read 2026-11-26)
- `playwright.dev best-practices`: https://playwright.dev/docs/best-practices (read 2026-11-26)
- `git`: https://git-scm.com/docs/gitignore (read 2026-11-26)
- `pre-commit`: https://pre-commit.com/ (read 2026-11-26)
- `owasp-wstg`: OWASP Web Security Testing Guide v4.2, https://wstg.owasp.org/v4.2/ (read 2026-11-26)
- `explore-it`: Elisabeth Hendrickson, *Explore It!* (Pragmatic Bookshelf, 2013),
  https://pragprog.com/titles/ehxta/explore-it/ (page read 2026-11-26; the book itself cannot be fetched)
- `google-small-cls`: Google engineering practices, Small CLs,
  https://google.github.io/eng-practices/review/developer/small-cls.html (read 2026-11-26)
- `google-eng-practices`: Google engineering practices (CC-BY 3.0,
  https://github.com/google/eng-practices), What to look for in a code review,
  https://google.github.io/eng-practices/review/reviewer/looking-for.html, and Small CLs (above)
  (read 2026-12-05)
- `git-docs`: git, https://git-scm.com/docs/git-diff, https://git-scm.com/docs/git-hash-object and
  https://git-scm.com/docs/gitattributes (read 2026-12-06)
- `pep-8`: PEP 8, Style Guide for Python Code, https://peps.python.org/pep-0008/ (public domain,
  read 2026-12-05)
- `pep-20`: PEP 20, The Zen of Python, https://peps.python.org/pep-0020/ (public domain, read
  2026-12-05)
- `test-impact-analysis`: Paul Hammant, The Rise of Test Impact Analysis,
  https://martinfowler.com/articles/rise-test-impact-analysis.html (read 2026-11-29)
- `test-pyramid`: Ham Vocke, The Practical Test Pyramid,
  https://martinfowler.com/articles/practical-test-pyramid.html (read 2026-12-05)
- `validator`: the output of `claude plugin validate --strict`
- `established practice`: common test design and unit test practice (equivalence partitions,
  boundary values, decision tables, state transitions, error guessing, risk-based testing,
  judging what a test asserts), described in this repo's own words with no single source
  quoted
- `project rule`: this repo's own rule; no outside doc covers it

## Memory and context

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Commit a project `CLAUDE.md` (root or `.claude/CLAUDE.md`) | Shared context for every session and teammate | memory | MEM-1, MEM-3 |
| Keep each `CLAUDE.md` under 200 lines | Longer files lose adherence | memory | MEM-2 |
| Put only what Claude cannot infer in it: commands, gotchas, decisions | Everything else wastes context | best-practices | manual (MAN-1) |
| With an `AGENTS.md`, import it from `CLAUDE.md` (`@AGENTS.md`) | Claude reads AGENTS.md on its own only when no CLAUDE.md exists | memory | MEM-4, MEM-5 |
| Keep `CLAUDE.local.md` personal and git-ignored | Personal notes must not reach the repo | memory | MEM-6 |
| Path-specific rules in `.claude/rules/*.md` with `paths:` frontmatter | Load only when matching files are touched | memory | MEM-7 |
| Must-always and must-never rules go in hooks or `permissions.deny`, not prose | CLAUDE.md is context, not enforcement | best-practices | SET-3, `commit_rules` hook |

## Settings and permissions

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Commit `.claude/settings.json` | Team permissions, hooks and env are shared | settings | SET-1 |
| Keep `.claude/settings.local.json` git-ignored | Personal overrides stay local | settings | SET-2 |
| Read-deny the secret files by name (`.env`, `.env.local`, `.env.*.local`, `.env.production`, ...), not `.env.*` | A Read deny also blocks Edit and Write, so `.env.*` would also lock out the shared `.env.example` | permissions | SET-3, `templates/claude/settings.json.template` |
| `ask` rules on `git commit` and every `git push` form (bare and `-C`, Bash and PowerShell) | Claude Code asks before the commit or push whatever the prompt says | permissions | `tests/test_manifests.py`, `tests/test_templates.py` |
| Set `plansDirectory` to a folder in the repo (`docs/plans`) | Plan mode otherwise saves plans in `~/.claude/plans/`, where they are never reviewed with the change or shared | settings | SET-4, `templates/claude/settings.json.template` |
| Start a repo from templates that already pass these checks | Setup gaps are fixed by copying, not by writing from memory | project rule | `templates/` (`tests/test_templates.py`), pointed to by `/agentic-sdlc:audit` |

## Subagents

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Every agent has `name` and a specific `description` | Delegation matches on the description | sub-agents | AGT-1 |
| Restrict tools (`tools` or `disallowedTools`) | Enforced by Claude Code, not by the prompt | sub-agents | AGT-2 |
| Set `model` explicitly, per job: planning and review on `opus` (`plan-reviewer`, `rules-reviewer`, and the `dev`, `plan-change`, `spec`, `small-change`, `explore`, `qa` and `test-change` skills), execution on `sonnet` (`verifier`, `docs-updater`, the `build-change` skill). A skill's `model` covers only the turn the person starts with `/name`, so a build that stops and resumes runs on the session's model | Each job gets the model it needs whatever the session runs on; cost and quality | sub-agents, skills, project rule | AGT-3, `tests/test_manifests.py` |
| Reviewers get no write tools | A reviewer that can edit stops being a reviewer | best-practices | AGT-4 |
| Restate rules in the delegation prompt | Subagents do not inherit the conversation | sub-agents | agent prompts |

## Skills

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| `skills/<name>/SKILL.md` with a `description` that leads with the use case | Only name and description sit in context until use | skills | SKL-1 |
| `description` + `when_to_use` within 1,536 characters | The listing truncates beyond it | skills | SKL-2 |
| `SKILL.md` under 500 lines; detail in reference files | Progressive disclosure | skills | SKL-3 |
| Scripts in `scripts/`, referenced from `SKILL.md` | Scripts run without loading into context | skills | SKL-4 |
| Every Python script a skill bundles has tests | A skill's script runs unseen in other people's repos | project rule | SKL-5 |
| `disable-model-invocation: true` for skills that commit, push or drive an app | Only a person should trigger them | skills | `commit` (`tests/test_manifests.py`) |
| Test each skill with the models it runs on, in real usage scenarios; here Sonnet and Opus (live checks never use Haiku, by project choice) | "Skills act as additions to models, so effectiveness depends on the underlying model" | skill-authoring | manual (model per run recorded in `docs/verification-log.md`; `AGENTS.md` requires a live run but names no model) |
| Build and rebuild every skill with Anthropic's skill-creator and its eval loop (test prompts with and without the skill, reviewed results) | Iterating on cheap eval prompts finds weak instructions before an expensive live run does | project rule | `AGENTS.md` (manual) |
| Steps a skill must not skip are a structured file checked by a script, and a hook holds the output until the check passes | Claude can skip a step written as prose; a script and a hook run whether or not it follows the skill | skill-authoring, skills, hooks | `/agentic-sdlc:explore` (`explore_check.py`, hook `explore_report_gate`) |

## Hooks

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Reference scripts via `"$CLAUDE_PROJECT_DIR"` or `${CLAUDE_PLUGIN_ROOT}` | Hooks run from varying working directories | hooks | HK-1 |
| Test every hook script | A broken hook can block every session | hooks-guide | HK-2 |
| Stop hooks check `stop_hook_active` | Prevents an endless stop loop | hooks | HK-3 |
| Block with exit 2 + stderr, or JSON `permissionDecision`, never both | Defined behaviour | hooks | `commit_rules`, `team_gate`, `explore_report_gate`, `qa_write_scope`, `qa_report_gate`, `plan_approval` (exit 2), `lint_on_edit` (JSON); pipe tests assert stdout is empty on exit 2 |
| Feed tool-result problems back with PostToolUse `decision: "block"` | Claude fixes them in the same turn | hooks | `lint_on_edit` |
| A hook that fails must not block: unexpected errors exit 0 with a note | A broken hook would stop every session | hooks-guide | every hook, pipe tests on malformed input |
| Hooks are best-effort; hard limits go in permissions | A timeout lets the call proceed | hooks | SET-3 |

## Plugins and marketplaces

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Kebab-case plugin `name`, not starting with `claude-` or `anthropic-` | Reserved names are refused | plugins-reference | PLG-1 |
| Set `version` and bump it to ship updates | Installs are pinned snapshots | plugins-reference | PLG-1 |
| Marketplace has `name`, `owner`; entries match plugin names; relative sources start with `./` | Install fails otherwise | plugin-marketplaces | PLG-2 |
| `claude plugin validate --strict` passes (works without login) | Catches manifest problems before users do | plugins-reference | PLG-3, CI |
| Keep the plugin in its own folder, separate from dev files | Installs copy the whole plugin folder; a root `CLAUDE.md` in a plugin is not loaded | validator, plugins-reference | layout (`plugins/agentic-sdlc/`) |
| Only manifests in `.claude-plugin/` | Components at the plugin root are what get loaded | plugins-reference | tests |

## Workflow

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Plan first, review the plan, then build | Cheaper to fix a plan than code | best-practices | `/agentic-sdlc:plan-change` (Gate 1), `plan-reviewer`, MAN-2 |
| Gate 1: nothing in the repo outside `docs/plans/` is written until the person types `/agentic-sdlc:build-change <plan path>`; an edited plan locks it again | A prose "wait for approval" is skipped when it is inconvenient; a command only the person can type is not | hooks, skills, project rule | `plan_approval` (UserPromptExpansion records, PreToolUse holds; `tests/test_plan_approval.py`), `/agentic-sdlc:build-change` (`disable-model-invocation`) |
| A change bigger than a small change gets a plan with checkable acceptance criteria and one Coverage row per criterion and UI contract item, reviewed and approved before the build | Reviewers and tests check against a written definition of done instead of a guess | best-practices, project rule | `/agentic-sdlc:plan-change` (`plan_check.py`, run again by `plan_approval` at approval), `plan-reviewer` |
| Plans, code and reviews follow a written engineering standard; a review finding is fixed only when it breaks a criterion, a rule, correctness or the standard, never for taste | A reviewer asked to find problems always finds some, and fixing every one adds layers and tests for cases that cannot happen | best-practices | `templates/AGENTS.md.template` (`## Engineering standard`, `tests/test_templates.py`), `plan-reviewer`, `/agentic-sdlc:dev` |
| Engineering standard: understand before changing, the simplest design for the stated need, fit the code that is there, code written to be read, errors handled where input arrives and never swallowed, tests that fail when the code breaks, one self-contained change, evidence for every "done" | The next person can read and change the code, and the change does what was approved and no more | google-eng-practices, pep-8, pep-20, best-practices | `/agentic-sdlc:dev` (`skills/dev/reference.md`, `tests/test_manifests.py`), `/agentic-sdlc:build-change` |
| QA findings are answered one by one: fixed, or disputed with a reason; a criteria finding changes the plan and goes back to Gate 1 | Nothing is waved away and nothing is fixed only to quiet the report | best-practices, project rule | `/agentic-sdlc:dev` ("Fixing QA findings"), `plan_approval` |
| A role that talks to the user is a skill; a clean context (a new session or an agent) only where the job needs one | Subagents cannot ask the user questions, and a fresh agent must regather context the session already has | sub-agents, best-practices | `/agentic-sdlc:dev` (skill), `plan-reviewer` (agent) |
| Interview, then write a spec with a definition of done before planning (read 2026-11-26) | The build starts from a written target instead of a guess | best-practices | `/agentic-sdlc:spec` |
| Build each agent, skill and hook from the official docs that apply, cited in its plan's `## Sources` | A component built from memory drifts from what the vendor documents | project rule | `AGENTS.md`, `plan-reviewer` (fetches the cited pages), `tests/test_manifests.py` |
| Give Claude a pass/fail check and ask for the output as evidence | Proof instead of claims | best-practices | `verifier` |
| Check changes against the written rules before committing | Rules only matter if checked | best-practices | `rules-reviewer` |
| Reviewers read in full only what the change authored; copies, lockfiles and binaries are listed, not read; docs outside the change are searched for removed paths and component names, and hits in reference docs are fixed before the commit | An unscoped review read about 110 copied fixtures; a stale line in an untouched doc never shows in a diff | google-eng-practices, sub-agents, git-docs, plugins-reference, project rule | `/agentic-sdlc:commit` (`review_scope.py`, `snapshot.py`), `docs-updater`, `rules-reviewer` |
| A rule a script can check gets a test, not just a line in `AGENTS.md` | A reviewer agent can miss what a test never misses | project rule | `tests/test_ascii.py` (Plain ASCII), `AGENTS.md` |
| `/clear` between unrelated tasks; `/compact <focus>` when long | Context quality | best-practices | manual |
| Headless runs (`claude -p`) set `--max-turns` / `--max-budget-usd` and limit tools | Bounded unattended work | best-practices | manual |
| One flow doc per user flow, each with a `## Files` list, kept current with the code | Agents and people plan against docs that match the code | project rule | `/agentic-sdlc:docs-setup`, `docs-updater` in `commit`, DOC-1 |
| Docs change in the same commit as the code they describe, or the commit says why not | A check with no Claude in it catches commits that skipped `/agentic-sdlc:commit` | project rule | `docs_check.py` (git `commit-msg`, `Docs-checked:` trailer), DOC-2 |
| Keep the project in git | Without git nothing says which files are shared or ignored, so the sharing and secret checks cannot run | git | GIT-2 |
| Install the repo's pre-commit hooks in every clone | Hooks are per-clone; a fresh clone runs none | pre-commit | GIT-1 (manual: CI never has hooks) |
| Write browser tests to Playwright's best practices, with locators taken from the live page | Brittle selectors, fixed waits and shared data make e2e suites flaky | playwright.dev best-practices | `/agentic-sdlc:e2e-suite` checklist (`skills/e2e-suite/reference.md`), `e2e_lint.py` |
| Keep a small change within 3 code files and 100 changed lines; split anything bigger | Small changes are reviewed more thoroughly and are simpler to roll back | google-small-cls, project rule | `/agentic-sdlc:small-change` (`size_check.py`) |
| A small change skips spec, plan and plan review but still goes through `/agentic-sdlc:commit` | The full cycle on a typo makes people bypass the toolkit | project rule | `/agentic-sdlc:small-change` (`tests/test_manifests.py`) |
| Ask before editing when a size is near a limit, an always-too-big item might apply, or the work tree already has changes | A wrong guess about size costs a revert or rides unrelated changes into the commit | project rule | `/agentic-sdlc:small-change` |
| Run `/security-review` before a push | It reviews the branch against origin's default branch, which is what the push publishes | commands | `/agentic-sdlc:commit` Gate 3 (`tests/test_manifests.py`) |
| Group test failures by root cause before fixing any | One cause often fails many tests | project rule | `/agentic-sdlc:triage-failures` |
| Explore the running app in charters and record what each one covered, applying a numbered heuristic list, each marked applied or not applicable, with markup payloads that never open a dialog | Untested areas show up in the report instead of passing silently | owasp-wstg, explore-it, skill-authoring, project rule | `/agentic-sdlc:explore` (`skills/explore/reference.md` H-1 to H-9, `tests/test_manifests.py`) |
| Explore only the flows a change touches, mapped from the changed files to each flow doc's `## Files`; keep a full sweep on request | A full sweep costs hundreds of turns; most changes touch a few flows | test-impact-analysis, project rule | `/agentic-sdlc:explore` (`explore_check.py --scope`, hook `explore_report_gate`, `tests/test_explore_check.py`) |
| Run checks that can lock the test account last | A lockout ends the rest of the run | owasp-wstg | `/agentic-sdlc:explore` (H-9) |
| A role skill holds the general standard and loads the task component the job needs | One entry point per role; each task keeps its own checked steps | project rule | `/agentic-sdlc:qa`, `/agentic-sdlc:dev` |
| Check a built change in a separate session that did not write it, started headless by the build | "A second session is also the easiest independent reviewer you can get" | best-practices, headless | `/agentic-sdlc:build-change` (starts it with `claude -p`), `/agentic-sdlc:qa`, `/agentic-sdlc:test-change` |
| Review acceptance criteria for testability and negative scenarios | A criterion nobody can test, or with one meaning missing, cannot be checked | best-practices, established practice | `/agentic-sdlc:test-change` |
| Analyse product risk and the change's impact; risk sets test depth and order | The higher the risk, the more testing it gets, and the earlier | established practice | `/agentic-sdlc:test-change`, `qa_check.py` |
| Design tests by technique, and test each criterion beyond its happy path | Defects cluster at boundaries, invalid inputs and error paths | established practice | `qa_check.py` |
| Test each behaviour at the level where it lives (unit, integration and API, e2e), each level for what only it can show, detailed cases at the faster levels | Each level finds a different kind of failure; a change usually needs more than one | test-pyramid, established practice | `/agentic-sdlc:qa` (`skills/qa/reference.md`) |
| A test counts only if it asserts the outcome, has no logic, shows expected and actual, runs independently, and passes the checks for its level: unit (state over mocks, public interface), integration and API (real dependency or faithful fake, the contract, own data), e2e (the `e2e-suite` checklist) | Coverage shows code ran, not that its result was right; each level fails in its own ways | established practice, playwright.dev best-practices | `/agentic-sdlc:qa` (`skills/qa/reference.md`), `/agentic-sdlc:test-change` |
| The QA verdict is computed from the report by rule | A verdict written in prose can be softened; a rule over the rows cannot | project rule | `qa_check.py` |
| QA writes test files and its reports only | QA that edits app code stops being independent | project rule | `qa_write_scope` |

## Writing (project rules)

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Don't narrate actions; report outcomes, decisions needed and blockers | The diff and tool output already show what was done | project rule | `AGENTS.md`, `rules-reviewer` |
| Comment only what the code cannot show; nothing self-explanatory | Restated code is noise that goes stale | project rule | `AGENTS.md`, `rules-reviewer` |
| Reference docs state what is true now; by default delete removed things with no "deprecated" note or change story, and explain a removal only when a reader would otherwise be confused or add it back. Specs and plans keep the target they were written for; logs get new entries | History lives in git; the rare reason that matters belongs in the docs; an intent doc rewritten to match the code no longer says what was decided | project rule | `AGENTS.md`, `rules-reviewer` |

## Agent teams (experimental)

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Enable with `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` only for team sessions | While on, every subagent call launches as a teammate instead | agent-teams | `CLAUDE.md` (not in shared settings) |
| `teammateMode: "in-process"` where split panes are unavailable (Windows) | Works in any terminal | agent-teams | `.claude/settings.json` |
| 3-5 teammates; never two on the same file | Avoids conflicting edits | agent-teams | one owner per file in the team's task list (`docs/AI_SDLC.md`) |
| Gate `TaskCompleted` / `TeammateIdle` with hooks | Quality gates for teammates | agent-teams | `team_gate.py` (opt-in with `AGENTIC_SDLC_TEAM_GATE=1`) |

## Security

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Review plugins and MCP servers before install | They run with your privileges | security | manual (MAN-3) |
| Pin a plugin-shipped MCP server to an exact version, and pre-approve only the tools a skill needs | A floating version changes what runs without review; page content can steer a browser tool, so upload and code execution keep asking | security, mcp | `tests/test_manifests.py` |
| Run untrusted code in the sandbox, a devcontainer or a VM | Bash rules alone do not stop network access | security | manual (MAN-4) |
| Secrets never in tracked files | Public repos are scanned and indexed | security | gitleaks (pre-commit, CI) |
