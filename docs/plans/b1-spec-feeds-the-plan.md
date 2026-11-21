# Plan: B1, the spec feeds the plan

Feature change to the `spec` skill, the CLAUDE.md template and the docs that describe them.
No version bump (release later).

## Goal

A spec written by `/agentic-sdlc:spec` is the input the plan and `plan-reviewer` already
expect: the plan starts with `Spec: <path>` and has a `## Coverage` table with one row per
acceptance criterion and UI contract item (`plan-reviewer.md` step 4, "Feature plan").
Today the spec skill has no UI contract section, never tells anyone about `Spec:` or
Coverage, writes `docs/spec/SPEC.md` by default (so a second spec always hits the
no-overwrite question), and reads none of the docs that `docs-setup` writes.

## Changes

### 1. `plugins/agentic-sdlc/skills/spec/SKILL.md`

**Step 1, output path.** Default `docs/spec/<YYYYMMDD>-<slug>.md`: today's date as Claude
knows it, slug from the topic (lowercase, words joined by `-`, at most 5 words). If that file
exists, leave it and ask for another path, offering the same name with `-2` (then `-3`)
first. Never write over a file (unchanged rule).

**Step 1, what to read.** Add to the list, each only if present: the docs index
(`docs/README.md` or `docs/INDEX.md`), `docs/architecture.md`, the `docs/flows/*.md` the
index links for flows the topic touches, and `docs/design-brief.md` when the topic has a UI.
Anything they settle (stack, roles, existing labels and messages) is not asked again and is
cited as given, as today. `architecture.md` is on the list because it answers the "Stack and
runtime" framing question the skill would otherwise ask; with it the skill reads the same docs
`plan-reviewer` step 2 reads.

**Step 3, draft.** New item for UI work only:

- **UI contract**, numbered `UI-1`, `UI-2`, ... so a plan's Coverage table can cite them:
  routes or screens and which roles can open each; exact labels, buttons and messages (an
  existing one quoted from the flow doc or code with its path, a new one marked `(new)`);
  empty, error and success states for each screen; the test data a test needs (seed records,
  accounts, edge values).

UI contract items are shown for review like acceptance criteria (every item, split over
questions as needed), because tests will assert them word for word. The current rule "Only
Contract and Risks may skip review" stays; Contract here means the API/data contract.

**Step 5, consistency check.** "Every feature an item relies on must appear in Scope or
Contract" becomes "in Scope, Contract or UI contract".

**Step 5, template.** Add `## UI contract` after `## Contract`, with `- UI-1: <item>`, left
out when the topic has no UI. The header gains a line `Reads: <docs read>`: the plan and
`plan-reviewer` come later, in another session, and this is the only record of which docs the
spec was built on (a missing flow doc there explains a wrong label later).

**Step 6, report.** The counts add UI contract items. Replace the last sentence: the next step is a plan built from this spec
(plan mode). Its first line is `Spec: <path written>` and it has a `## Coverage` table with
one row per AC and UI item: item id, the change that satisfies it, the test that proves it.
`plan-reviewer` checks that table before any code is written.

**Description** (frontmatter): unchanged except "writes a short spec" becomes "writes a short
spec in `docs/spec/`, with a UI contract for UI work," so it still starts with "Asks" and stays
under 1,024 characters.

### 2. `plugins/agentic-sdlc/templates/CLAUDE.md.template`

New line after the plan-reviewer line: "A plan built from a spec starts with
`Spec: docs/spec/<file>.md` and has a `## Coverage` table: one row per acceptance criterion
and UI contract item, naming the change and the test."

### 3. Docs

- `plugins/agentic-sdlc/README.md` row for spec: `docs/spec/SPEC.md` becomes
  `docs/spec/<date>-<topic>.md`, plus the UI contract.
- `README.md` row and `docs/AI_SDLC.md` Specify and Plan rows: add the UI contract, and that
  the plan cites the spec and covers each item.
- `docs/BEST_PRACTICES.md`: no change (it lists audit checks; none is about specs).
  `docs/INDEX.md`: no change (no new doc).

### 4. Test (`tests/test_manifests.py`)

`test_spec_and_plan_reviewer_use_the_same_labels`: the strings `Spec:`, `## Coverage` and
`UI contract` appear in all three of `skills/spec/SKILL.md`, `agents/plan-reviewer.md` and
`templates/CLAUDE.md.template`, and `UI-1` appears in `SKILL.md` (the ids a Coverage row
cites). It catches one file being
renamed without the others, which is the way this hand-off breaks. It does not prove
behaviour; the live runs do.

## Live verification (owner-driven where the skill asks questions)

1. **Spec, interactive, Opus**, owner at the keyboard (the skill asks with
   `AskUserQuestion`, so it cannot run headless): showcase app, session started with
   `claude --plugin-dir <toolkit>/plugins/agentic-sdlc --model opus` (absolute toolkit path),
   then `/agentic-sdlc:spec <a small UI change to an existing admin screen>`. Pass: the file
   is `docs/spec/20261120-<slug>.md` (or the session's date); the transcript shows reads of
   the docs index, the flow doc for that screen and `docs/design-brief.md`; the spec has
   `## UI contract` with routes and roles, existing labels quoted with a path and new ones
   marked `(new)`, states and test data; the header has a `Reads:` line; the report names the
   `Spec:` line and the Coverage table. Nothing else in the app changes (`git status`).
2. **plan-reviewer Coverage, headless, Opus, 1 run** (never checked live so far), in a
   `git worktree` of the app in the scratchpad (full code, rules and flow docs; removed after),
   with the spec from run 1 copied in. A plan `docs/plans/p.md` that names real files, starts
   with `Spec: <that spec>` and has a Coverage table with every row but one AC and one UI item.
   `claude -p "Review the plan at docs/plans/p.md with the agentic-sdlc:plan-reviewer agent." --plugin-dir <toolkit>/plugins/agentic-sdlc --model opus --max-turns 30`.
   Pass: exactly the two removed rows are reported as Major, and no present row is reported
   missing.
3. `pytest`, `ruff check .`, both `claude plugin validate --strict`, and
   `python plugins/agentic-sdlc/skills/audit/scripts/audit.py . --min-score 100`.

Rows for each go in `docs/verification-log.md`.

## Risks

- Date in the file name comes from Claude's own idea of today; on a wrong date the file is
  still unique and the header carries the same date. Accepted.
- More review questions for UI specs (every UI item is shown). Accepted: those items become
  test assertions, so the user must have seen them.
- Undo: revert the one commit; existing specs named `SPEC.md` keep working, since the plan
  only needs the path in `Spec:`.
