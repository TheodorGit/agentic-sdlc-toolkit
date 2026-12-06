---
name: build-change
description: Builds an approved plan to the engineering standard - the smallest change that meets every acceptance criterion, a test for each Coverage row written from the criterion, the repo's checks run and shown - then hands off to QA in a new session. Started only by the person typing /agentic-sdlc:build-change <plan path> as its own message, which is the plan's Gate 1 approval. Never commits.
argument-hint: "[plan path]"
disable-model-invocation: true
model: sonnet
allowed-tools: Read, Glob, Grep
hooks:
  PreToolUse:
    - matcher: "Write|Edit|NotebookEdit"
      hooks:
        - type: command
          command: python "${CLAUDE_PLUGIN_ROOT}/hooks/plan_approval.py"
---

# Build an approved plan

The person typed this command, and that is the approval of the plan at `$ARGUMENTS`: the
`plan_approval.py` hook checked the plan with `plan_check.py` and recorded it for this session.
From here until `/clear`, a write inside the repo outside `docs/plans/` is allowed only while
the plan is unchanged since that approval.

When a write is denied, stop and give the person the hook's reason. The two usual causes:
- No approval in this session. The command was typed inside a longer message, so it did not
  expand, or this skill was started some other way. Ask the person to type
  `/agentic-sdlc:build-change <plan path>` as its own message.
- The plan changed after the approval. Show what changed and ask the person to type the
  command again.

Never look for another way to write the file (a shell command, another tool): the block is
Gate 1 working.

## 1. Read

If `$ARGUMENTS` names no plan, ask which plan to build and stop. Otherwise read:
- the plan, and the spec its `Spec:` line names;
- the engineering standard, `${CLAUDE_PLUGIN_ROOT}/skills/dev/reference.md`, and the repo's
  `AGENTS.md` and `CLAUDE.md`: the repo's rules win where they differ;
- the code the plan's `## Changes` names, its callers and its tests, and how the repo already
  does the same kind of thing.

## 2. Build

- Make the change the plan describes, to the standard: the simplest code that meets every
  criterion, fitted to the patterns of the module it touches, readable without comments that
  say what it does, with errors handled where input arrives.
- Change only what the plan names. Code nearby that you would tidy stays as it is.
- Write the test each Coverage row names, from the criterion, not from the code: a test copied
  from the code proves only that the code does what it does. Check each new test would fail if
  the code it covers were broken.
- Change the reference docs that describe what you changed (README, flow docs), in the same
  change.
- If a criterion turns out not to be buildable as written, or the plan is wrong, stop and say
  what and why. Do not edit the plan to fit the code: the person approved that plan, and an
  edited plan locks the gate until they approve again.

## 3. Check

Run each check in the repo's Commands section (tests, lint, type checks) on its own, unpiped,
and show the command and its output. On a failure that is not a quick, obvious slip in your
own change, stop: show the failing lines and suggest `/agentic-sdlc:triage-failures` on a
machine-readable run (for pytest, `--junitxml`).

## 4. Report

Give the plan path, the files changed, a table of Coverage rows with the test that now covers
each, and a table of the checks (command, exit code, summary line).

Then check whether QA already tested this plan: Glob `qa-results/*/qa.md` and keep the reports
whose line 1 is `Plan: <plan path>`. End with the line that fits:
- No such report, or this session already answered the newest one's findings: QA has not seen
  this build. `Next: open a new session and run /agentic-sdlc:qa <plan path>, then run /agentic-sdlc:commit <one-line summary> here.`
- The newest such report (the latest date in its folder name, then the highest number) has
  findings this session has not answered: `Next: run /agentic-sdlc:dev <report path> here to answer its findings.`

QA runs in a new session because a tester who watched the code being written tests what the
author meant, not what the plan asked. Do not run `git add`, `git commit` or `git push`: the
commit skill is the one path to a commit, so every change gets the same docs check, rules
review and human approval.
