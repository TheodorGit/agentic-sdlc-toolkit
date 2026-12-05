---
name: dev
description: Takes a feature, or any change bigger than a small change, from the request to an approved plan and a built, tested change. Interviews when the request is vague, writes a plan with checkable acceptance criteria to docs/plans/, gets it reviewed by plan-reviewer, stops for approval, then builds with tests and runs the local checks. Hands off to /agentic-sdlc:qa in a new session, then /agentic-sdlc:commit; never commits. Use when asked to build, add or implement something that needs a plan, or with a docs/spec/ path. Not for a small fix (that is /agentic-sdlc:small-change) and not for one step of work already in progress.
argument-hint: "[what to build, or a docs/spec/ path]"
model: opus
allowed-tools: Read, Glob, Grep, Bash(python "${CLAUDE_SKILL_DIR}/scripts/plan_check.py" *), Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/plan_check.py" *), PowerShell(python "${CLAUDE_SKILL_DIR}/scripts/plan_check.py" *), PowerShell(python3 "${CLAUDE_SKILL_DIR}/scripts/plan_check.py" *)
---

# Build a change: plan, review, approval, build

A change bigger than a one-line fix goes wrong most often before the first line of code: the
goal is vague, nobody wrote down what "done" means, or the plan solves a problem nobody has.
This skill fixes that order. It writes down checkable criteria, has an independent reviewer
challenge the plan, and builds only after a person approves it. Committing stays with
`/agentic-sdlc:commit`, so the docs check, the rules review and the human approval of the diff
still happen.

There is one human gate here, Gate 1: nothing is built until the person approves the reviewed
plan, in a later message than the one that shows it.

## 1. Route by size

The request is `$ARGUMENTS`. If it is empty, ask what to build.

- **Small:** a typo, a one-function fix or a renamed label, clearly within the repo's small
  change limits (3 code files and 100 changed lines unless `AGENTS.md` sets a
  `Small change limit:`). Start `/agentic-sdlc:small-change` with the request using the Skill
  tool and follow it instead; a plan and a review would cost more than the change.
- **Big feature, no spec:** a new user flow, or work that needs more than one plan. Write
  nothing and end with:
  `Next: /agentic-sdlc:spec <topic>, then /agentic-sdlc:dev <spec path> in a fresh session.`
  A spec settles what to build across several plans, and a fresh session starts the build with
  a clean context and a written definition of done.
- **Everything else**, and any request that names a `docs/spec/` file: go on to step 2.

## 2. Understand

Read `AGENTS.md`, `CLAUDE.md`, the docs index (`docs/README.md` or `docs/INDEX.md`), the
`docs/flows/*.md` the request touches, `docs/design-brief.md` for UI work, the spec when one is
named, and the code the change will touch. Work in this conversation: what you read here is
what the plan rests on.

A request with no spec that leaves the purpose, the users or what done means unclear gets an
interview with `AskUserQuestion`. Ask those first, in one round. After that, ask only a
question whose answer changes what gets built, has no sensible default, and was not already
answered in this conversation. Anything still unknown goes in the plan as an open question
rather than another round of asking. A clear request gets no interview.

## 3. Write the plan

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
- `## Tests`: tests for new and changed behaviour only, each naming what it covers.
- `## Coverage`: a table with one row per `AC-n` and `UI-n`, the id in the first cell:
  `| AC-1 | <the change that meets it> | <the test that checks it> |`.
- `## Risks`: what could go wrong and how to undo it.

With a spec, the plan defines no `AC-n` or `UI-n` of its own; its Coverage table covers the
spec's items. A criterion the spec lacks goes back to the spec as an open question, so each
change has one set of ids that the plan, the tests and the reviewers all count.

Hold the plan to the repo's `## Engineering standard` when `AGENTS.md` or `CLAUDE.md` has one:
the simplest design that meets the criteria, nothing for a requirement nobody stated.

Then run this alone, exactly as written (use `python3` if `python` is not found), and fix every
line it prints until it prints nothing:

```
python "${CLAUDE_SKILL_DIR}/scripts/plan_check.py" <plan path>
```

It checks that the criteria exist and that every item has exactly one Coverage row. That is
counting, which a script does not get wrong, and it saves a review round.

## 4. Review

Delegate to the `agentic-sdlc:plan-reviewer` agent with the plan path. It has not seen this
conversation, which is the point: it judges the plan as written.

Show its findings in chat as it gave them. Then check each one against the repo and its rules
before changing the plan: a reviewer asked to find problems always finds some, and fixing every
one adds layers and tests for cases that cannot happen. Fold in what breaks a criterion, a
rule, correctness or the engineering standard; for each finding you do not take, say why. Run
`plan_check.py` again after the changes. On `VERDICT: REVISE`, review the revised plan once
more.

## 5. Gate 1: ask for approval, then end your turn

Show the plan path, the verdict, each finding with what you did about it, and a short summary
of the plan (goal, criteria count, files). Ask the person to approve it or say what to change.
End the turn there. Never start the build in the same turn as this summary.

## 6. Build, only after approval

On an explicit approval in the person's next message:

- Make the smallest change that meets every criterion, to the engineering standard. Leave
  surrounding code alone, even code you would tidy.
- Write the test each Coverage row names, from the criterion, not from the code: a test copied
  from the code only proves the code does what it does.
- Run each check in the repo's Commands section (tests, lint, type checks) on its own, unpiped,
  and show its output. On a failure, stop: show the failing lines and suggest
  `/agentic-sdlc:triage-failures` on a machine-readable run (for pytest, `--junitxml`).
- If a criterion turns out not to be buildable as written, stop and ask. Do not quietly change
  the plan: the person approved that plan.

If the person asks for changes instead, revise the plan, run `plan_check.py`, and show Gate 1
again; a big change to the plan goes back through the review.

## 7. Report

Give the plan path, the files changed, a table of Coverage rows with the test that now covers
each, and a table of the checks (command, exit code, summary line). End with:

`Next: open a new session and run /agentic-sdlc:qa <plan path>, then run /agentic-sdlc:commit <one-line summary> here.`

Do not run `git add`, `git commit` or `git push`: the commit skill is the one path to a commit,
so every change gets the same docs check, rules review and human approval.
