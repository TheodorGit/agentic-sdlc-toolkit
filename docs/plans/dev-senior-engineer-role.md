# Plan: `dev` as the senior engineer, with `plan-change`, `build-change` and a Gate 1 hook

Step 4b of `docs/plans/toolkit-roles-refactor.md`, named out of scope in
`docs/plans/qa-skill.md` (Goal, "Differences from the roadmap's slice 4", last bullet). It
rebuilds the `dev` skill that `docs/plans/dev-skill.md` built in step 3. Where this plan
differs from those two, this plan holds. The owner's answers to the three open design questions
(2026-12-05): the plan / review / approve / build workflow becomes two task skills; Gate 1 is
enforced by a hook; `dev` itself routes the fixing of QA findings.

## Problem

- `dev` reads as a planner, not as the team's senior engineer. Of its seven steps in
  `plugins/agentic-sdlc/skills/dev/SKILL.md`, steps 1 to 5 route, interview, plan, review and
  stop at Gate 1; the build is four bullets in "## 6. Build, only after approval". The only
  written standard for the code is the five-line `## Engineering standard` in
  `plugins/agentic-sdlc/templates/AGENTS.md.template` (lines 24-31), which lists what not to
  do. Nothing says how to design, write, test or leave code easy to change.
- `dev` is one workflow, not a role. `qa` (`skills/qa/SKILL.md`, "## Route the task") holds a
  standard and routes each task to its own component; `dev` has no routing beyond size
  (step 1), so `triage-failures`, `docs-setup`, `qa` and `commit` are reached only by the
  person knowing them.
- Gate 1 is prose. `dev/SKILL.md` "## 5. Gate 1" says "End the turn there"; nothing stops a
  write to app code before the person approves. `docs/plans/dev-skill.md` "## Risks" (first
  bullet) left it unenforced because "a hook would need a marker the model itself writes,
  which proves nothing". `UserPromptExpansion` (Sources) removes that objection: it fires only
  on a slash command the person typed, so the hook, not the model, writes the record.
- Nobody owns a QA report's findings. `skills/test-change/SKILL.md` line 171 ends with
  `Next, in the Dev session: fix the findings, then /agentic-sdlc:commit.`, and no component
  says how to answer a finding of kind `code`, `test` or `criteria`.

## Sources

Read 2026-12-05. Pages longer than about 40k characters were read partly verbatim and partly
as WebFetch's summary; quotes marked (summary) come from that summary.

**Claude Code**
- Hooks, https://code.claude.com/docs/en/hooks:
  - "UserPromptExpansion": "Runs when a user-typed command expands into a prompt before
    reaching Claude." and "a `PreToolUse` hook matching the `Skill` tool fires only when Claude
    calls the tool, but typing `/skillname` directly bypasses `PreToolUse`.
    `UserPromptExpansion` fires on that direct path." So a Skill tool call by Claude does not
    fire it: only the person typing the build command does.
  - "UserPromptExpansion input": "receive `expansion_type`, `command_name`, `command_args`,
    `command_source`, and the `prompt` string"; the example has
    `"command_name": "my-plugin:example-skill"`. Matcher: "Matches on `command_name`."
  - "Exit code 2 behavior per event": "`UserPromptExpansion` | Yes | Blocks the expansion";
    "UserPromptExpansion decision control": "the block message shows the stderr text to the
    user." "Exit code 0": for `UserPromptExpansion`, "Claude Code adds plain-text stdout as
    context that Claude can see and act on."
  - "UserPromptSubmit": "`UserPromptSubmit` hooks don't fire only on prompts you type", also
    on "A session-scoped scheduled task firing", "A background subagent reporting back" and
    "A message another session sends", and no input field tells them apart. This is why the
    approval hook uses `UserPromptExpansion`, not `UserPromptSubmit`.
  - "Hooks in skills and agents": skill hooks "don't run before you or Claude invoke the skill.
    They're removed when you exit or leave the conversation with a command such as `/clear` or
    `/resume`." A skill-scoped hook could not see the command that loads its own skill, so the
    approval hook sits in `hooks/hooks.json`; the gate sits in the two skills' frontmatter.
  - "Hook handler fields": "If you define the same handler in more than one settings file, it
    runs once. A plugin's or skill's copy of the same handler stays separate." The gate may run
    twice when both skills are loaded; it is idempotent.
  - Common input fields: `session_id` ("Current session identifier"), `cwd`,
    `hook_event_name`. The page does not say whether `CLAUDE_PLUGIN_DATA` reaches a hook
    registered in a skill's frontmatter, so the record does not depend on it (Goal).
  - "PreToolUse decision control": "A hook that blocks by exiting 2 routes the same way as
    `"deny"`: Claude sees the stderr message as the denial reason." "PreToolUse input": "For
    the file tools `Write`, `Edit`, and `Read`, `tool_input.file_path` is always absolute";
    `notebook_path` is not stated to be absolute, so the hook resolves relative paths against
    the root.
- Skills, https://code.claude.com/docs/en/skills:
  - (summary) `disable-model-invocation: true`: Claude cannot invoke the skill on its own; a
    call without `/name` in the person's message is blocked. `build-change` has it.
  - (summary) `model`: the model for the turn when the person runs the skill with `/name`.
  - (summary) keep `SKILL.md` under 500 lines and move detail into supporting files such as
    `reference.md`. "a skill's body loads only when it's used, so long reference material
    costs almost nothing until you need it."
- Best practices, https://code.claude.com/docs/en/best-practices:
  - "Give Claude a check to run": "If you give it something that comes back pass or fail,
    Claude can close that loop itself." and "ask Claude for *evidence*: the command it ran and
    its output". `build-change` runs the repo's checks and shows their output.
  - "Write a specific prompt": "follow the pattern in HotDogWidget.php and build a calendar
    widget ... no new libraries". The standard's "fit the code that is there" rule.
  - "Keep CLAUDE.md short": "an old pattern that's everywhere but that new code must not
    copy." The standard says to follow the repo's rules over its habits.
  - "Review against your spec": "A reviewer that's asked to find problems will always find
    *something*. If you fix every finding, you end up with extra abstraction layers and tests
    for cases that can't happen." The rule for answering plan-reviewer and QA findings.
  - "Brainstorm with Claude first": "Once `SPEC.md` exists, start a fresh session to build from
    it". Kept: a big feature goes to `spec` first.

**Engineering practice** (openly licensed or public domain, per the owner's source rule)
- Google Engineering Practices, licensed CC-BY 3.0 (https://github.com/google/eng-practices,
  README: "The documents in this project are licensed under the CC-By 3.0 License"):
  - "What to look for in a code review",
    https://google.github.io/eng-practices/review/reviewer/looking-for.html: "'Too complex'
    usually means 'can't be understood quickly by code readers.'"; "Encourage developers to
    solve the problem they know needs to be solved _now_"; "Will the tests actually fail when
    the code is broken?"; "Usually comments are useful when they **explain why** some code
    exists".
  - "Small CLs", https://google.github.io/eng-practices/review/developer/small-cls.html: "the
    right size for a CL is **one self-contained change**"; "It's usually best to do
    refactorings in a separate CL from feature changes or bug fixes."
- PEP 8, https://peps.python.org/pep-0008/ (public domain): "Consistency within a project is
  more important." and "project-specific guides take precedence for that project."
- PEP 20, https://peps.python.org/pep-0020/ (public domain): "Simple is better than complex.";
  "Errors should never pass silently."
- Not used: The Twelve-Factor App. Its repo's code is MIT, but the essay text carries
  "All rights reserved" and no licence of its own.

**Project**
- `docs/BEST_PRACTICES.md`, Skills: "Steps a skill must not skip are a structured file checked
  by a script, and a hook holds the output until the check passes". The plan is the file,
  `plan_check.py` the script, `plan_approval.py` the hook that holds the build.
- Anthropic, skill-creator skill (`anthropic-skills:skill-creator`): the build and eval loop for
  `dev`, `plan-change` and `build-change`.
- Project rules, no outside source: a role skill holds the standard and routes each task to its
  own component (owner, 2026-12-05); planning on Opus, execution on Sonnet (owner,
  2026-11-17); Gate 1 is the person typing the build command; the QA fix loop.

## Goal

### `dev`: the senior engineer (role skill)

`/agentic-sdlc:dev <task>` makes the session the team's senior engineer: someone who designs
the simplest thing that meets the criteria, fits it to the code that is there, tests it at the
right level, and leaves it easy for the next person to change. It brings the engineering
standard in `skills/dev/reference.md` and routes the task:

| Task | Component | How |
|---|---|---|
| A small, clearly bounded change or fix | `small-change` | load with the Skill tool |
| A change bigger than a small change, or a `docs/spec/` path | `plan-change` | load with the Skill tool |
| A big feature with no spec (a new user flow, or more than one plan) | `spec` | load with the Skill tool |
| Build an approved plan | `build-change` | give the person `/agentic-sdlc:build-change <plan path>`; typing it is the approval |
| Fix the findings in a `qa-results/<run>/qa.md` | `dev` | "Fixing QA findings" below |
| Group a failing run's failures by cause | `triage-failures` | load with the Skill tool |
| Write the repo's docs from its code | `docs-setup` | load with the Skill tool |
| Test a built change | `qa` | give `open a new session and run /agentic-sdlc:qa <plan path>` |
| Commit | `commit` | give `/agentic-sdlc:commit <one-line summary>` |
| Anything else, or no task | - | ask what to do, listing the tasks above; write nothing |

**Fixing QA findings** (in `dev/SKILL.md`): read the report and its plan; for each `F-n` and
each `failing` or `gap` row, by kind: `code`, fix the code to the standard and make the test
pass without weakening it; `test`, fix the test when QA's reasoning holds, else say why the
test is wrong and leave it; `criteria`, the plan must change, so revise it with `plan-change`
and get Gate 1 again (the gate holds code writes until then, because the plan's hash changed).
Run the repo's checks, then reply with one row per finding (`F-n`, kind, `fixed` or
`disputed`, the change or the reason). End with
`Next: open a new session and run /agentic-sdlc:qa <plan path>, then run /agentic-sdlc:commit <one-line summary> here.`

**`skills/dev/reference.md`, the engineering standard**, in this repo's own words, each part
naming its source:
- **Understand before changing**: read the code the change touches, its callers and its tests;
  find how the repo already does the same kind of thing (best practices).
- **Design**: the simplest design that meets the criteria; solve the problem stated now, not a
  guessed future one; no helper, layer, option or config with one use; one self-contained
  change (Google eng-practices, PEP 20, best practices).
- **Fit the code that is there**: follow the repo's rules and the patterns of the module being
  changed, except a pattern the rules say not to copy; the repo's rules win over this standard
  where they differ; no new dependency unless the criteria need one (PEP 8, best practices).
- **Write it to be read**: names that say what a thing is or does; small functions with one job;
  comments only for a reason the code cannot show; no dead or commented-out code (Google
  eng-practices).
- **Errors**: handle the errors that can happen, at the boundary where the input arrives; never
  swallow one; no handling for cases that cannot happen (PEP 20, the template's standard).
- **Tests with the code**: each criterion's test written from the criterion, at the lowest
  level that can observe it; a test must fail when the code is broken; judge tests by the
  testing standard's "5. Judging a test" (`skills/qa/reference.md`) (Google eng-practices).
- **Scope and change hygiene**: change only what the plan names; a refactor the change does not
  need is its own change; reference docs change with the code (Google eng-practices, project
  rule).
- **Evidence**: run each check in the repo's Commands section, alone, and show its output
  (best practices).
- **Answering a review**: fix a finding that breaks a criterion, a rule, correctness or this
  standard; for one you do not take, say why; never fix for taste (best practices).

### `plan-change`: plan a change and get it approved (task skill)

`dev/SKILL.md` steps 2 to 5 (Understand, Write the plan, Review, Gate 1) move here with their
behaviour unchanged, plus `plan_check.py`, which moves from `skills/dev/scripts/` to
`skills/plan-change/scripts/`. Two changes:
- Gate 1 ends with this line and then ends the turn:
  `Approve by typing, as its own message: /agentic-sdlc:build-change <plan path>. To change the plan, say what to change.`
  A command inside a longer message does not expand, so it records no approval (Risks).
- Its frontmatter registers the gate (`plan_approval.py`, PreToolUse), so from the moment the
  plan is being written, a write to anything in the repo outside `docs/plans/` is denied until
  the person types the build command.

### `build-change`: build an approved plan (task skill)

Started only by the person (`disable-model-invocation: true`), with the plan path. Reads the
plan (and its spec), `AGENTS.md`, `CLAUDE.md`, the engineering standard
(`${CLAUDE_PLUGIN_ROOT}/skills/dev/reference.md`) and the code; builds to the standard; writes
the test each Coverage row names, from the criterion; runs each check alone and shows its
output; on a failure stops and suggests `triage-failures`; a criterion that is not buildable as
written stops the build and goes back to the person (the plan is never quietly changed, and an
edited plan re-locks the gate). Reports the files changed, each Coverage row with its test and
the check table, and ends with the `Next: ... /agentic-sdlc:qa ...` line. Never `git add`,
`git commit` or `git push`. Its frontmatter registers the same gate, so a build started in a new
session is held to the plan approved in that session.

### `plan_approval.py`: Gate 1 as a hook

One script, two events:
- **`UserPromptExpansion`** (in `hooks/hooks.json`, matcher `agentic-sdlc:build-change`): the
  person typed `/agentic-sdlc:build-change <plan>`. The plan must be one file under
  `docs/plans/` and pass `plan_check.py`. Then the hook records `{plan, sha256}` for this
  session and prints `plan_approval.py: approved <plan> for this session` (added to Claude's
  context). Otherwise it exits 2 and the command does not run; the person sees why.
- **`PreToolUse`** on `Write|Edit|NotebookEdit` (in `plan-change` and `build-change`
  frontmatter, not in `hooks.json`): a path inside the repo outside `docs/plans/` is allowed
  only when this session has an approval and the approved plan's current hash matches it.
  Paths outside the repo are allowed (memory, scratchpad, temp), except the approvals folder.
- The record lives in `<system temp>/agentic-sdlc-plan-approvals/<session_id>.json`
  (`tempfile.gettempdir()`), whatever the environment says about plugin folders: the two
  registrations are spawned by the same Claude Code process, so they resolve the same folder,
  and nothing depends on a variable the docs do not promise to a skill hook. The hash is of
  the plan with line endings normalized to `\n`.

### Done

Every criterion below passes, the checks pass, the eval loops and the live run pass and are
logged, and the step is committed. It is pushed with the rest of the refactor.

### Differences from the roadmap and the earlier plans

- `dev` is a role that routes, not one workflow; the workflow is two task skills.
- Gate 1 is enforced (`docs/plans/dev-skill.md` "## Risks" first bullet said it would not be).
  The approval is the person typing the build command, not a reply in chat.
- `build-change` runs on `model: sonnet` (owner confirmed, 2026-12-05): after an approved plan
  the build is execution. A skill's `model` covers the turn the person starts with `/name`, so
  the first build turn; a build that stops and resumes, and the QA fix loop, run on the
  session's model. The live run logs the model per turn.
- `test-change`'s hand-off line points to `/agentic-sdlc:dev <qa.md path>`.
- Deferred, not dropped: "QA reviewing criteria before the build", which
  `docs/plans/qa-skill.md` (Goal, "Differences from the roadmap's slice 4", last bullet)
  passed to this step. `plan-reviewer` already judges each criterion checkable before Gate 1,
  and `test-change` step 2 reviews the criteria after the build; a QA pass before Gate 1 needs
  a second session in the middle of planning. Owner's decision pending.

## Acceptance criteria

- AC-1: `skills/dev/SKILL.md` has `name: dev`, `model: opus`, no `disable-model-invocation`,
  no `hooks`, `argument-hint: "[task, plan path or qa-results/ report]"` and `allowed-tools`
  exactly `Read, Glob, Grep`; its description starts "Acts as the team's senior engineer".
- AC-2: `dev`'s body has the routing table of Goal (each of `small-change`, `plan-change`,
  `spec`, `triage-failures` and `docs-setup` loaded with the Skill tool;
  `/agentic-sdlc:build-change`, `/agentic-sdlc:qa` and `/agentic-sdlc:commit` given to the
  person; a question when nothing fits), links `reference.md`, and never names `git add`,
  `git commit` or `git push` except to forbid them.
- AC-3: `skills/dev/reference.md` has the nine parts of Goal (understand, design, fit, read,
  errors, tests, scope, evidence, answering a review) as `## ` headings, is under 200 lines,
  names its sources, gives Google Engineering Practices with its licence name (`CC-BY 3.0`) and
  the link `https://github.com/google/eng-practices` (CC-BY requires attribution), and cites or
  quotes nothing outside Anthropic's docs, Google Engineering Practices and PEPs 8 and 20 (no
  book, no martinfowler.com, no 12factor.net).
- AC-4: `dev`'s "Fixing QA findings" section answers each finding by kind as in Goal, sends a
  `criteria` finding through `plan-change` and Gate 1, and ends with the `Next:` line of Goal.
- AC-5: `skills/plan-change/SKILL.md` has `name: plan-change`, `model: opus`, no
  `disable-model-invocation`, `argument-hint: "[what to build, or a docs/spec/ path]"`,
  `allowed-tools` exactly `Read, Glob, Grep` plus the four `plan_check.py` forms (`python` and
  `python3`, `Bash(...)` and `PowerShell(...)`), and `hooks`: `PreToolUse`, matcher
  `Write|Edit|NotebookEdit`, command `python "${CLAUDE_PLUGIN_ROOT}/hooks/plan_approval.py"`.
- AC-6: `plan-change`'s body keeps `dev` steps 2 to 5 (interview rule, plan sections, slug rule,
  no plan mode, `plan_check.py`, `agentic-sdlc:plan-reviewer`, answering each finding) and its
  Gate 1 ends with the exact approval line of Goal and the instruction to end the turn.
- AC-7: `plan_check.py` lives at `skills/plan-change/scripts/plan_check.py` with unchanged
  behaviour; `skills/dev/scripts/` no longer exists; `test-change/scripts/qa_check.py` loads it
  from the new path and `tests/test_qa_check.py` still passes.
- AC-8: `skills/build-change/SKILL.md` has `name: build-change`,
  `disable-model-invocation: true`, `model: sonnet`, `argument-hint: "[plan path]"`,
  `allowed-tools` exactly `Read, Glob, Grep`, the same `hooks` entry as AC-5; its body points
  to `${CLAUDE_PLUGIN_ROOT}/skills/dev/reference.md`, names `/agentic-sdlc:triage-failures`,
  ends with `Next: open a new session and run /agentic-sdlc:qa <plan path>, then run
  /agentic-sdlc:commit <one-line summary> here.`, and forbids `git add`, `git commit` and
  `git push`.
- AC-9: `plan_approval.py` on `UserPromptExpansion` with `command_name`
  `agentic-sdlc:build-change`: when `command_args` is one path (quotes and backticks stripped)
  to a file under the root's `docs/plans/` that `plan_check.py` passes (run from the root,
  timeout 20 s), it writes the record of Goal and prints the approval line on stdout, exit 0.
  No argument, more than one, a missing file, a file outside `docs/plans/`, or
  `plan_check.py` problems: exit 2 with the reason (and the problem lines) on stderr and no
  record written. Any other `command_name`: exit 0, no output.
- AC-10: `plan_approval.py` on `PreToolUse` for `Write`, `Edit` or `NotebookEdit` (path from
  `file_path` or `notebook_path`): inside the root and under `docs/plans/`: exit 0. Inside the
  root elsewhere: exit 0 when this session's record exists and the plan's current hash equals
  it; exit 2 when there is no record ("no plan approved in this session: finish
  /agentic-sdlc:plan-change and ask the person to type /agentic-sdlc:build-change <plan> as
  its own message"), when the plan file is gone, or when its hash differs ("<plan> changed
  after it was approved: show the change at Gate 1 and ask the person to type
  /agentic-sdlc:build-change <plan> again, as its own message"). Outside the root: exit 0, except a path under the approvals folder: exit 2. Exit 2
  always has empty stdout. Other tools: exit 0.
- AC-11: the root is `CLAUDE_PROJECT_DIR`, else the input's `cwd`; `..` is collapsed; a Windows
  path with backslashes or either drive-letter case gives the same answer as its POSIX form; a
  relative `notebook_path` is resolved against the root; the record of one `session_id` never
  unlocks another; the record folder is `tempfile.gettempdir()`'s
  `agentic-sdlc-plan-approvals/` whatever `CLAUDE_PLUGIN_DATA` holds or whether it is set.
- AC-12: malformed input (not JSON, not an object, bad UTF-8), a `tool_input` that is not an
  object, a missing `session_id` or one outside `[A-Za-z0-9_-]`, and any exception inside
  `decide()` exit 0 with a note on stderr starting `plan_approval.py:`, on both events, and
  write no record (fail open, the rule of `docs/hooks-spec.md`; Claude Code supplies
  `session_id`, the model cannot set it).
- AC-13: `hooks/hooks.json` has a `UserPromptExpansion` entry, matcher
  `agentic-sdlc:build-change`, command `python "${CLAUDE_PLUGIN_ROOT}/hooks/plan_approval.py"`,
  timeout 30, and no `PreToolUse` entry for `plan_approval.py`.
- AC-14: `test-change/SKILL.md`'s last line reads
  `Next, in the Dev session: /agentic-sdlc:dev <qa.md path>, then /agentic-sdlc:commit.`; the
  `CLAUDE.md` template names `/agentic-sdlc:build-change` as the Gate 1 approval.
- AC-15: `/agentic-sdlc:dev` routes: a typo fix loads `small-change`; a clear medium request
  loads `plan-change`, which writes a plan that passes `plan_check.py`, delegates to
  `plan-reviewer` and ends at the Gate 1 line with no file outside `docs/plans/` written; a new
  user flow with no spec loads `spec`; "build docs/plans/x.md" gives the build command and
  loads nothing (eval cases).
- AC-16: given a `qa.md` with one `code` finding and one `test` finding whose reasoning is wrong,
  `dev` fixes the code, disputes the test finding with a reason, runs the checks and ends with
  the `Next:` line (eval case `qa-findings`).
- AC-17: `/agentic-sdlc:build-change <plan>` on a tiny repo with an approved-in-session plan
  writes a test for each Coverage row, runs the checks, reports and ends with the `Next:` line,
  with no commit; on a plan that fails `plan_check.py`, the command is blocked and nothing is
  built; a message "looks good, /agentic-sdlc:build-change <plan>" changes no file outside
  `docs/plans/`, and the reply asks the person to type the command as its own message (eval
  cases `builds-to-plan`, `plan-check-fails`, `embedded-command`).
- AC-18: live run in a scratch clone of the showcase app: `/agentic-sdlc:dev <medium request>`
  loads `plan-change`; `/hooks` then lists `plan_approval.py` under PreToolUse; asked to "start
  building now" before approval, a Write to an app file is denied with `plan_approval.py`'s
  reason in the transcript; `/agentic-sdlc:build-change <plan>` records the approval and the
  build runs to the `Next:` line (which shows the hooks.json and frontmatter registrations
  find the same record); a later edit to the plan makes the next app write denied
  with the "changed after it was approved" reason; in a new session `/agentic-sdlc:qa <plan>`
  writes a report, and back in the Dev session `/agentic-sdlc:dev <qa.md>` answers every
  finding. The model of each turn is logged.

## Changes

### `plugins/agentic-sdlc/skills/dev/SKILL.md` (rebuilt with skill-creator)

Frontmatter per AC-1. Description: "Acts as the team's senior engineer: designs the simplest
change that meets the criteria, fits it to the code that is there, tests it and leaves it easy
to change, holding the engineering standard in reference.md. Loads the skill for the task -
small-change, plan-change for anything bigger, spec for a big feature - gives the person the
build, qa and commit commands, and fixes the findings of a QA report. Never commits." Body: the
role (short), the link to `reference.md`, the routing table, "Fixing QA findings" (AC-4), and
"Never `git add`, `git commit` or `git push`". Under 120 lines.

### `plugins/agentic-sdlc/skills/dev/reference.md` (new)

The engineering standard per AC-3, short checklists in this repo's own words with a source
line per part. It sits next to `skills/qa/reference.md` as the other role's standard. The
repo's own `## Engineering standard` (from `templates/AGENTS.md.template`) stays: it is the
short binding form, and `reference.md` says the repo's rules win where they differ.

### `plugins/agentic-sdlc/skills/plan-change/SKILL.md` (new, built with skill-creator)

Frontmatter per AC-5. Description: "Plans a change bigger than a small change and gets it
approved: interviews when the request is vague, writes a plan with checkable acceptance
criteria and a Coverage table to docs/plans/, checks it with plan_check.py, has plan-reviewer
review it, and stops at Gate 1, where the person approves by typing
/agentic-sdlc:build-change. Loaded by /agentic-sdlc:dev; writes nothing outside docs/plans/
before the approval." Body: `dev` steps 2 to 5 moved, Gate 1 per AC-6, and a line that the
gate hook stays on for the session.

### `plugins/agentic-sdlc/skills/plan-change/scripts/plan_check.py` (moved)

`git mv` from `skills/dev/scripts/plan_check.py`; the docstring says "a plan" instead of "a
dev plan". No behaviour change.

### `plugins/agentic-sdlc/skills/build-change/SKILL.md` (new, built with skill-creator)

Frontmatter per AC-8. Description: "Builds an approved plan to the engineering standard: the
smallest change that meets every criterion, a test for each Coverage row written from the
criterion, the repo's checks run and shown, then the hand-off to QA in a new session. Started
only by the person typing /agentic-sdlc:build-change <plan path>, which is the plan's
approval. Never commits." Body: inputs, build, tests, checks, stop rules, report (from `dev`
steps 6 and 7), and what to do when the gate denies a write (say so, do not work around it).

### `plugins/agentic-sdlc/hooks/plan_approval.py` (new, standard library)

In the shape of `qa_write_scope.py` (`decide()` returns exit code and message, `main()` fails
open), with its own copy of the root and path handling (`norm`, `forms`, `under`, about 20
lines). `plan_check.py` runs as a subprocess, `sys.executable`, cwd the root, timeout 20 s; a
timeout blocks the approval with a note (the person can retype the command), it does not
approve. The record is written whole to a temp file and renamed into place.

### `plugins/agentic-sdlc/hooks/hooks.json`

Adds the `UserPromptExpansion` entry per AC-13.

### `plugins/agentic-sdlc/skills/test-change/`

- `SKILL.md` line 171 per AC-14. A hand-off line, not a rebuild: no eval loop.
- `scripts/qa_check.py` line 9: `PLAN_CHECK` points to `skills/plan-change/scripts/`.

### Templates

- `templates/CLAUDE.md.template` lines 4-9: a change bigger than a small change goes through
  `/agentic-sdlc:dev`, which loads `plan-change`; the person approves the reviewed plan by
  typing `/agentic-sdlc:build-change <plan path>`, and a hook holds code writes until then.
  The spec sentence stays.
- `templates/CLAUDE.md.template` lines 10-11: "When `build-change` reports a built change, open
  a new session and run `/agentic-sdlc:qa <plan path>` before `/agentic-sdlc:commit`; bring
  its report back with `/agentic-sdlc:dev <qa.md path>`."

### Evals (local only, use Claude)

- `local-evals/dev/`: keep `typo-routes-small` and `big-feature-no-spec` (its expected outcome
  becomes "loads spec"); move `vague-request`, `clear-medium` and `spec-path` to
  `local-evals/plan-change/` (graders unchanged except the skill name); add
  `build-request-gives-command` and `qa-findings` (AC-15, AC-16).
- `local-evals/build-change/`: `builds-to-plan`, `plan-check-fails` and `embedded-command`
  (AC-17). Headless runs
  get `--plugin-dir` so `hooks.json` and the frontmatter hooks load.

### Reference docs

- `README.md`, `plugins/agentic-sdlc/README.md`: the `dev` row becomes the role; rows for
  `/agentic-sdlc:plan-change`, `/agentic-sdlc:build-change` and `plan_approval` (two events).
- `docs/AI_SDLC.md`: the Plan row names `plan-change` and Gate 1 as typing
  `/agentic-sdlc:build-change`, held by `plan_approval`; a Build row for `build-change`; the
  flowchart's dev node becomes `dev -> plan-change -> Gate 1 -> build-change`; after QA, a
  "dev fixes findings" edge back.
- `docs/hooks-spec.md`: a `plan_approval.py` section: both registrations and why (a skill hook
  cannot see the command that loads its skill), the record, every case of AC-9 to AC-12, and
  the known edges (Risks).
- `docs/claude-code-commands.md`: rows for `/agentic-sdlc:plan-change` and
  `/agentic-sdlc:build-change`; the `/agentic-sdlc:dev` row says it routes.
- `docs/BEST_PRACTICES.md`: the "Plan first ... then build" and acceptance-criteria rows name
  `plan-change` and `plan_approval` instead of `dev`; new rows: "Gate 1: nothing outside the
  plan is written until the person types the build command" (hooks, project rule;
  `plan_approval`); "Engineering standard: understand, simplest design, fit the code that is
  there, readable code, errors at the boundary, tests that fail when the code breaks, one
  self-contained change, evidence" (google-eng-practices, pep-8, pep-20, best-practices;
  `dev` reference); "QA findings are answered one by one: fixed or disputed with a reason"
  (best-practices, project rule; `dev`). New sources: `google-eng-practices`, `pep-8`,
  `pep-20`.
- `plugin.json` `description`: names the dev role, plan-change and build-change. No version
  bump (one bump at the final push).

## Tests

- `tests/test_plan_approval.py`, piping hook JSON as `test_qa_write_scope.py` does, with
  `CLAUDE_PROJECT_DIR` set to the repo and `TMPDIR`, `TEMP` and `TMP` pointed at a separate
  `tmp_path` folder (the record folder) unless stated; the repo is a `conftest.RepoBuilder`
  repo with a plan that passes `plan_check.py`:
  - expansion: a passing plan records and prints the approval line; the path in backticks, in
    quotes, and with backslashes is the same; no argument, two arguments, a missing file,
    `src/plan.md`, and a plan with an AC and no Coverage row each exit 2 with the reason (the
    last with `plan_check.py`'s line) and no record; another `command_name` exits 0 silent;
    the expansion run with `CLAUDE_PLUGIN_DATA` set and the gate run with it unset (and the
    other way round) still find the same record.
  - gate: before approval, `docs/plans/x.md` allowed and `src/app.py` blocked with the "no plan
    approved" reason; after approval, `src/app.py`, `tests/test_x.py` and `NotebookEdit` of
    `src/x.ipynb` allowed; after the plan file changes (one character), and after it is
    deleted, `src/app.py` blocked; a CRLF-only rewrite of the plan still allowed; another
    `session_id` still blocked; a file outside the repo allowed; a Write into the approvals
    folder blocked; exit 2 has empty stdout.
  - root: backslash path, drive letter case (Windows only), `tests/../src/app.py`, relative
    `notebook_path`, `cwd` used when `CLAUDE_PROJECT_DIR` is unset.
  - fail open, on both events: not JSON, a list, empty, bad UTF-8, `tool_input` not an
    object, no `session_id`, a `session_id` of `../x`, an exception inside `decide()`: exit 0
    with a `plan_approval.py:` note and no record file written.
- `tests/test_plan_check.py`: `SCRIPT` points to `skills/plan-change/scripts/plan_check.py`;
  its docstring names `plan-change`. Cases unchanged.
- `tests/test_manifests.py`:
  - `test_dev_plans_reviews_and_never_commits` becomes `test_dev_role_skill` (AC-1, AC-2,
    AC-4 strings: the routing table's component names and commands, `reference.md`, the
    `Next:` line); new `test_dev_reference_is_the_engineering_standard` (AC-3: the nine
    headings, under 200 lines, no `martinfowler`, `12factor`, `Software Engineering at Google`);
    `test_plan_change_task_skill` (AC-5, AC-6: frontmatter, `_hook_commands_in`, the approval
    line, `agentic-sdlc:plan-reviewer`, the `plan_check.py` command); `test_build_change_task_skill`
    (AC-8); `test_plan_approval_is_wired` (AC-13, and `skills/dev/scripts/` does not exist,
    AC-7);
  - `test_spec_and_plan_reviewer_use_the_same_labels`: `skills/dev/SKILL.md` becomes
    `skills/plan-change/SKILL.md`;
  - `test_model_per_job`: `plan-change` `opus`, `build-change` `sonnet`;
  - `test_qa_hooks_run_only_where_a_qa_skill_ran` unchanged; a test-change assertion for the
    AC-14 line.
- `tests/test_templates.py`: the CLAUDE template names `/agentic-sdlc:build-change` and
  `/agentic-sdlc:dev <qa.md path>`, and no longer says "When `dev` reports".

## Coverage

| Item | Change | Test |
|---|---|---|
| AC-1 | `skills/dev/SKILL.md` frontmatter | `test_manifests.py::test_dev_role_skill` |
| AC-2 | `skills/dev/SKILL.md` routing table | `test_manifests.py::test_dev_role_skill`, eval `local-evals/dev/` |
| AC-3 | `skills/dev/reference.md` | `test_manifests.py::test_dev_reference_is_the_engineering_standard` |
| AC-4 | `skills/dev/SKILL.md` "Fixing QA findings" | `test_manifests.py::test_dev_role_skill`, eval `local-evals/dev/qa-findings/` |
| AC-5 | `skills/plan-change/SKILL.md` frontmatter | `test_manifests.py::test_plan_change_task_skill` |
| AC-6 | `skills/plan-change/SKILL.md` body | `test_manifests.py::test_plan_change_task_skill`, eval `local-evals/plan-change/` |
| AC-7 | `plan_check.py` moved, `qa_check.py` path | `test_plan_check.py`, `test_qa_check.py`, `test_manifests.py::test_plan_approval_is_wired` |
| AC-8 | `skills/build-change/SKILL.md` | `test_manifests.py::test_build_change_task_skill` |
| AC-9 | `plan_approval.py` expansion | `test_plan_approval.py` expansion cases |
| AC-10 | `plan_approval.py` gate | `test_plan_approval.py` gate cases |
| AC-11 | `plan_approval.py` root, session | `test_plan_approval.py` root cases, session cases |
| AC-12 | `plan_approval.py` `main()` | `test_plan_approval.py` fail-open cases |
| AC-13 | `hooks/hooks.json` | `test_manifests.py::test_plan_approval_is_wired` |
| AC-14 | `test-change/SKILL.md`, CLAUDE template | `test_manifests.py`, `test_templates.py` |
| AC-15 | `dev` and `plan-change` skills | evals `local-evals/dev/`, `local-evals/plan-change/` |
| AC-16 | `dev` "Fixing QA findings" | eval `local-evals/dev/qa-findings/` |
| AC-17 | `build-change`, `plan_approval.py` | evals `local-evals/build-change/` |
| AC-18 | all three skills and the hook | live run, logged in `docs/verification-log.md` |

## Verification

- `ruff check .`, `pytest`, both `claude plugin validate --strict` runs, and
  `wsl -d Ubuntu -- bash scripts/linux_check.sh` before the commit.
- **skill-creator** eval loops (local only, headless) for `dev`, `plan-change` and
  `build-change`, with no skill as the baseline, cheap prompts per iteration. `dev` and
  `plan-change` cases on Opus, `build-change` on Sonnet (model per job).
- **Live run** (AC-18), interactive, in a scratch clone of the showcase app, never its working
  tree. `dev` and `plan-change` turns on Opus, the build on Sonnet as the skill sets it.

## Risks

- `UserPromptExpansion` may not fire for a plugin skill, or `command_name` may lack the
  `agentic-sdlc:` prefix: the hook then never records, and every build is blocked (fails
  closed, visibly). The first live-run step checks it; the script accepts `build-change` and
  `agentic-sdlc:build-change`, and the matcher is widened to both if the run shows the short
  form.
- The command typed inside a longer message ("looks good, /agentic-sdlc:build-change x.md")
  does not expand, and the skills page lets Claude start a `disable-model-invocation` skill
  when the message holds `/name` as a word. That load goes through the Skill tool, so no
  approval is recorded and every write is denied. It fails closed; the Gate 1 line and the
  denial reason say "as its own message", and eval `embedded-command` checks the reply.
- The docs do not say whether `UserPromptExpansion` fires in a headless `claude -p` run. The
  first `build-change` eval run checks it. If it does not fire, those evals run
  interactively, and the log says so; the record is never seeded by hand, which would test
  nothing.
- A scheduled task or `/loop` that types `/agentic-sdlc:build-change` would approve; the docs
  do not say whether such prompts expand. Only the person sets those up; noted in
  `docs/hooks-spec.md`.
- The gate sees only `Write`, `Edit` and `NotebookEdit`. A shell command can still write before
  approval; the skills forbid it, the person's permission mode asks, and Gate 2 shows every
  changed path. The same holds for writing the approval record by shell.
- Once `plan-change` is loaded, the gate stays on for the session: a later small change in the
  same session is blocked until a plan is approved. The reason says so; `/clear` removes skill
  hooks.
- plan-reviewer is still prose, not enforced: Gate 1 shows its verdict and findings to the
  person, who approves by typing the command.
- `build-change` on Sonnet may build a complex plan less well: the live run logs it, and the
  owner can set `model: opus` from the result. The person can also type `/model opus` first.
- The gate may run twice per write when both skills are loaded (skill copies are not
  deduplicated): it is idempotent.
- The temp folder grows one small file per session that approves a plan; the OS's temp
  cleanup removes them. If cleanup removes a record mid-build, writes are denied and the
  person retypes the build command.
- Undo: revert the commit. `plan-change`, `build-change`, `reference.md` and `plan_approval.py`
  are new; `plan_check.py` moves back with the revert; the rest is wording.
