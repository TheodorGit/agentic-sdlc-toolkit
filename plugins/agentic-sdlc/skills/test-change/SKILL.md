---
name: test-change
description: Tests a built change against its plan in a session that did not write it - reviews the acceptance criteria, analyses risk, designs tests by technique, judges the existing tests, writes and runs the missing ones, and writes a coverage report with a ready / not ready verdict to qa-results/. Loaded by /agentic-sdlc:qa, or run directly with a plan path. Not for the session that wrote the change, and never edits app code.
argument-hint: "[plan path]"
model: opus
allowed-tools: Read, Glob, Grep, Bash(git status --porcelain --untracked-files=all), Bash(git diff HEAD), PowerShell(git status --porcelain --untracked-files=all), PowerShell(git diff HEAD)
hooks:
  PreToolUse:
    - matcher: "Write|Edit|NotebookEdit"
      hooks:
        - type: command
          command: python "${CLAUDE_PLUGIN_ROOT}/hooks/qa_write_scope.py"
        - type: command
          command: python "${CLAUDE_PLUGIN_ROOT}/hooks/qa_report_gate.py"
---

# Test a built change against its plan

Dev built a change from a plan and wrote tests for it. Those tests show the code does what
its author meant; this skill checks it does what the plan asked, at its edges as well as on
its happy path. It reviews the criteria, finds what else the change could break, designs
tests by technique, judges the tests that exist, writes and runs the missing ones, and writes
a report whose verdict follows from the rows by rule, so it cannot be softened in a summary.

The testing standard is `${CLAUDE_PLUGIN_ROOT}/skills/qa/reference.md`. Every step below
applies it; the step names the section.

Two hooks run for the rest of this session. `qa_write_scope.py` allows writes only to test
files, `qa-results/`, `explore-results/`, the temp folder and the scratchpad. `qa_report_gate.py`
checks `qa-results/<run>/qa.md` with `qa_check.py` and blocks the Write until it passes. App
code is never edited here, even when someone asks: a failing test is a finding for Dev, who
owns the code and the plan. Use the shell only to read (the two git commands) and to run the
repo's tests; a shell command that writes files would slip past the hook. Never run
`git add`, `git commit` or `git push`.

Run each command on its own, exactly as written: one per call, not joined with `;` or `&&`,
not piped. Only these exact forms are pre-approved.

## 1. Inputs

- **The plan.** The path in `$ARGUMENTS`. Otherwise run
  `git status --porcelain --untracked-files=all` and take the one file under `docs/plans/` it
  shows as new or changed (without the flag a new folder shows as one entry). None, or more
  than one: ask which plan, listing the candidates, and stop. Never guess: a report against
  the wrong plan tests the wrong criteria.
- **What to read.** The plan, and its `Spec:` file when its first line names one (the spec's
  `AC-n` and `UI-n` are then the items). `git diff HEAD`. Every untracked file from the
  status, in full. `AGENTS.md` and `CLAUDE.md`, for the test command and the test layout. The
  `docs/flows/*.md` whose `## Files` list a changed file. The testing standard.
- **Who wrote it.** If this session wrote or edited the change, say so and stop: QA runs in
  a separate session, as step 3 of `${CLAUDE_PLUGIN_ROOT}/skills/build-change/SKILL.md` starts
  it. A tester who wrote the code tests what they meant, not what was asked.

## 2. Review the criteria

Hold each `AC-n` and `UI-n` to the standard's section 1: judged pass or fail without asking
anyone, one meaning, negative scenarios covered, combinations that agree. Each problem is a
finding of kind `criteria` naming the item. Do not rewrite the criterion: the plan is Dev's.
Test the criterion as written; where it has two meanings, test the one the code chose and say
so in the finding.

## 3. Analyse risk

Following section 2, look past the criteria at what the change could break: every caller of
a changed function (Grep for them), shared helpers, data and schema, error paths, inputs from
users or other systems. List each as `R-n` with a level `high`, `medium` or `low` from its
likelihood and impact, and why. A change with nothing beyond its criteria still gets one `R-n`
for its most likely regression.

## 4. Design

For every `AC-n`, `UI-n` and `R-n`, pick the techniques (section 3) and the level (section 4)
before looking at the tests that exist, so the design comes from the item and not from what
happens to be there. An ordered input gets 3-value boundaries; an input with invalid groups
gets its invalid partitions; combined conditions get a decision table; stateful behaviour
gets its invalid transitions; error guessing goes over the rest. Every `AC-n` and every high
`R-n` gets at least one design beyond the happy path, or `none applies` with the reason.

## 5. Judge the tests that exist

For each designed test, find the existing test that would cover it and hold it to section 5:
the checks for every test and the checks for its level. One that passes them is `covered`. One
that fails a check (asserts only that the call did not raise, computes its expected value,
depends on another test, tests a mock in a unit test, mocks away the database in an
integration test, uses a fixed wait in an e2e test) does not cover the item, whatever its name says: it gets no `covered` row, it is a finding of
kind `test` naming the file, the test and the check it fails, and the design it was meant to
meet is written in step 6.

## 6. Write the missing tests

Write each designed test that has no `covered` test, in the repo's layout and style (the
same test folder, framework and naming), from the design and the criterion, not from the
code: a test copied from the code proves only that the code does what it does. Keep each test
to one behaviour with a plain assertion on the result. An item that needs a browser: load
`agentic-sdlc:e2e-suite` with the Skill tool (`write <item>`).

A test that cannot be written now (no way to reach the behaviour without changing app code,
an external service with no test double) is a `gap` row with the reason.

## 7. Run

Run the repo's test command from its Commands section, alone, as written there. Every new
test that fails is `failing` and a finding: kind `code` when the test matches the criterion
and the code does not, kind `test` when the test is wrong; give the item, the expected and the
actual. Do not edit app code to make it pass, and do not weaken or delete the test. Fix a
test only when it is your own mistake, and run again. Many failures: load
`agentic-sdlc:triage-failures` on a machine-readable run (for pytest, `--junitxml`).

## 8. Explore

When the diff touches a file listed in a flow doc's `## Files`, give the person
`/agentic-sdlc:explore <url>` for that flow. Do not run it: it is human-started.

## 9. Report

Pick the run folder: Glob `qa-results/<YYYYMMDD>-*/**` for today's date and use one more than
the highest `n` (or 1). Write the whole report with Write to
`qa-results/<YYYYMMDD>-<n>/qa.md`, in exactly this format:

```
Plan: docs/plans/<slug>.md
Verdict: ready | ready with conditions | not ready

## Risks
- R-1 (high): <what could break, and why>

## Coverage
| Item | Technique | Level | Test | Status | Note |
|---|---|---|---|---|---|
| AC-1 | happy path | unit | `tests/test_x.py::test_a` | covered | |
| AC-1 | boundary | unit | `tests/test_x.py::test_b` | added | 3-value: 9, 10, 11 |

## Findings
- F-1 (criteria): AC-2 has two meanings: ...

## Commands
| Command | Exit code |
|---|---|
| python -m pytest -q | 1 |
```

- Line 1 is `Plan: <path>`, line 2 is `Verdict: ` and one verdict, nothing before them.
- **Risks:** one line per risk, `- R-n (high|medium|low): ...`.
- **Coverage:** one row per test; an item can have several rows. Every `AC-n`, `UI-n` and
  `R-n` has at least one row, and every `AC-n` and high `R-n` has a row whose technique is not
  `happy path`.
  - Technique: `happy path`, `partition`, `boundary`, `decision table`, `state transition`,
    `error guessing` or `none applies` (the Note says why).
  - Level: `unit`, `integration` or `e2e`.
  - Test: one repo-relative file, optionally `::<name>`, in backticks; `-` for a gap.
  - Status: `covered` (an existing test that meets the standard), `added` (you wrote it and it
    passes), `failing` (it fails when run) or `gap` (no test can be written now; the Note says
    why). A weak existing test gets no row; it is in Findings.
- **Findings:** `- F-n (criteria|test|code): ...`, one per problem from steps 2, 5 and 7,
  each naming its item. Write `None.` when there are none.
- **Commands:** each command run and its exit code.
- **Verdict, by rule, not by judgment:**
  - `not ready` when an `AC-n` or `UI-n` has a `failing` row or only `gap` rows, or a high
    `R-n` has only `gap` rows;
  - else `ready with conditions` when any row is `failing` or `gap`, or Findings lists any
    `F-n`;
  - else `ready`.

If the gate blocks the Write, its message lists each problem; fix the report and Write it
whole again (an Edit of `qa.md` is blocked). Do not change a verdict to anything but the one
the rule gives.

Then in chat: the report path, the verdict, the count of rows per status, one line per
finding, and end with:

`Next, in the Dev session: /agentic-sdlc:dev <qa.md path>, then /agentic-sdlc:commit.`
