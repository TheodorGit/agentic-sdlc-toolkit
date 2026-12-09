---
name: plan-change
description: Plans a change bigger than a small change and gets it approved. Interviews when the request is vague, writes a plan with checkable acceptance criteria and a Coverage table to docs/plans/, checks it with plan_check.py, has plan-reviewer review it, and stops at Gate 1, where the person approves by typing /agentic-sdlc:build-change <plan path>. Loaded by /agentic-sdlc:dev, or run directly with a request or a docs/spec/ path. Writes nothing outside docs/plans/ before the approval. Not for a small fix (/agentic-sdlc:small-change).
argument-hint: "[what to build, or a docs/spec/ path]"
model: opus
allowed-tools: Read, Glob, Grep, Bash(python "${CLAUDE_SKILL_DIR}/scripts/plan_check.py" *), Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/plan_check.py" *), PowerShell(python "${CLAUDE_SKILL_DIR}/scripts/plan_check.py" *), PowerShell(python3 "${CLAUDE_SKILL_DIR}/scripts/plan_check.py" *)
hooks:
  PreToolUse:
    - matcher: "Write|Edit|NotebookEdit"
      hooks:
        - type: command
          command: python "${CLAUDE_PLUGIN_ROOT}/hooks/plan_approval.py"
---

# Plan a change and get it approved

A change goes wrong most often before the first line of code: the goal is vague, nobody wrote
down what "done" means, or the plan solves a problem nobody has. This skill writes down
checkable criteria, has an independent reviewer challenge the plan, and stops for the person's
approval. The build is `/agentic-sdlc:build-change`, which only the person can start.

**Gate 1 is held by a hook.** From now until `/clear`, `plan_approval.py` denies every Write,
Edit and NotebookEdit inside the repo outside `docs/plans/` until the person types
`/agentic-sdlc:build-change <plan path>` as its own message; editing the plan after that locks
it again. When a write is denied, say so and stop; do not look for another way to write the
file (a shell command, another tool). The block is the approval step working.

The request is `$ARGUMENTS`. If it is empty, ask what to build.

## 1. Understand

Read `AGENTS.md`, `CLAUDE.md`, the docs index (`docs/README.md` or `docs/INDEX.md`), the
`docs/flows/*.md` the request touches, `docs/design-brief.md` for UI work, the spec when one is
named, and the code the change will touch. Read the engineering standard,
`${CLAUDE_PLUGIN_ROOT}/skills/dev/reference.md`, when `/agentic-sdlc:dev` did not already load
it: the plan is held to it.

A request with no spec that leaves the purpose, the users or what done means unclear gets an
interview with `AskUserQuestion`. Ask those first, in one round. After that, ask only a
question whose answer changes what gets built, has no sensible default, and was not already
answered in this conversation. Anything still unknown goes in the plan as an open question
rather than another round of asking. A clear request gets no interview.

## 2. Write the plan

Write the plan with Write to `docs/plans/<slug>.md`: a slug of at most 5 lowercase words joined
by `-`; if that file exists, add `-2`, then `-3`. Do not use plan mode: plan mode picks its own
file name and has its own approval step, and Gate 1 below is this skill's approval step. If the
session is in plan mode, ask the person to leave it first.

Sections, in this order:

- `Spec: <path>` as the first line when the plan is built from a spec.
- `## Problem`: what is wrong or missing now, with evidence (file and line, or what the user
  sees).
- `## Sources`, when the repo's rules ask plans to cite their sources.
- `## Goal`: what changes, and what done means.
- `## Acceptance criteria`, only without a spec: `- AC-1: ...`, `- AC-2: ...`. Each one
  checkable: a test or a person can say pass or fail without asking anyone. "Fast" is not
  checkable; "the list returns 100 items in under 200 ms" is.
- `## UI contract`, only without a spec and only for UI work: `- UI-1: ...` for each route or
  screen, label, button, message and empty, error or success state. Quote an existing label
  with the path where it is found now; mark a new one `(new)`.
- `## Changes`: the files to create or change, and what changes in each.
- `## Tests`: the unit tests Dev writes with the code, for new and changed behaviour only, each
  naming what it covers; then the integration, API and e2e levels QA will add, each naming the
  item it covers. Dev writes unit tests only; QA writes the rest in its own session, when the
  person runs QA at the commit.
- `## Coverage`: a table with one row per `AC-n` and `UI-n`, the id in the first cell:
  `| AC-1 | <the change that meets it> | <the test that checks it> |`. The third cell is the unit
  test Dev writes, `QA: integration` or `QA: e2e` when only that level can show the item, or both
  separated by `; ` (`` `tests/test_x.py::test_y`; QA: integration ``). Keep one row per item.
- `## Risks`: what could go wrong and how to undo it.

With a spec, the plan defines no `AC-n` or `UI-n` of its own; its Coverage table covers the
spec's items. A criterion the spec lacks goes back to the spec as an open question, so each
change has one set of ids that the plan, the tests and the reviewers all count.

Hold the design to the engineering standard and the repo's `## Engineering standard`: the
simplest design that meets the criteria, fitted to the code that is there, nothing for a
requirement nobody stated.

Then run this alone, exactly as written (use `python3` if `python` is not found), and fix every
line it prints until it prints nothing:

```
python "${CLAUDE_SKILL_DIR}/scripts/plan_check.py" <plan path>
```

It checks that the criteria exist and that every item has exactly one Coverage row. That is
counting, which a script does not get wrong, and the same script runs again when the person
approves: a plan that fails it cannot be approved.

## 3. Review

Delegate to the `agentic-sdlc:plan-reviewer` agent with the plan path. It has not seen this
conversation, which is the point: it judges the plan as written.

Show its findings in chat as it gave them. Then check each one against the repo and its rules
before changing the plan: a reviewer asked to find problems always finds some, and fixing every
one adds layers and tests for cases that cannot happen. Fold in what breaks a criterion, a
rule, correctness or the engineering standard; for each finding you do not take, say why. Run
`plan_check.py` again after the changes. On `VERDICT: REVISE`, review the revised plan once
more.

## 4. Gate 1: ask for approval, then end your turn

Show the plan path, the verdict, each finding with what you did about it, and a short summary
of the plan (goal, criteria count, files). Then end with this line, the plan path filled in,
and end the turn:

`Approve by typing, as its own message: /agentic-sdlc:build-change <plan path>. To change the plan, say what to change.`

Never start the build yourself, and never in the same turn as this summary. A "yes" or "go
ahead" in chat is not the approval: the hook records only the typed command, so answer it by
repeating the line above. When the person asks for changes instead, revise the plan, run
`plan_check.py`, and show Gate 1 again; a big change goes back through the review.

Do not run `git add`, `git commit` or `git push`.
