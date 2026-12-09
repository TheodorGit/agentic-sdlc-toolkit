# Claude Code best practices, and how this toolkit enforces them

Each row is enforced by something: an `/agentic-sdlc:audit` check id (MAN ids are items the
audit lists for a person to judge), a hook, a script, a test or a component.

Sources are the official Claude Code docs at `https://code.claude.com/docs/en/<page>` unless
named here:
- `skill-authoring`: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
- `playwright.dev best-practices`: https://playwright.dev/docs/best-practices
- `git`: https://git-scm.com/docs/gitignore
- `git-docs`: https://git-scm.com/docs/git-diff, https://git-scm.com/docs/git-hash-object,
  https://git-scm.com/docs/gitattributes
- `pre-commit`: https://pre-commit.com/
- `google-small-cls`: https://google.github.io/eng-practices/review/developer/small-cls.html
  (CC-BY 3.0)
- `google-eng-practices`: https://google.github.io/eng-practices/review/reviewer/looking-for.html
  and Small CLs (CC-BY 3.0)
- `pep-8`: https://peps.python.org/pep-0008/; `pep-20`: https://peps.python.org/pep-0020/
- `validator`: the output of `claude plugin validate --strict`
- `established practice`: common test design practice, in this repo's own words
- `project rule`: this repo's own rule; no outside doc covers it

## Memory and context

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Commit a project `CLAUDE.md` (root or `.claude/CLAUDE.md`) | Shared context for every session | memory | MEM-1, MEM-3 |
| Keep each `CLAUDE.md` under 200 lines | Longer files lose adherence | memory | MEM-2 |
| Put only what Claude cannot infer in it: commands, gotchas, decisions | Everything else wastes context | best-practices | MAN-1 |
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
| Set `plansDirectory` to a folder in the repo (`docs/plans`) | Plan mode otherwise saves plans in `~/.claude/plans/`, where they are never reviewed with the change | settings | SET-4, `templates/claude/settings.json.template` |
| Start a repo from templates that already pass these checks | Setup gaps are fixed by copying, not by writing from memory | project rule | `templates/` (`tests/test_templates.py`), pointed to by `/agentic-sdlc:audit` |

## Subagents

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Every agent has `name` and a specific `description` | Delegation matches on the description | sub-agents | AGT-1 |
| Restrict tools (`tools` or `disallowedTools`) | Enforced by Claude Code, not by the prompt | sub-agents | AGT-2 |
| Set `model` per job: planning and review on `opus`, execution on `sonnet` (`verifier`, `docs-updater`, `build-change`). A skill's `model` covers only the turn the person starts with `/name` | Each job gets the model it needs whatever the session runs on | sub-agents, skills | AGT-3, `tests/test_manifests.py` |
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
| Steps a skill must not skip are a structured file checked by a script, and a hook holds the output until the check passes | Claude can skip a step written as prose; a script and a hook run whether or not it follows the skill | skill-authoring, skills, hooks | `/agentic-sdlc:test-change` (`qa_check.py`, hook `qa_report_gate`), `/agentic-sdlc:plan-change` (`plan_check.py`, hook `plan_approval`) |

## Hooks

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Reference scripts via `"$CLAUDE_PROJECT_DIR"` or `${CLAUDE_PLUGIN_ROOT}` | Hooks run from varying working directories | hooks | HK-1 |
| Test every hook script | A broken hook can block every session | hooks-guide | HK-2 |
| Stop hooks check `stop_hook_active` | Prevents an endless stop loop | hooks | HK-3 |
| Block with exit 2 + stderr, or JSON `permissionDecision`, never both | Defined behaviour | hooks | `commit_rules`, `qa_write_scope`, `qa_report_gate`, `plan_approval` (exit 2), `lint_on_edit` (JSON); pipe tests assert stdout is empty on exit 2 |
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
| Keep the plugin in its own folder, separate from dev files | Installs copy the whole plugin folder; a root `CLAUDE.md` in a plugin is not loaded | validator, plugins-reference | PLG-3, CI (`claude plugin validate --strict` refuses a root `CLAUDE.md` in a plugin) |
| Only manifests in `.claude-plugin/` | Components at the plugin root are what get loaded | plugins-reference | tests |

## Workflow

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Plan first, review the plan, then build | Cheaper to fix a plan than code | best-practices | `/agentic-sdlc:plan-change` (Gate 1), `plan-reviewer`, MAN-2 |
| Gate 1: nothing in the repo outside `docs/plans/` is written until the person types `/agentic-sdlc:build-change <plan path>`; an edited plan locks it again | A prose "wait for approval" is skipped when it is inconvenient; a command only the person can type is not | hooks, skills, project rule | `plan_approval` (`tests/test_plan_approval.py`), `/agentic-sdlc:build-change` (`disable-model-invocation`) |
| A change bigger than a small change gets a plan with checkable acceptance criteria and one Coverage row per criterion and UI contract item | Reviewers and tests check against a written definition of done instead of a guess | best-practices, project rule | `/agentic-sdlc:plan-change` (`plan_check.py`, run again by `plan_approval`), `plan-reviewer` |
| Plans, code and reviews follow a written engineering standard; a review finding is fixed only when it breaks a criterion, a rule, correctness or the standard, never for taste | A reviewer asked to find problems always finds some, and fixing every one adds layers and tests for cases that cannot happen | best-practices | `templates/AGENTS.md.template` (`## Engineering standard`, `tests/test_templates.py`), `plan-reviewer`, `/agentic-sdlc:dev` |
| Engineering standard: understand before changing, the simplest design for the stated need, fit the code that is there, code written to be read, errors handled where input arrives and never swallowed, tests that fail when the code breaks, one self-contained change, evidence for every "done" | The next person can read and change the code, and the change does what was approved and no more | google-eng-practices, pep-8, pep-20, best-practices | `/agentic-sdlc:dev` (`skills/dev/reference.md`, `tests/test_manifests.py`), `/agentic-sdlc:build-change` |
| QA findings are answered one by one: fixed, or disputed with a reason; a criteria finding changes the plan and goes back to Gate 1 | Nothing is waved away and nothing is fixed only to quiet the report | best-practices, project rule | `/agentic-sdlc:dev`, `plan_approval` |
| A role that talks to the user is a skill; a clean context (a new session or an agent) only where the job needs one | Subagents cannot ask the user questions, and a fresh agent must regather context the session already has | sub-agents, best-practices | `/agentic-sdlc:dev` (skill), `plan-reviewer` (agent) |
| Interview, then write a spec with a definition of done before planning | The build starts from a written target instead of a guess | best-practices | `/agentic-sdlc:spec` |
| Build each agent, skill and hook from the official docs that apply, cited in its plan's `## Sources` | A component built from memory drifts from what the vendor documents | project rule | `plan-reviewer` (fetches the cited pages), `tests/test_manifests.py` |
| Give Claude a pass/fail check and ask for the output as evidence | Proof instead of claims | best-practices | `verifier` |
| Check changes against the written rules before committing | Rules only matter if checked | best-practices | `rules-reviewer` |
| Reviewers read in full only what the change authored; copies, lockfiles, binaries and paths the repo marks `review-scope=list-only` in `.gitattributes` are listed, not read; docs outside the change are searched for removed paths and component names, and hits in reference docs are fixed before the commit | An unscoped review reads every copied fixture; a stale line in an untouched doc never shows in a diff | google-eng-practices, sub-agents, git-docs, plugins-reference | `/agentic-sdlc:commit` (`review_scope.py`, `snapshot.py`), `docs-updater`, `rules-reviewer` |
| A rule a script can check gets a test, not just a line in `AGENTS.md` | A reviewer agent can miss what a test never misses | project rule | `tests/test_ascii.py` (Plain ASCII), `tests/test_stdlib_only.py` |
| One flow doc per user flow, each with a `## Files` list, kept current with the code | Agents and people plan against docs that match the code | project rule | `/agentic-sdlc:docs-setup`, `docs-updater` in `commit`, DOC-1 |
| Docs change in the same commit as the code they describe, or the commit says why not | A check with no Claude in it catches commits that skipped `/agentic-sdlc:commit` | project rule | `docs_check.py` (git `commit-msg`, `Docs-checked:` trailer), DOC-2 |
| Keep the project in git | Without git nothing says which files are shared or ignored, so the sharing and secret checks cannot run | git | GIT-2 |
| Install the repo's pre-commit hooks in every clone | Hooks are per-clone; a fresh clone runs none | pre-commit | GIT-1 |
| Write browser tests to Playwright's best practices, with locators taken from the live page | Brittle selectors, fixed waits and shared data make e2e suites flaky | playwright.dev best-practices | `/agentic-sdlc:e2e-suite` (`skills/e2e-suite/reference.md`), `e2e_lint.py` |
| Keep a small change within 3 code files and 100 changed lines; anything bigger gets a full plan | Small changes are reviewed more thoroughly and are simpler to roll back | google-small-cls | `/agentic-sdlc:small-change` (`size_check.py`) |
| A small change skips the spec and the full plan: a short plan, a review and Gate 1 come before the edit, and it still goes through `/agentic-sdlc:commit` | The full cycle on a typo makes people bypass the toolkit; no design review makes a wrong fix cost a revert | project rule | `/agentic-sdlc:small-change`, `plan_approval` (`tests/test_manifests.py`) |
| Ask before planning when a size is near a limit, an always-too-big item might apply, or the work tree already has changes | A wrong guess about size costs a wasted plan or rides unrelated changes into the commit | project rule | `/agentic-sdlc:small-change` |
| Run `/security-review` before a push | It reviews the branch against origin's default branch, which is what the push publishes | commands | `/agentic-sdlc:commit` Gate 3 (`tests/test_manifests.py`) |
| A role skill holds the general standard and loads the task component the job needs | One entry point per role; each task keeps its own checked steps | project rule | `/agentic-sdlc:qa`, `/agentic-sdlc:dev` |
| Check a built change in a separate session that did not write it, started headless by the commit when the person asks for QA | "A second session is also the easiest independent reviewer you can get" | best-practices, headless | `/agentic-sdlc:commit`, `/agentic-sdlc:qa`, `/agentic-sdlc:test-change` |
| Review acceptance criteria for testability and negative scenarios; analyse risk, which sets test depth and order | An untestable criterion cannot be checked; the higher the risk, the more testing it gets | best-practices, established practice | `/agentic-sdlc:test-change`, `qa_check.py` |
| Design tests by technique, and test each criterion beyond its happy path | Defects cluster at boundaries, invalid inputs and error paths | established practice | `qa_check.py` |
| Test each behaviour at the level where it lives (unit, integration and API, e2e), each level for what only it can show, detailed cases at the faster levels | Each level finds a different kind of failure; a change usually needs more than one | established practice | `/agentic-sdlc:qa` (`skills/qa/reference.md`) |
| A test counts only if it asserts the outcome, has no logic, shows expected and actual, runs independently, and passes the checks for its level: unit (state over mocks, public interface), integration and API (real dependency or faithful fake, the contract, own data), e2e (the `e2e-suite` checklist) | Coverage shows code ran, not that its result was right; each level fails in its own ways | established practice, playwright.dev best-practices | `/agentic-sdlc:qa` (`skills/qa/reference.md`), `/agentic-sdlc:test-change` |
| The author writes the unit tests; an independent QA session, run when the person asks for it at the commit, writes the integration, API and e2e tests and judges the unit tests; a small change's author writes each level | The author's tests show what the author meant; a second session is the easiest independent reviewer | best-practices | `qa_check.py` (QA adds no unit test), `/agentic-sdlc:test-change` |
| The QA verdict is computed from the report by rule | A verdict written in prose can be softened; a rule over the rows cannot | project rule | `qa_check.py` |
| A skill or agent names the heading it points to, never a step, item or section number | A number goes stale when steps are added or renumbered, and says nothing to the reader | project rule | `tests/test_skill_refs.py` |
| QA writes test files and its reports only | QA that edits app code stops being independent | project rule | `qa_write_scope` |

## Writing

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Don't narrate actions; report outcomes, decisions needed and blockers | The diff and tool output already show what was done | project rule | `templates/AGENTS.md.template`, `rules-reviewer` |
| Comment only what the code cannot show; nothing self-explanatory | Restated code is noise that goes stale | project rule | `templates/AGENTS.md.template`, `rules-reviewer` |
| Reference docs state what is true now; by default delete removed things with no "deprecated" note or change story, and explain a removal only when a reader would otherwise be confused or add it back. Specs and plans keep the target they were written for | History lives in git; the rare reason that matters belongs in the docs; an intent doc rewritten to match the code no longer says what was decided | project rule | `templates/AGENTS.md.template` (`tests/test_manifests.py`), `rules-reviewer` |

## Security

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Review plugins and MCP servers before install | They run with your privileges | security | MAN-3 |
| Pin a plugin-shipped MCP server to an exact version, and pre-approve only the tools a skill needs | A floating version changes what runs without review; page content can steer a browser tool | security, mcp | `tests/test_manifests.py` |
| Run untrusted code in the sandbox, a devcontainer or a VM | Bash rules alone do not stop network access | security | MAN-4 |
| Secrets never in tracked files | Public repos are scanned and indexed | security | gitleaks (pre-commit, CI) |
