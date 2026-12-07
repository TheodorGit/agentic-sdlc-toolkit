---
name: build-change
description: Builds an approved plan to the engineering standard - the smallest change that meets every acceptance criterion, a unit test for each Coverage row that names one, written from the criterion - then runs QA in a separate headless session and answers its findings, up to three QA runs. Started only by the person typing /agentic-sdlc:build-change <plan path> as its own message, which is the plan's Gate 1 approval. Never commits.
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
- Write the unit test each Coverage row names, from the criterion, not from the code: a test
  copied from the code proves only that the code does what it does. Check each new test would
  fail if the code it covers were broken. Write no test for a `QA: integration` or `QA: e2e`
  entry: QA writes the integration, API and e2e tests in its own session.
- Change the reference docs that describe what you changed (README, flow docs), in the same
  change.
- If a criterion turns out not to be buildable as written, or the plan is wrong, stop and say
  what and why. Do not edit the plan to fit the code: the person approved that plan, and an
  edited plan locks the gate until they approve again.

## 3. QA in a separate session

Do not run the repo's checks here: QA runs every documented check, and the `lint_on_edit` hook
lints each edit. The commit reuses a `ready` QA run when no file changed since it, and otherwise
runs its verifier before Gate 2. QA runs in a separate session because a tester who watched the
code being written tests what the author meant, not what the plan asked. There is no human step
between the build and QA: the person reviews the whole change at the commit's Gate 2.

1. Start QA with Bash, from the repo root, with the plan path filled in. Run it in the
   background (`run_in_background`) and wait for it to finish; do not poll it:

   ```
   claude -p "/agentic-sdlc:qa <plan path>" --plugin-dir "${CLAUDE_PLUGIN_ROOT}" --max-turns 100 --allowedTools Read Glob Grep Skill Agent Edit Write Bash --disallowedTools AskUserQuestion
   ```

2. Glob `qa-results/*/qa.md`, keep the reports whose line 1 is `Plan: <plan path>`, and read
   the newest (the latest date in its folder name, then the highest number). If the run wrote
   no new report, stop and show the run's last lines.
3. Answer every finding as "Fixing QA findings" in `${CLAUDE_PLUGIN_ROOT}/skills/dev/SKILL.md`
   says. A `criteria` finding ends the loop: it goes to `plan-change` and Gate 1, because the
   person decides what the change is.
4. When this round fixed anything, start QA again (the command above). Stop after three QA runs, or when a
   round fixed nothing, and report what is left.

## 4. Report

Give the plan path, the files changed, a table of Coverage rows with the test that now covers
each, each QA run's report path and verdict, and one row per finding:
`| F-n or row | kind | fixed or disputed | the change, or the reason |`.

When the newest report has no finding left unanswered, end with
`Next: run /agentic-sdlc:commit <one-line summary>.` Otherwise name what is left and what it
needs. Do not run `git add`, `git commit` or `git push`: the commit skill is the one path to a
commit, so every change gets the same docs check, rules review and human approval.
