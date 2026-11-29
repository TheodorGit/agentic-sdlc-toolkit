# Plan: the `dev` skill and the engineering standard

Step 3 of `docs/plans/toolkit-roles-refactor.md` (its slice 2, revised: `spec` stays as a Dev
skill, so none of slice 2's removal parts apply).

## Problem

- No component takes a change that is bigger than a small change from the request to built,
  tested code. The `CLAUDE.md` template only says, in prose, to plan in plan mode and send the
  plan to `plan-reviewer` (`templates/CLAUDE.md.template` lines 4-9). Nothing checks that the
  plan has criteria, that it was reviewed, or that a person approved it before the build.
- A plan written without a spec has no acceptance criteria. `plan-reviewer`'s Coverage check
  runs only when the plan has a `Spec:` line (`agents/plan-reviewer.md:61-63`), so a medium
  change is reviewed against nothing a test can check.
- There is no written standard for "simple enough". `plan-reviewer` has its own Simplicity
  list, the template has none, and the best-practices page warns that a reviewer "will always
  find *something*", so fixing every finding adds layers.

## Sources

Read 2026-11-29 unless marked.

- Claude Code, Skills, https://code.claude.com/docs/en/skills:
  - `model`: "Model for the turn when you [run this skill with `/name`]"; "When Claude runs
    the skill, the session keeps its model." So `model: opus` covers a `/agentic-sdlc:dev` run,
    not one Claude starts; the live run logs the model of every turn.
  - `disable-model-invocation`: "Use this for workflows with side effects or that you want to
    control timing, like `/commit`, `/deploy`". `dev` never commits or pushes, so Claude may
    start it, as it may start `small-change`.
  - `allowed-tools`: "Tools Claude can use without asking permission during the turn that
    invokes this skill. The grant clears when you send your next message", while the skill
    content "stays in context". So the build after Gate 1 runs under the user's own permission
    mode, and the skill pre-approves only what the first turn needs.
- Claude Code, Best practices, https://code.claude.com/docs/en/best-practices:
  - "Interview me until you could write the spec, then write it to SPEC.md." and "Once
    `SPEC.md` exists, start a fresh session to build from it, so the build begins with a clean
    context and a written definition of done." This is why a big feature goes to
    `/agentic-sdlc:spec` first and the plan is written in a fresh session.
  - "Give Claude something it can run that comes back pass or fail." The build runs the repo's
    checks and writes tests for each criterion.
  - "A reviewer that's asked to find problems will always find *something*. If you fix every
    finding, you end up with extra abstraction layers and tests for cases that can't happen."
    The engineering standard and the review step's "check each finding" rule answer this.
- Claude Code, Subagents, https://code.claude.com/docs/en/sub-agents (read 2026-11-28 for the
  roadmap): the first tool filter removes `AskUserQuestion` from every subagent (summary of the
  page), so a role that interviews the user is a skill, not an agent. `model` takes "`sonnet`,
  `opus`, `haiku`, `fable`, a full model ID ... or `inherit`", and "To keep a custom subagent on
  a smaller model, set `model` in its definition" (Model configuration page): the agent pins
  under Models per job use that field.
- Project rule: planning and review on Opus, execution on Sonnet (owner); no outside doc sets
  which job gets which model.
- InfoQ, "Claude Code creator workflow", https://www.infoq.com/news/2026/01/claude-code-creator-workflow
  (read 2026-11-28), quoting Boris Cherny: "I will use Plan mode, and go back and forth with
  Claude until I like its plan. From there, I switch into auto-accept edits mode and Claude can
  usually 1-shot it." The skill keeps that order: plan, review, approval, then the build.
- `docs/BEST_PRACTICES.md`, Skills: "Steps a skill must not skip are a structured file checked
  by a script, and a hook holds the output until the check passes" (skill-authoring, skills,
  hooks). `plan_check.py` is that script for the plan. No hook holds it: the plan's next reader
  is `plan-reviewer` and then the person at Gate 1, who both see the plan itself, and a hook on
  every Write under `docs/plans/` would block drafting.

## Goal

`/agentic-sdlc:dev <request or spec path>` takes a change from request to a built, tested,
uncommitted change, with one human gate (Gate 1) between the reviewed plan and the build:

1. **Route by size.** A request clearly within the small-change limits goes to
   `/agentic-sdlc:small-change` (the skill starts it with the Skill tool and follows it instead).
   A big feature, meaning a new user flow or work that needs more than one plan, with no spec
   given, stops with `Next: /agentic-sdlc:spec <topic>, then /agentic-sdlc:dev <spec path> in a
   fresh session.` Everything else, and any run given a spec path, gets a plan.
2. **Understand.** Read `AGENTS.md`, `CLAUDE.md`, the docs index, the flow docs the request
   touches, `docs/design-brief.md` for UI work, and the spec when given. A vague request with
   no spec gets the interview: `AskUserQuestion` for purpose, users and what done means, then
   only questions whose answer changes what gets built, has no sensible default and was not
   already answered (`spec` step 4's three tests).
3. **Plan**, written with Write to `docs/plans/<slug>.md` (slug of at most 5 words; a name that
   exists gets `-2`, `-3`). Not in plan mode: plan mode picks its own file name and has its own
   approval step, and the skill's Gate 1 is that step. If the session is in plan mode, ask the
   user to leave it. Sections:
   - `Spec: <path>` as the first line when built from a spec;
   - `## Problem`; `## Sources` when the repo's rules ask for one; `## Goal`;
   - `## Acceptance criteria` (`- AC-1: ...`, each checkable) and, for UI work,
     `## UI contract` (`- UI-1: ...`; an existing label quoted with its path, a new one marked
     `(new)`), only when there is no spec. With a spec, the plan defines no criteria of its
     own: it covers the spec's `AC-n` and `UI-n`, and a missing criterion goes back to the
     spec as an open question. This keeps one set of ids per change;
   - `## Changes` (files), `## Tests` (new and changed behaviour only), `## Coverage` (one
     table row per `AC-n` and `UI-n`: `| AC-1 | <change> | <test> |`), `## Risks` (with undo).
   Built to the repo's `## Engineering standard` when it has one. Then run
   `python "${CLAUDE_SKILL_DIR}/scripts/plan_check.py" <plan>` alone and fix every line.
4. **Review.** Delegate to `agentic-sdlc:plan-reviewer` with the plan path. Show its findings
   in chat. Check each against the repo and its rules before changing the plan; say which were
   not taken and why. On REVISE, revise and review once more.
5. **Gate 1.** Show the plan path, the verdict, the findings and what changed; ask for
   approval; end the turn. Nothing is built in the same turn.
6. **Build**, only after an explicit approval: the smallest change that meets every
   criterion, to the engineering standard, with a test for each Coverage row's test. Run each
   check in the repo's Commands section alone and show its output. On a failure, stop, show
   the failing lines and suggest `/agentic-sdlc:triage-failures`. A criterion that turns out
   not to be buildable as written stops the build and goes back to the user; the plan is not
   quietly changed.
7. **Report:** the plan path, the files changed, each Coverage row with the test that now
   covers it, and the check table. End with `Next: run /agentic-sdlc:commit <summary>.` Never
   `git add`, `git commit` or `git push`. Step 4 of the roadmap puts the QA step in front of the
   commit line.

Done means: the checks pass, the skill-creator eval loop and the live run pass and are logged,
and the step is committed. It is pushed with the rest of the refactor.

## Changes

### `plugins/agentic-sdlc/skills/dev/SKILL.md` (new, built with skill-creator)

- `name: dev`. `description`: takes a feature or any change bigger than a small change from the
  request to an approved plan and a built, tested change: interviews when the request is vague,
  writes a plan with checkable acceptance criteria to `docs/plans/`, gets it reviewed by
  `plan-reviewer`, stops for approval, then builds with tests and runs the local checks; hands
  off to `/agentic-sdlc:commit` and never commits. Not for small changes or for one step of
  work already in progress.
- `argument-hint: "[what to build, or a docs/spec/ path]"`. `model: opus`. No
  `disable-model-invocation`. `allowed-tools`: `Read, Glob, Grep` and the four `plan_check.py`
  forms (`python` and `python3`, Bash and PowerShell), as `small-change` lists `size_check.py`.
- The body is steps 1 to 7 above.

### `plugins/agentic-sdlc/skills/dev/scripts/plan_check.py` (new, standard library only)

`plan_check.py <plan>`, run from the repo root. One line per problem; exit 0 clean, 1
problems, 2 usage (no argument, or the plan cannot be read).

- With a `Spec: <path>` line: the spec must exist (relative to the current folder); the ids
  are the `- AC-n:` lines under its `## Acceptance criteria` and the `- UI-n:` lines under its
  `## UI contract`; the plan itself must define no `- AC-n:` or `- UI-n:` line.
- Without one: the plan needs `## Acceptance criteria` with at least one `- AC-n:` line; its
  ids are those plus the `- UI-n:` lines under its own `## UI contract`.
- `## Coverage` must exist. A row's id is the first table cell when it is `AC-n` or `UI-n`.
  Every id has a row; no row names an id that is not defined; no id has two rows.

It overlaps `plan-reviewer`'s Coverage check on purpose: matching ids across sections is
counting, which a script never gets wrong and a model sometimes does, and it catches the gap
before a review round is spent on it.

### Models per job

Planning and review on Opus, execution on Sonnet (owner, 2026-11-29), set in each component so
it holds whatever model the session runs: `plan-reviewer` and `rules-reviewer` `model: opus`;
`verifier` and `docs-updater` `model: sonnet`; the `spec` skill gains `model: opus` (`dev`,
`small-change` and `explore` already have it). A skill's `model` covers only the turn it starts.

### `plugins/agentic-sdlc/agents/plan-reviewer.md`

- Feature plan check (line 61): with a `Spec:` line, unchanged. Without one: no
  `## Acceptance criteria` is Major (not a Blocker, so a plan written in plain plan mode is
  flagged but not stopped); a criterion that is not checkable or has two meanings is Major; an
  `AC-n` or `UI-n` with no `## Coverage` row is Major. This repo's own plans carry
  `## Acceptance criteria` from roadmap step 4 on.
- Simplicity (line 75): when the repo's `CLAUDE.md` or `AGENTS.md` has a
  `## Engineering standard`, judge against it. A finding must break a criterion, a written
  rule, correctness or the standard; taste is not a finding.

### `plugins/agentic-sdlc/templates/AGENTS.md.template`

- New `## Engineering standard` section (about 7 lines), here because it binds every coding
  agent and the CLAUDE template says shared rules belong in `AGENTS.md`; `CLAUDE.md` imports
  it. The simplest design that meets the acceptance criteria; no helper, layer, config or
  option with one use or no current requirement; no error handling for cases that cannot
  happen; tests with the code, for new and changed behaviour only; a review finding is fixed
  when it breaks a criterion, a rule, correctness or this standard, not for taste.

### `plugins/agentic-sdlc/templates/CLAUDE.md.template`

- Lines 4-7 become: "A change bigger than a small change goes through `/agentic-sdlc:dev`: a
  plan in `docs/plans/` with `## Acceptance criteria` (`AC-1`, ...), a `## UI contract`
  (`UI-1`, ...) for UI work and a `## Coverage` table with one row per item, reviewed by
  `agentic-sdlc:plan-reviewer` and approved before the build. A big feature (a new user flow,
  or more than one plan) gets `/agentic-sdlc:spec` first; each plan built from it starts with
  `Spec: docs/spec/<file>.md` and covers the spec's items."
- Line 8 starts "Plans live in `docs/plans/`" instead of "Plan mode saves plans in
  `docs/plans/`"; the `plansDirectory` setting and the home-folder-path rule stay.

### Skills that point at the next step

- `skills/small-change/SKILL.md`: the Unsure choice "Full cycle (spec, then plan)" (line 70)
  becomes "Full cycle (/agentic-sdlc:dev)"; the `Later:` line (line 78) points to
  `/agentic-sdlc:dev <topic>`, which routes a big feature on to `spec` itself.
  `local-evals/small-change/too-big/case.yaml:4` and `graders/04-*.md` follow.
- `skills/spec/SKILL.md` step 6 (line 157): `Next: in a fresh session, /agentic-sdlc:dev <path
  written>.` A one-line change, not a rebuild, so no eval loop (as with the rename in step 1).
- `skills/e2e-suite/SKILL.md:40` and E2E-7 in `skills/e2e-suite/reference.md:15`: criteria and
  UI contract text come from the spec, or from the plan when the change has no spec.

### Reference docs

- `README.md` and `plugins/agentic-sdlc/README.md`: a `dev` row; the `small-change` rows name
  `/agentic-sdlc:dev` instead of the `spec` line; `plan-reviewer` runs on Opus.
- `docs/claude-code-commands.md`: a `/agentic-sdlc:dev` row; line 26 (`/plan`) says plain plan
  mode is for exploring, and a change to build goes through `/agentic-sdlc:dev`; line 40 expects
  a `/agentic-sdlc:dev` line from small-change.
- `docs/AI_SDLC.md`: the Plan row (line 10) names `/agentic-sdlc:dev`: plan with criteria and
  Coverage, `plan_check.py`, `plan-reviewer`, Gate 1, build; the Small change row (line 11)
  names `dev` for a bigger request.
- `docs/BEST_PRACTICES.md`: the "Plan first (plan mode), review the plan, then build" row
  (line 97) is enforced by `/agentic-sdlc:dev` (`plan_check.py`, `plan-reviewer`, Gate 1). AGT-3 (line 52) says planning and review are pinned to `opus` and
  execution to `sonnet`, as in Models per job above. New Workflow rows: "A change bigger than a small
  change gets a plan with checkable acceptance criteria and a Coverage row per item, reviewed
  and approved before the build" (best-practices, project rule; `/agentic-sdlc:dev`,
  `plan_check.py`, `plan-reviewer`); "A role that talks to the user is a skill; a clean context
  (a new session or an agent) only where the job needs one" (sub-agents, best-practices;
  `dev`, `plan-reviewer`).
- `plugins/agentic-sdlc/.claude-plugin/plugin.json` `description`: adds dev. No version bump
  (one bump at the final push).

## Tests

- `tests/test_plan_check.py`: a complete plan without a spec passes; no
  `## Acceptance criteria`; criteria present but no `AC-n` line; an `AC-n` with no Coverage
  row; a `UI-n` with no row; a row naming an undefined id; an id with two rows; no
  `## Coverage`; with `Spec:`, a plan covering every spec id passes; a spec id with no row; a
  plan that defines its own `AC-n` next to a `Spec:` line; a `Spec:` path that does not exist;
  usage errors (no argument, unreadable plan) exit 2.
- `tests/test_manifests.py`:
  - `test_every_agent_inherits_the_session_model` becomes `test_model_per_job`, an explicit
    map: the two reviewers `opus`, `verifier` and `docs-updater` `sonnet`, and `dev`, `spec`,
    `small-change` and `explore` `opus`;
  - `test_spec_and_plan_reviewer_use_the_same_labels` also covers `skills/dev/SKILL.md` and
    adds `## Acceptance criteria`, `AC-1` and `UI-1` to the labels the files share;
  - a new test: `dev` has `model: opus`, no `disable-model-invocation`, exactly the
    `allowed-tools` above (nothing that stages, commits, edits or writes), and its body names
    `agentic-sdlc:plan-reviewer`, `/agentic-sdlc:commit` and every `plan_check.py` form it
    runs.
- `tests/test_templates.py`: the AGENTS template has `## Engineering standard`.

## Verification

- `ruff check .`, `pytest`, both `claude plugin validate --strict` runs, and
  `wsl -d Ubuntu -- bash scripts/linux_check.sh` before the commit.
- **skill-creator** eval loop (local only, headless, as for `small-change`): cases in
  `local-evals/dev/` on a tiny git repo, each stopping at Gate 1, with no skill as the baseline:
  (1) vague request: interview questions asked as text, no plan written; (2) clear medium
  request: a plan in `docs/plans/` that passes `plan_check.py`, `plan-reviewer` delegated, the
  turn ends at Gate 1 with no code edited; (3) a typo fix: routed to `small-change`, no plan;
  (4) a spec path: the plan starts with `Spec:`, defines no criteria and covers every spec id;
  (5) a new user flow with no spec: the `Next: /agentic-sdlc:spec ...` line, no plan written.
- **Live run** (interactive, a scratch clone of the showcase app's `main` with no remote and
  its own venv): `/agentic-sdlc:dev` with one clear, medium request fixed now: "Show, next to
  each component card's feedback list, the number of approved feedback items and their
  average rating, from a new field in the component detail API". Through Gate 1, approval,
  build and report. Pass = no interview (the request is clear); a plan in `docs/plans/` with
  `## Acceptance criteria` and a `## UI contract` (it changes a screen) that `plan_check.py`
  passes; `plan-reviewer` findings shown and each one answered; no code edited before the
  approval; a test for every Coverage row; the repo's checks pass; the report ends with the
  commit line; no commit. The model of
  every turn is logged, to see whether the build after Gate 1 stays on Opus.
- Logged in `docs/verification-log.md`.

## Risks

- The plan-reviewer step and Gate 1 are not held by a hook: a session can skip the review or
  build before approval. Gate 1 shows the reviewer's verdict to the person, who approves in
  the next message, and the commit skill's rules review still runs. A hook would need a marker
  the model itself writes, which proves nothing.
- `model: opus` may not hold after the first turn: the live run logs it; if the build drops to
  Sonnet, that matches the owner's "execute on Sonnet" split rather than breaking anything.
- Claude may start `dev` for a request that is small, or for one step of a plan: the
  description says not to, and step 1 routes a small request on; the eval loop has a typo case.
- Undo: revert the commit. `dev` is new and the other edits are wording.
