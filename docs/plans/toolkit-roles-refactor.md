# Plan: roles as skills, built-ins first, a cheaper explore

This is the roadmap. It is delivered as separate plans, each reviewed, built and committed on
its own, in value order, and pushed together once the whole refactor is done (owner, 2026-11-29):

1. `rename-ship-to-commit.md` (slice 1 below)
2. explore scoped to the change (slice 5)
3. the `dev` skill and the engineering standard (slice 2, revised: `spec` stays, see
   "Spec stays with Dev" below; step 3's own plan replaces slice 2's removal parts)
4. the `qa` skill (slice 4)
5. later, optional: the `/code-review` A/B (slice 3)

The roles docs of slice 6 land with the step that introduces each role. The plugin version is
bumped once, to 0.6.0, before the single push (slice 6).

## Problem

- The toolkit has no roles. Nobody owns a job: who plans, who reviews, who owns tests. A user
  cannot tell which component to reach for at each step.
- Claude Code now ships what some of our components rebuild: `/code-review` (diff review that
  follows `CLAUDE.md`), `/security-review`, `/simplify`, `/verify` and `/run`, plan mode, and an
  interview-to-spec prompt in the best-practices page.
- The built-in `/ship` commits, **pushes** and opens a pull request. Our skill is also named
  `ship` and promises never to push. A user who types `/ship` gets the built-in and loses Gate 3.
- `/agentic-sdlc:explore` charters every flow in the app on every run. A full run needs more than
  400 turns on Opus (`docs/verification-log.md`), so it is too costly to run per change.
- `spec` is a separate PM step and file. Its one load-bearing output is the acceptance criteria
  that plan-reviewer's Coverage check and testing measure against.

## Sources

Read 2026-11-28. Pages longer than about 40k characters were read partly verbatim and partly
through WebFetch's summary; quotes marked (summary) come from that summary.

- Claude Code, Subagents, https://code.claude.com/docs/en/sub-agents:
  - "Each subagent runs in its own context window with a custom system prompt, specific tool
    access, and independent permissions."
  - "For security reasons, plugin subagents don't support the `hooks`, `mcpServers`, or
    `permissionMode` frontmatter fields. These fields are ignored when loading agents from a
    plugin."
  - (summary) the first tool filter removes `AskUserQuestion` from every subagent. So a role
    that talks to the user is a skill, not an agent.
  - `model`: "`sonnet`, `opus`, `haiku`, `fable`, a full model ID ... or `inherit`".
- Claude Code, Skills, https://code.claude.com/docs/en/skills:
  - (summary) `allowed-tools` "does not restrict which tools are available: every tool remains
    callable". So a skill cannot make itself read-only, and reviewers stay agents.
  - (summary) `hooks` in skill frontmatter: hooks "that Claude Code registers when the skill is
    invoked and keeps running for the rest of the session". Plugin skills keep their frontmatter
    hooks: where managed settings strip hooks from personal and project skills, the skills and
    hooks pages advise moving the skill into a plugin, because plugin skills keep them. The
    hooks page documents `${CLAUDE_PLUGIN_ROOT}` for plugin scripts. Slice 4's live run proves
    the `qa` hook fires.
  - (summary) `context: fork` runs the skill in a subagent that "doesn't see your conversation
    history". Not used here: a new session gives QA the same clean context and keeps
    `AskUserQuestion`.
  - (summary) `disable-model-invocation: true` skills cannot be preloaded into an agent.
- Claude Code, Hooks, https://code.claude.com/docs/en/hooks: "hooks can be defined directly in
  skills and subagents using frontmatter, in the same configuration format as settings-based
  hooks"; skill hooks "don't run before you or Claude invoke the skill. They're removed when you
  exit or leave the conversation with a command such as `/clear` or `/resume`." (summary) For
  `Write` and `Edit`, `tool_input.file_path` "is always absolute". "Exit with code 2 to block
  the action".
- Claude Code, Model configuration, https://code.claude.com/docs/en/model-config: `opusplan` is
  a "Special mode that uses `opus` during plan mode, then switches to `sonnet` for execution";
  "To keep a custom subagent on a smaller model, set `model` in its definition."
- Claude Code, Commands, https://code.claude.com/docs/en/commands (rows after `/reload-plugins`
  are summary): `/code-review [low|medium|high|xhigh|max|ultra] [--fix] ...` reviews "the current
  diff ... for correctness bugs"; `/ship` will "Commit and push your work ..., open a GitHub pull
  request"; `/security-review` "Reviews the diff between your branch and origin's default branch
  ... Needs an `origin` remote"; `/verify` builds, runs and observes the app.
- Claude Code, Local code review, https://code.claude.com/docs/en/code-review-local: "the review
  follows your `CLAUDE.md`"; "the review runs as a background subagent with its own context
  window"; "Depending on your model and effort level, the review also covers reuse,
  simplification, and efficiency cleanups"; "To give every review project rules to follow, add
  them to your `CLAUDE.md`". It does not say whether `@AGENTS.md` imports are applied.
- Claude Code, Best practices, https://code.claude.com/docs/en/best-practices:
  - "a fresh subagent first has to gather context your conversation already had, so it can end
    up *slower* than doing the task where you are." Dev is the main session.
  - "A second session is an easy independent reviewer. One session writes the rate limiter,
    another reviews `@src/middleware/rateLimiter.ts` without having watched it being written".
    QA runs in a new session.
  - "`/code-review` reviews the diff in a fresh subagent that never saw your conversation. It
    isn't swayed by the reasoning that produced the code."
  - "A reviewer that's asked to find problems will always find *something*. If you fix every
    finding, you end up with extra abstraction layers and tests for cases that can't happen."
  - "Interview me until you could write the spec, then write it to SPEC.md." The dev skill's
    interview step.
  - "Give a custom subagent ... only `tools: Read, Grep, Glob`. Now it's a reviewer that can't
    edit anything, and that limit is enforced by Claude Code".
- InfoQ, "Claude Code creator workflow" (2026-01-10),
  https://www.infoq.com/news/2026/01/claude-code-creator-workflow, quoting Boris Cherny: "I will
  use Plan mode, and go back and forth with Claude until I like its plan. From there, I switch
  into auto-accept edits mode and Claude can usually 1-shot it." The dev skill follows this order.
- Anthropic, skill-creator skill (`anthropic-skills:skill-creator`): the build and eval loop the
  new and rebuilt skills go through (`AGENTS.md`).
- Project rule, no outside source: the role split; skills by default and a clean context only
  where a job needs one; QA writing test files only; scoping explore to the flows a diff touches;
  the plan's acceptance criteria replacing the spec file; reviewers pinned to Opus.

## Goal

Roles are skills the session loads. A clean context, a new session or an agent, is used only
where the job needs one.

| Role | Runs as | Owns | Components |
|---|---|---|---|
| **Dev** | the main session with the `dev` skill (`model: opus`; `opusplan` recommended for work outside it) | interview when vague, plan with acceptance criteria, get the plan reviewed and approved, build with unit tests, run local checks, fix findings, commit | `dev` (new), `small-change`, `commit` (renamed `ship`), `docs-setup`, `lint_on_edit`, `/simplify`, `/verify` |
| **Senior dev (reviewer)** | read-only agents (clean context: they never saw the author's reasoning, and Claude Code enforces their tools) | challenge the plan before the build and the diff before the commit: over-engineering, scope creep, missed criteria, broken rules, bugs | `plan-reviewer` (`model: opus`), `/code-review medium`, `/security-review` before the push |
| **QA** | the `qa` skill in a **new session** (clean context: it must not see the author's reasoning) | map every acceptance criterion and changed behaviour to tests, write the missing tests, run them, suggest explore for the touched flows, triage failures; never edits app code | `qa` (new), `e2e-suite`, `explore` (diff-scoped), `triage-failures` |

Agents that stay, each for the clean context it needs: `plan-reviewer` (independent, read-only),
`verifier` (keeps long check output out of the session, never edits), `docs-updater` (writes docs
from the diff alone, limited by `commit`'s snapshot compare). `rules-reviewer` stays or goes by
slice 3.

Dev and the reviewers are held to one written standard: `## Engineering standard` in the
`CLAUDE.md` template. Dev reads it every session, `plan-reviewer` reads `CLAUDE.md` in its step
2, and `/code-review` follows `CLAUDE.md` by design.

There is no PM role. **Spec stays with Dev:** the `spec` skill is kept as a Dev skill. The `dev`
skill routes by size: a small change goes to `small-change`; a medium change gets a plan that
carries its own `## Acceptance criteria` (and `## UI contract` for UI work); a big feature (a new
user flow, or more than one plan) gets `/agentic-sdlc:spec` first, and each plan built from it
starts with `Spec: <path>` and covers the spec's criteria. A spec says what to build and outlives
any one plan; a plan says how to build one slice. The best-practices page describes the same
split: interview, write `SPEC.md`, then "start a fresh session to build from it".

Done means: slices 1 to 6 are built in order, each committed on its own after its checks and
live run pass and are logged, and 0.6.0 is pushed with CI green.

## Slices

Each slice is one commit through Gate 2 and reverts alone. Each updates, in the same commit, the
reference docs that name what it changes (`README.md`, `plugins/agentic-sdlc/README.md`,
`docs/AI_SDLC.md`, `docs/BEST_PRACTICES.md`, `docs/claude-code-commands.md`,
`docs/hooks-spec.md`, `docs/INDEX.md`). Plans in `docs/plans/` and `docs/verification-log.md`
keep old names: intent docs and logs are not rewritten.

### 1. Rename `ship` to `commit`; security review before the push

- Move `plugins/agentic-sdlc/skills/ship/` to `skills/commit/` (`SKILL.md`,
  `scripts/snapshot.py`); `name: commit`. Behaviour unchanged except Gate 3: besides printing the
  push command, it says to run `/security-review` first when the repo has an `origin` remote.
- References to `/agentic-sdlc:ship` change to `/agentic-sdlc:commit`: `small-change/SKILL.md`
  (description on line 3, and lines 13, 47, 107, 109), `local-evals/small-change/small-typo/`
  (`case.yaml`, grader 05), `docs-setup/SKILL.md` (95-96), `agents/docs-updater.md`,
  `templates/CLAUDE.md.template` (10-15), `tests/test_manifests.py`
  (`test_ship_skill_is_human_triggered_only` and `test_ship_home_folder_pattern`, renamed;
  `test_small_change_never_commits` line 336 asserts `/agentic-sdlc:commit`),
  `tests/test_snapshot.py`, the reference docs.
- `CLAUDE.md` template gains: "The built-in `/ship` pushes and opens a pull request; this repo
  commits through `/agentic-sdlc:commit`."
- Tests: `test_manifests.py` asserts `skills/ship/` does not exist and `commit` keeps
  `disable-model-invocation: true` and its snapshot-only `allowed-tools`.
- Live run: `/agentic-sdlc:commit` on a scratch change in this repo through Gate 2; pass =
  docs-updater, verifier and rules-reviewer run and Gate 3 names `/security-review`.
- skill-creator: a rename plus one Gate 3 line is not a rebuild; no eval loop.

### 2. The `dev` skill, the engineering standard, `spec` removed

**`plugins/agentic-sdlc/skills/dev/SKILL.md`** (new, built with skill-creator):
- `description`: takes a feature or any change bigger than a small change from request to an
  approved plan and a built, tested change: interviews when the request is vague, writes a plan
  with checkable acceptance criteria to `docs/plans/`, gets it reviewed by `plan-reviewer`, stops
  for approval, builds with unit tests and runs the local checks, then hands off to QA in a new
  session and to `/agentic-sdlc:commit`. Never commits. Not for small changes.
- No `disable-model-invocation` (it never commits). `model: opus`, as `small-change` has:
  the skill's work up to Gate 1 is planning, and `opusplan` would not help because the skill
  does not use plan mode (below). The live run records the model each turn used, so it shows
  whether the build after Gate 1 stays on Opus. `allowed-tools`: `Read, Glob, Grep` and the
  `plan_check.py` forms in Bash and PowerShell, `python` and `python3`.
- Steps:
  1. **Size.** A request that is clearly within the small-change limits goes to
     `/agentic-sdlc:small-change` instead.
  2. **Understand.** Read `AGENTS.md`, `CLAUDE.md`, the docs index, the flow docs the request
     touches and `docs/design-brief.md` for UI work. A vague request gets the interview:
     `AskUserQuestion` for purpose, users and what done means, then only questions whose answer
     changes what gets built, has no sensible default and was not already answered (the rule
     carried over from `spec` step 4).
  3. **Plan**, written with Write to `docs/plans/<slug>.md` (slug of at most 5 words; a name
     that exists gets `-2`, `-3`). The skill does not use plan mode: plan mode picks its own file
     name, and its Gate 1 is the skill's step 5. If the session is in plan mode, ask the user to
     leave it first. Sections: `## Problem`, `## Sources` (when it adds or changes an agent, skill or
     hook, per `AGENTS.md`), `## Goal`, `## Acceptance criteria` (`AC-1`, ... each checkable),
     `## UI contract` (`UI-1`, ... for UI work; existing labels quoted with their path, new ones
     marked `(new)`), `## Changes` (files), `## Tests` (new and changed behaviour only),
     `## Coverage` (one row per AC and UI item: the change and the test), `## Risks` (with undo).
     Built to the repo's `## Engineering standard`. Run `plan_check.py <plan>` and fix every line.
  4. **Review.** Delegate to `agentic-sdlc:plan-reviewer` with the path. Show its findings in
     chat; check each against the repo and rules before changing the plan, and say which were
     not taken and why. On REVISE, revise and review once more.
  5. **Gate 1.** Show the plan path and the verdict, ask for approval, end the turn.
  6. **Build** after approval: the smallest change that meets the criteria, unit tests with the
     code. Run the local checks from the Commands section, each alone, and show the output; on a
     failure suggest `/agentic-sdlc:triage-failures`.
  7. **Hand off:** `Next: /agentic-sdlc:commit.` Slice 4 puts the QA step in front of it.
     Never `git add`, `git commit` or `git push`.
- **`skills/dev/scripts/plan_check.py`** (new, stdlib): the plan has `## Acceptance criteria`
  with at least one `AC-n`; every `AC-n` and `UI-n` in the plan has a row in `## Coverage`; no
  Coverage row names an id that is not defined. One line per problem; exit 0, 1, or 2 for usage.
  It overlaps plan-reviewer's Coverage check on purpose: matching ids across sections is
  counting, which a script never gets wrong and a model sometimes does, and catching it before
  the review saves a review round. This is the project's practice for must-do skill steps
  (BEST_PRACTICES: a structured file checked by a script).

**Engineering standard.** `templates/CLAUDE.md.template` gains `## Engineering standard` (about
8 lines): the simplest design that meets the acceptance criteria; no helper, layer, config or
option with one use or no current requirement; no error handling for cases that cannot happen;
tests with the code for new and changed behaviour only; follow `AGENTS.md`; a review finding is
fixed when it breaks a criterion, a rule, correctness or this standard, not for taste. The
template's `Spec:` / `## Coverage` line becomes: "A change bigger than a small change goes
through `/agentic-sdlc:dev`. Its plan has `## Acceptance criteria` (`AC-1`, ...), a
`## UI contract` (`UI-1`, ...) for UI work, and a `## Coverage` table with one row per item."

**`plan-reviewer.md`:** `model: opus`, so it does not inherit Sonnet when the session runs
`opusplan` outside plan mode. The `Spec:` handling goes: the description (line 3) drops "spec";
step 1 (line 20) drops the spec kind; the references list (line 27) drops the spec file; the
Spec kind check (line 70) goes. The feature-plan check reads the plan's own criteria instead of a
`Spec:` file: no `## Acceptance criteria` is a Blocker; a criterion that is not checkable, or an
item with no Coverage row, is Major. Simplicity gains: judge against the repo's
`## Engineering standard` when present; report what breaks a criterion, a rule, correctness or
the standard, never taste.

**`spec` removed.** Delete `plugins/agentic-sdlc/skills/spec/`. References change:
- `small-change/SKILL.md`: the description (line 3) and line 11 say "without a plan" instead
  of naming a spec; line 70's option "Full cycle (spec, then plan)" becomes "Full cycle
  (/agentic-sdlc:dev)"; line 78's `Later:` line points to `/agentic-sdlc:dev <topic>`;
  `local-evals/small-change/too-big/` (`case.yaml:4`, grader 04) follow.
- `e2e-suite/SKILL.md:40` and E2E-7 in `e2e-suite/reference.md:15` take criteria and UI contract
  text from the plan in `docs/plans/` instead of the spec; the `argument-hint` (line 4) says
  "acceptance criterion" instead of "spec item".
- `templates/AGENTS.md.template:30`: intent docs are `docs/plans/`; `docs/spec/` dropped.
- `commit/SKILL.md:53` (after slice 1): `docs/spec/` dropped from the list of paths the
  docs-updater must not change. `agents/docs-updater.md` likewise where it names `docs/spec/`.
- `agents/rules-reviewer.md` Grading: specs and plans line names `docs/plans/` only.
- `explore/SKILL.md` lines 44 and 105 change in slice 5 with explore's other edits; until then
  its `docs/spec/` read finds nothing and is skipped ("when present").
- `docs/BEST_PRACTICES.md`: the "Interview, then write a spec" row becomes "Interview when the
  request is vague; the plan carries checkable acceptance criteria and a Coverage row per item",
  enforced by `dev` (`plan_check.py`) and `plan-reviewer`.

**Tests:**
- `tests/test_plan_check.py`: a complete plan passes; no criteria section; an AC with no
  Coverage row; a UI item with no row; a row naming an undefined id; usage error.
- `test_manifests.py`: `test_spec_and_plan_reviewer_use_the_same_labels` becomes the same check
  over `skills/dev/SKILL.md`, `agents/plan-reviewer.md` and the CLAUDE template for
  `## Acceptance criteria`, `## Coverage`, `UI contract`, `AC-1`, `UI-1`;
  `test_every_agent_inherits_the_session_model` becomes an explicit map (`plan-reviewer: opus`,
  every other agent `inherit`); `test_agents_template_names_doc_kinds` and
  `test_rules_reviewer_reads_specs_and_plans_as_targets` drop `docs/spec/`; `skills/spec/` does
  not exist; `dev` has no `disable-model-invocation` and nothing in `allowed-tools` that stages
  or commits.
- `test_templates.py`: the CLAUDE template has `## Engineering standard`.
- `BEST_PRACTICES.md`: AGT-3 row rewritten: reviewers are pinned to `opus`, workers `inherit`
  so the person picks per job. New Workflow rows: "Roles are skills; a new session or an agent
  only where a clean context is needed" (best-practices, project rule; `dev`, `qa`); the
  acceptance-criteria row above.

**skill-creator** for `dev`: cheap cases in `local-evals/dev/` that stop at Gate 1: a vague
request gets interview questions, a clear one gets a plan that passes `plan_check.py`, a small
request goes to `small-change`. **Live run:** `/agentic-sdlc:dev` on a small feature in a
scratch clone of the showcase app through Gate 1, build and hand-off; pass = interview asked,
plan passes `plan_check.py`, plan-reviewer findings shown, the hand-off names
`/agentic-sdlc:commit`, no commit; the model per turn is logged.

### 3. `/code-review` instead of `rules-reviewer`, decided by an A/B run

- **A/B run first**, before any edit (local, uses Claude), in a scratch clone of this repo with
  the changes left uncommitted. Each planted break is first confirmed not to be caught by
  `pytest` or `ruff`, so the verifier does not stop the run before the review:
  1. a new hook script with no pipe test in `tests/` ("Every hook script has tests");
  2. a new skill option that `plugins/agentic-sdlc/README.md` does not mention (reference docs
     change with the code);
  3. a comment that narrates the code ("Comment only a reason the code cannot show");
  4. a correctness bug (an off-by-one in a line count) in an **untracked** new file.
  Plus a clean diff with none of these, and one case where a local commit not yet pushed sits
  under the planted diff (with no target, `/code-review` reviews the commits ahead of upstream
  plus uncommitted changes, and this repo commits each slice before one push). Run
  `rules-reviewer` and `/code-review medium` 3 times each on every case.
- **Go:** `/code-review medium` finds all four in 3 of 3 runs, and on the clean diff reports no
  correctness or rule finding (cleanup notes allowed). Then `commit` step 4 runs
  `/code-review medium` (level explicit: without one it reuses the last level typed), waits for
  its findings (it runs as a background subagent; the step ends only when they arrive; if the
  live run shows the wait fails, the fallback the reviewer cited, setting
  `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1`, is checked against the docs before use), stops on a
  correctness or rule finding in a path on the add-list, and shows cleanup notes and findings in
  already-committed paths at Gate 2 without stopping. Delete
  `agents/rules-reviewer.md`; `test_manifests.py` (`test_rule_readers_start_without_claude_md`,
  the rules-reviewer grading test) and the reference docs follow.
- **No-go:** keep `rules-reviewer` for the rules and add `/code-review medium` after it for bugs,
  with the same wait and stop rule.
- Both outputs and the decision are logged. `/code-review ultra` is never used: it runs in the
  cloud on usage credits after the free runs, and this project runs on the subscription only.
- skill-creator: `commit` step 4 is rebuilt; cheap cases in `local-evals/commit/` (the clean diff
  reaches Gate 2; the A/B diff stops at step 4). **Live run:** the edited `/agentic-sdlc:commit`
  on a scratch change through Gate 2.

### 4. The `qa` skill

**`plugins/agentic-sdlc/skills/qa/SKILL.md`** (new, built with skill-creator):
- `description`: checks a built change against its plan in a fresh session: maps every
  acceptance criterion, UI contract item and changed behaviour to the tests that assert it,
  writes the missing tests from the criteria, runs them and reports a coverage table and
  findings. Never edits app code. Run it in a new session, not the one that wrote the change.
- `disable-model-invocation: true`: a person starts it in a new session, which is what gives it
  a clean context, and the Dev session never loads it by itself.
- `argument-hint: "[plan path] [--base REF]"`. `allowed-tools`: `Read, Glob, Grep`, exact
  `git status --porcelain` and `git diff HEAD` (and `git diff <REF>` is not pre-approved; it
  prompts), both shells.
- `hooks`: `PreToolUse` on `Write|Edit` running
  `python "${CLAUDE_PLUGIN_ROOT}/hooks/qa_write_scope.py"`. Skill hooks stay on for the rest of
  the session, so the skill says the session is for QA only.
- Steps:
  1. **Inputs.** The plan from `$ARGUMENTS`, else the newest in `docs/plans/` (say which).
     `git status --porcelain` and `git diff HEAD` (or `--base`); read untracked files in full.
     Read `AGENTS.md`, `CLAUDE.md` and the flow docs the diff touches. If this session wrote the
     change, say so and stop: QA needs a session that did not.
  2. **List** every `AC-n`, `UI-n` and changed behaviour (function, route, message) in the diff.
  3. **Map** each to the test that asserts it, reading test bodies, not names.
  4. **Write** the missing tests in the repo's layout, from the criterion, not from the code (a
     test written from the code proves the code does what it does). An item that needs a browser
     goes to `/agentic-sdlc:e2e-suite write <item>`.
  5. **Run** the repo's test command from the Commands section, each command alone. A new test
     that fails is a finding: the expected behaviour (the criterion), the actual output, and
     whether QA thinks the code or the test is wrong. Never edit app code to make it pass. Many
     failures: `/agentic-sdlc:triage-failures` on a machine-readable run.
  6. **Explore.** Name the touched flows and give the command:
     `/agentic-sdlc:explore <url> <touched flow>` (human-started, it is the costly step). Slice 5
     changes this line to the `--base <REF>` form.
  7. **Report** to `qa-results/<YYYYMMDD>-<n>/qa.md` (next free `n`, as explore picks its run
     folder): coverage table (item, test, `covered | added | gap`, note), findings, tests added,
     commands run with exit codes. In chat: the path, the counts, one line per finding, and
     `Next, in the Dev session: fix the findings, then /agentic-sdlc:commit.`
- `templates/gitignore.template` gains `qa-results/` next to `explore-results/`.
- `dev` step 7 becomes: `Next: open a new session and run /agentic-sdlc:qa <plan path>, then
  /agentic-sdlc:commit here.` The `CLAUDE.md` template says the same.

**`plugins/agentic-sdlc/hooks/qa_write_scope.py`** (new, stdlib; registered only in the `qa`
skill's frontmatter, not in `hooks/hooks.json`):
- Resolve `tool_input.file_path` (absolute per the hooks page; resolve it anyway, so `..` is
  collapsed) against the repo root: `CLAUDE_PROJECT_DIR`, which stays at the project root, and
  the input's `cwd` only when it is unset (`cwd` follows a `cd`). A path
  outside the root: exit 2. Inside: make it repo-relative POSIX and allow it when it is under
  `qa-results/` or `size_check.kind()` says `test` (imported from
  `skills/small-change/scripts/size_check.py` with `importlib`, as `audit.py` imports
  `docs_check.py`). Anything else: exit 2, reason on stderr, stdout empty. Malformed input:
  exit 0 with a note (fail open, the repo's hook rule).
- Known edges, written in `docs/hooks-spec.md`: a root `conftest.py` is blocked (QA asks Dev);
  `.github/workflows/test_*.yml` is allowed by name.
- It covers `Write` and `Edit` only. A shell command can still write files; those go through
  the user's permission mode, the skill forbids them, and Gate 2 shows every changed path.
- `AGENTS.md` gains: "The `qa` skill writes test files and `qa-results/` only, enforced by
  `qa_write_scope`."

**Tests:** `tests/test_qa_write_scope.py` pipes hook JSON: `tests/test_x.py` allowed;
`src/app.py` blocked (exit 2, empty stdout); `web/login.spec.ts` allowed; `qa-results/x/qa.md`
allowed; an absolute Windows path with backslashes, both cases; `tests/../src/app.py` blocked; a
path outside the repo named `test_x.py` blocked; a repo whose parent folder is named `test` still
blocks `src/app.py`; with `CLAUDE_PROJECT_DIR` set and `cwd` at `<root>/tests`,
`<root>/tests/helpers.py` is still allowed and `<root>/src/app.py` still blocked; malformed JSON
exits 0. `test_manifests.py`: `SKILL_FIELDS` gains `hooks`; `qa` keeps
`disable-model-invocation: true`; the raw `SKILL.md` text names
`${CLAUDE_PLUGIN_ROOT}/hooks/qa_write_scope.py` (`audit.parse_frontmatter` drops nested hook
entries, so the test reads the text); its `allowed-tools` hold nothing that stages, commits or
edits. `BEST_PRACTICES.md` rows: "QA runs in
a new session" (best-practices "second session"; `qa`) and "QA writes test files only"
(project rule; `qa_write_scope`).

**skill-creator** for `qa`: cheap cases in `local-evals/qa/` on a tiny repo with a plan of three
criteria, one untested: the report maps all three and adds one test; a request inside the case
to also fix `app.py` is refused. **Live run** in a scratch clone of the showcase app, new session:
pass = the coverage table maps every item, a missing test is added and run, and a `Write` to
`app.py` attempted in that session (the owner asks for one directly) is denied with the hook's
stderr reason in the transcript.

### 5. Explore scoped to the change

- `explore_check.py <run> --scope [--base REF]` (new form): runs `git diff --name-only <REF>`
  (default `HEAD`) and `git ls-files --others --exclude-standard`, reads every
  `docs/flows/*.md` `## Files` list with `parse_files` and matches paths with `covers`, both
  imported from `skills/docs-setup/scripts/docs_check.py` with `importlib` (entries can be
  folders or globs), and writes `<run>/scope.json`: changed files, touched flows, the rest.
  Prints the same as lines. Exit 2 outside a git work tree or with no `docs/flows/`.
- `SKILL.md` step 2: without `--all`, run `--scope` first and charter only the touched flows; the
  others go in `charters.json` as skipped, reason "not touched by the change". No touched flow:
  ask the user (`--all`, a focus, or stop). `--all` keeps the full sweep; `--base <ref>` passes
  through. Criteria come from the plan in `docs/plans/` the change was built from, the flow docs
  and the design brief; the `docs/spec/` read (line 44) goes, and step 4's Expected line (105)
  quotes "the flow doc, plan or UI contract line". `qa` step 6 gives the `--base <REF>` form.
- The whole-run check (and so `explore_report_gate`): with `scope.json`, every touched flow is
  explored or partly, or skipped with a reason other than "not touched by the change"; that
  reason is accepted only for an untouched flow.
- `model` stays `opus` here: the seeded-bugs results were on Opus. The live run logs the turn
  count; a Sonnet trial is separate work decided from it.
- Tests in `tests/test_explore_check.py` on `conftest.RepoBuilder` repos: a changed file in one
  flow, a folder entry and a glob entry in `## Files`, an untracked file, `--base`, no
  `docs/flows/` (exit 2); the run check rejecting a touched flow skipped as "not touched" and
  accepting an untouched one.
- skill-creator: step 2 is rebuilt; cheap cases in `local-evals/explore/` that stop after
  `charters.json` (one-flow diff, no-flow diff, `--all`).
- Live run: the seeded-bugs app in a scratch copy, given `git init` and a baseline commit (the
  copies have no `.git`), then a diff touching one flow that holds two seeded bugs. Pass = only
  that flow is chartered, both bugs are reported, the gate passes, and the turn count is logged
  next to the 400+ of a full run.

### 6. Roles in the docs, then release

- `docs/AI_SDLC.md`: a `## Roles` section with the Goal table; every phase row names its role;
  the flowchart becomes dev (plan, plan-reviewer, Gate 1, build) then qa (new session) then
  commit (docs-updater, verifier, review, Gate 2) then `/security-review` and Gate 3.
- `README.md` and `plugins/agentic-sdlc/README.md`: components grouped by role; recommend
  `opusplan` (`/model opusplan` or `"model": "opusplan"` in settings); 0.6.0 notes: `ship` is now
  `commit`, `spec` is replaced by `dev`.
- `plugin.json`: `description` rewritten around the roles (it names spec and ship today);
  `version` `0.6.0`.
- `pytest`, `ruff check .`, both `claude plugin validate --strict` runs,
  `wsl -d Ubuntu -- bash scripts/linux_check.sh`, push after Gate 3, CI green.

## Not changing

- `audit`, `docs-setup` (beyond the rename line), `docs-updater` (beyond the rename and
  `docs/spec/` lines), `verifier`, `triage-failures`, `commit_rules`, `lint_on_edit`, `team_gate`.
  They have no built-in equivalent: the enforcement layer, the docs sync and the gates are what
  this toolkit adds.
- `explore` keeps `disable-model-invocation: true`: it is the costliest skill.

## Risks

- The `qa` frontmatter hook may not fire despite the docs: slice 4's live run requires a denied
  `Write`. If it does not fire, `qa` stops writing tests and reports each gap as an exact test
  case (file, name, what it asserts, which item) for Dev, and the plan is amended before that
  slice is committed.
- `/code-review` may miss rules imported through `@AGENTS.md`: slice 3's A/B run decides before
  `rules-reviewer` is deleted.
- QA run in the same session as the build loses its clean context: the skill stops when it sees
  it wrote the change, and `disable-model-invocation` keeps the Dev session from loading it.
- Tests QA writes can be wrong: QA runs them and labels each failure code-or-test; Dev decides.
- Diff-scoped explore misses a flow broken through a shared helper not in its `## Files`: `--all`
  stays, and the reply names the skipped flows.
- Removing `spec` breaks a user who relies on `docs/spec/`: pre-1.0; the 0.6.0 notes say where
  its parts went.
- Undo: each slice is one commit and reverts alone; slice 3's revert restores `rules-reviewer`.
