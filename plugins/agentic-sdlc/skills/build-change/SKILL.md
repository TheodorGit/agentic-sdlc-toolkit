---
name: build-change
description: Builds an approved plan to the engineering standard - the smallest change that meets every acceptance criterion, a test for each Coverage row that names one, written from the criterion - then measures a small change against its size limits and runs the tests it wrote. Started only by the person typing /agentic-sdlc:build-change <plan path> as its own message, which is the plan's Gate 1 approval. Never commits and starts no QA run: QA is offered by /agentic-sdlc:commit.
argument-hint: "[plan path]"
disable-model-invocation: true
model: sonnet
allowed-tools: Read, Glob, Grep, Bash(python "${CLAUDE_PLUGIN_ROOT}/skills/small-change/scripts/size_check.py"), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/skills/small-change/scripts/size_check.py"), PowerShell(python "${CLAUDE_PLUGIN_ROOT}/skills/small-change/scripts/size_check.py"), PowerShell(python3 "${CLAUDE_PLUGIN_ROOT}/skills/small-change/scripts/size_check.py")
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
- Write the test each Coverage row names, from the criterion, not from the code: a test
  copied from the code proves only that the code does what it does. Check each new test would
  fail if the code it covers were broken. For a plan whose first line starts `Small change:`,
  write each test at the level the behaviour lives; for any other plan write the unit tests
  only, and no test for a `QA: integration` or `QA: e2e` entry: QA writes those in its own
  session, when the person asks for QA at the commit.
- Change the reference docs that describe what you changed (README, flow docs), in the same
  change.
- If a criterion turns out not to be buildable as written, or the plan is wrong, stop and say
  what and why. Do not edit the plan to fit the code: the person approved that plan, and an
  edited plan locks the gate until they approve again.

## 3. Check

The `lint_on_edit` hook lints each edit. Run what follows, each command on its own, exactly as
written (use `python3` if `python` is not found), unpiped, so each exit code is the command's own.

1. When the plan's first line starts `Small change:`, measure the real change:

   ```
   python "${CLAUDE_PLUGIN_ROOT}/skills/small-change/scripts/size_check.py"
   ```

   Exit 1 means the change went over a limit or touched an always-too-big path: stop and ask
   "Keep the edit" (go on, and show the size in the report) or "Stop". Do not revert on your
   own. Exit 2 means it could not measure: say why and stop.
2. Run each test file you wrote or changed with the repo's test command from its Commands
   section, one at a time. On a failure, fix the code within the plan and run it again; when the
   plan itself is wrong, stop and say so. The repo's full checks run once, at the commit.

## 4. Report

Give the plan path, the files changed, a table of Coverage rows with the test that now covers
each, the size check's numbers for a small change, and each test run (command, exit code,
summary line). List every Coverage row marked `QA:` as untested until QA runs: the commit asks
whether to run it.

End with `Next: run /agentic-sdlc:commit <one-line summary>.`

Never run `git add`, `git commit` or `git push`: the commit skill is the one path to a commit,
so every change gets the same docs check, rules review and human approval.
