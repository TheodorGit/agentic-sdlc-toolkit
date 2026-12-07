# 0.7.0: QA owns integration, API and e2e tests; commit reuses a fresh QA run; lint_on_edit stays in the project

## Problem

1. Dev and QA both write tests at every level. `plugins/agentic-sdlc/skills/build-change/SKILL.md`
   (`## 2. Build`) has Dev "Write the test each Coverage row names", whatever its level, and
   `plugins/agentic-sdlc/skills/dev/reference.md` (`## 6. Tests with the code`) says the same.
   `plugins/agentic-sdlc/skills/test-change/SKILL.md` (`## 6. Write the missing tests`) then writes
   any test at any level that Dev did not. So the author of the code is the main tester of its
   integration, API and e2e behaviour, which the QA session exists to avoid.
2. Every commit runs every check again. `plugins/agentic-sdlc/skills/commit/SKILL.md`
   (`## 3. Run the checks (verifier)`) always delegates to the verifier, even when a QA run has
   just run the tests on the same files. That breaks the uncommitted `AGENTS.md` rule "Run each
   check once per state of the files" (`## Rules`). QA today runs only the test command
   (`test-change/SKILL.md`, `## 7. Run`), so its run cannot stand in for the verifier's lint and
   validators either.
3. `plugins/agentic-sdlc/hooks/lint_on_edit.py` (`run`, lines 40-45) lints any `.py` file the
   session writes, including the session scratchpad outside the project, with the project's ruff
   config, and blocks on style findings there. Open finding in `docs/verification-log.md`
   (`## Open findings`, "`lint_on_edit` (2026-11-14)").

## Sources

- Anthropic, Claude Code best practices, https://code.claude.com/docs/en/best-practices: the
  writer/reviewer pattern ("A second session is also the easiest independent reviewer you can
  get", already quoted in `skills/qa/reference.md`), for QA writing the tests the author did not.
- Google Engineering Practices (CC-BY 3.0), "What to look for in a code review", Tests,
  https://google.github.io/eng-practices/review/reviewer/looking-for.html: unit tests come in the
  same change as the production code; for Dev's unit tests with the code.
- Anthropic, Claude Code hooks reference, https://code.claude.com/docs/en/hooks: PreToolUse input
  (`tool_input`, `cwd`, `CLAUDE_PROJECT_DIR`) and exit codes, for the `qa_report_gate.py` record
  step and the `lint_on_edit.py` path check.
- Anthropic, Claude Code skills, https://code.claude.com/docs/en/skills: `allowed-tools` in skill
  frontmatter, for the commit skill's new pre-approved command.
- git, `git ls-files`, https://git-scm.com/docs/git-ls-files: `--cached --others
  --exclude-standard` lists the non-ignored work tree, as `commit/scripts/snapshot.py` already
  uses it.
- lint_on_edit (item 3): None: a fix.

## Goal

Dev writes unit tests with the code; QA designs, writes and runs the integration, API and e2e
tests, judges Dev's unit tests, and runs every documented check. A commit made right after a
`ready` QA run on the same files takes that run's checks instead of running them again.
`lint_on_edit` lints only files inside the project. The uncommitted `AGENTS.md` check-once rule
ships in this release, and the plugin version is 0.7.0.

Not changed: `small-change` (no QA session runs after it, so its author still writes the test at
the level the behaviour lives), the verifier agent, and `e2e-suite`.

## Acceptance criteria

- AC-1: `plan-change/SKILL.md` (`## 2. Write the plan`) gives each Coverage row's third cell as
  the unit test Dev writes, `QA: integration` or `QA: e2e` when only that level can observe the
  item, or both separated by `; ` (`` `tests/test_x.py::test_y`; QA: integration ``) when the item
  has logic a unit test can pin and behaviour only a higher level shows. One row per item, as
  `plan_check.py` requires. `## Tests` lists the unit tests and names the levels QA will add. A
  plan-change eval on a request with an API criterion produces a plan whose row for it names a
  unit test and `QA: integration` in the one cell.
- AC-2: `build-change/SKILL.md` (`## 2. Build`) has Dev write each unit test a row names and no
  test for a `QA: <level>` entry. A build-change eval on a plan with a unit-only row, a QA-only
  row and a combined row ends with the two unit tests written and no new integration, API or
  e2e test file.
- AC-3: `dev/reference.md` (`## 6. Tests with the code`) says Dev writes unit tests for a planned
  change and QA writes the integration, API and e2e tests, with `small-change` as the stated
  exception; `dev/SKILL.md` (`## Fixing QA findings`, the `gap` item) has Dev write a missing
  unit test, and for a `gap` on an integration, API or e2e item fix only what blocks the test
  (for example code the test cannot reach) and leave the test to the next QA run. A dev eval on
  a report with both kinds of `gap` row answers each that way.
- AC-4: `qa_check.py` prints a problem for a Coverage row with level `unit` and status `added`,
  saying a missing unit test is Dev's: a `test` finding with a `gap` row. A report whose `added`
  rows are all `integration` or `e2e` passes as before.
- AC-5: `test-change/SKILL.md` (`## 5. Judge the tests that exist`, `## 6. Write the missing
  tests`) writes the missing integration, API and e2e tests, and reports a missing or weak unit
  test as a `test` finding for Dev with a `gap` row whose Note names the finding; `qa/SKILL.md`
  and its description say the same split. Test-change evals `happy-path-only` and `weak-test`
  end with no unit test added and the unit gaps as findings.
- AC-6: `test-change/SKILL.md` (`## 7. Run`) runs the checks the verifier would run, found and
  skipped by the verifier's own rules, copied word for word from `agents/verifier.md` (`## Steps`
  items 1 and 2: the source order, and the skip list "deploys, pushes, publishing, commands that
  need secrets or paid APIs, `git commit`"), each alone and as written. Every check runs after
  QA's last write to a test file; when QA fixes its own test, it runs every check again.
  `## Commands` (`## 8. Report`) lists each check once, from that final run, with its exit
  code. A check other than the tests that exits non-zero is a `code` finding naming the command
  and its first error lines.
- AC-7: When `qa_report_gate.py` lets a Write of `qa-results/<run>/qa.md` through, it records the
  work tree (path and SHA-256 of every non-ignored file outside `qa-results/`) to
  `qa-results/<run>/tree.json`. A blocked Write records nothing. If recording fails, the Write is
  still allowed and stderr gets one `qa_report_gate.py:` line.
- AC-8: `python plugins/agentic-sdlc/skills/commit/scripts/qa_fresh.py`, run from a repo root,
  exits 0 and prints `fresh: <report path>` only when the newest report (among the
  `qa-results/<YYYYMMDD>-<n>/` folders that hold a `qa.md`, the latest date, then the highest
  `n` compared as numbers) has `Verdict: ready`, at least one
  `## Commands` row, every exit code `0`, and a `tree.json` equal to the current work tree.
  Otherwise it exits 1 and prints `not fresh: <reason>`: no report, no `tree.json`, a verdict
  other than `ready`, no Commands row, a non-zero exit, or a file modified, added or deleted
  since the report, or a `tree.json` that is not valid JSON or has no `files` object (so commit
  falls back to the verifier rather than stopping). A change under `qa-results/` alone keeps it
  fresh. A git error exits 2.
- AC-9: `commit/SKILL.md` (`## 3. Run the checks (verifier)`) runs `qa_fresh.py` alone first and
  its `allowed-tools` list it as for the other scripts (after the docs-updater subagent has run,
  the call may still ask for approval, as `snapshot.py compare` does; the step says so). On
  exit 0 it skips the verifier and Gate 2's Checks item
  shows the report path and that report's `## Commands` table; on exit 1 it delegates the
  verifier as now; on exit 2 it stops and shows the error.
- AC-10: `lint_on_edit.py` stays quiet (exit 0, no output) for a `.py` file whose resolved path
  is outside the resolved project folder, including a path that leaves it through `..`, and
  still blocks a file with a ruff finding inside the project.
- AC-11: `AGENTS.md` holds the check-once rule as in the working tree now, and
  `plugins/agentic-sdlc/.claude-plugin/plugin.json` has `"version": "0.7.0"`.
- AC-12: The reference docs match: `plugins/agentic-sdlc/README.md` (build-change, qa,
  test-change, commit, lint_on_edit rows), `README.md` and `docs/AI_SDLC.md` where they say who
  writes which tests or what commit runs, and `docs/BEST_PRACTICES.md` (a row for "the author
  writes unit tests, an independent QA session writes integration, API and e2e tests", enforced
  by `qa_check.py`).
- AC-14: After the live runs below, `docs/verification-log.md` has a row for each, and its open
  findings for `lint_on_edit` and for `qa` and `test-change` are removed. The log records runs
  that happen after QA, so this is checked at the commit's Gate 2, not in a QA run.

- AC-13: No skill or agent file under `plugins/agentic-sdlc/` points to another part by its
  number ("step 3", "steps 2, 5 and 7", "item 1", "section 4", "step 5.3", "`## Steps` items 1
  and 2"); each such reference names the heading or bold label it means (for example "as
  `## QA in a separate session` of `skills/build-change/SKILL.md` says", "the standard's
  Criteria review"). A test fails on any `step <digit>`, `steps <digit>`, `item <digit>` or
  `section <digit>` in those files.

## Changes

- `plugins/agentic-sdlc/skills/plan-change/SKILL.md`, `## 2. Write the plan`: the `## Tests` and
  `## Coverage` bullets as in AC-1.
- `plugins/agentic-sdlc/skills/build-change/SKILL.md`: `## 2. Build` test bullet, the
  frontmatter description ("a unit test for each Coverage row that names one"), and the
  `## 3. QA in a separate session` opening ("the commit's verifier runs every check before
  Gate 2" becomes: QA runs every check, and the commit reuses that run when nothing changed
  since it).
- `plugins/agentic-sdlc/skills/dev/reference.md`, `## 6. Tests with the code`: the split and the
  small-change exception; `## 8. Evidence`, first bullet: the same wording about who runs the
  checks. `plugins/agentic-sdlc/skills/dev/SKILL.md`, `## Fixing QA findings`: step 2, the `gap`
  item, and step 3 (who runs the checks).
- `plugins/agentic-sdlc/skills/qa/SKILL.md`: description and opening paragraph.
  `plugins/agentic-sdlc/skills/qa/reference.md`, `## 4. Level`: one line saying unit tests are
  Dev's and QA judges them; integration, API and e2e are QA's.
- `plugins/agentic-sdlc/skills/test-change/SKILL.md`: description and intro ("wrote unit tests";
  the shell sentence becomes "use the shell only to read (the two git commands) and to run the
  repo's documented checks; a check may write its own outputs, such as caches and build
  folders, but run no command meant to change a file"),
  `## 5. Judge the tests that exist`, `## 6. Write the missing tests`, `## 7. Run` (every
  documented check), `## 8. Report` (`## Commands` lists every check; the `gap` Note for a unit
  test names its finding).
- `plugins/agentic-sdlc/skills/test-change/scripts/qa_check.py`: the AC-4 problem line.
- `plugins/agentic-sdlc/skills/commit/scripts/qa_fresh.py` (new, stdlib only): `record <run dir>`
  writes `tree.json`; no argument checks freshness as in AC-8. It reuses `state()` from
  `snapshot.py` in the same folder and drops paths under `qa-results/`.
- `plugins/agentic-sdlc/hooks/qa_report_gate.py`: after `qa_check.py` passes, run
  `qa_fresh.py record qa-results/<run>` (subprocess, same timeout handling as the check) and
  fail open on any error.
- `plugins/agentic-sdlc/skills/commit/SKILL.md`: `allowed-tools` entries for `qa_fresh.py` (Bash
  and PowerShell, as the other scripts), `## 3.` as in AC-9, `## 6.` Checks item.
- `plugins/agentic-sdlc/hooks/lint_on_edit.py`, `run`: after building `target`, return `""` when
  `target.resolve()` is not relative to `project.resolve()`.
- References by number (AC-13), replaced by the heading or label they mean, in:
  `agents/verifier.md` ("step 3"); `skills/build-change/SKILL.md` ("item 1");
  `skills/commit/SKILL.md` ("step 1", "step 2", "step 3", "step 5"); `skills/dev/SKILL.md` and
  `skills/test-change/SKILL.md` ("step 3 of .../build-change/SKILL.md");
  `skills/docs-setup/SKILL.md` ("step 5", "step 5.3"); `skills/small-change/SKILL.md`
  ("step 4"); `skills/spec/SKILL.md` ("step 1", "step 3", "step 4");
  `skills/test-change/SKILL.md` ("section 1" to "section 5" of the testing standard, "step 6",
  "steps 2, 5 and 7", and the verifier's "items 1 and 2"); `skills/dev/reference.md`
  ("5. Judging a test" becomes "Judging a test").
- `plugins/agentic-sdlc/.claude-plugin/plugin.json`: version 0.7.0. `AGENTS.md`: kept as it is.
- Reference docs in AC-12. Eval cases in `local-evals/` (`plan-change`, `build-change`, `dev`,
  `test-change`, `commit`) updated or added for AC-1, AC-2, AC-3, AC-5 and AC-9; these are local
  only and use Claude.

## Tests

Unit (pytest, in CI):
- `tests/test_qa_check.py`: an `added` row at level `unit` gives the AC-4 problem; `added` rows at
  `integration` and `e2e` give none.
- `tests/test_qa_fresh.py` (new), each in a temp git repo with `record` run first: fresh after
  record; not fresh after a modified, an added and a deleted file; fresh after a change only under
  `qa-results/`; not fresh for `Verdict: ready with conditions`, a Commands row with exit 1, no
  Commands row, no `tree.json`, no `qa-results/`; the newest report is `20261207-10` over
  `20261207-9` and over `20261206-12`; a newer folder holding only `tree.json` is passed over
  for the newest one with a `qa.md`; a `tree.json` that is not JSON, or has no `files` object,
  is not fresh (exit 1); exit 2 outside a git repo.
- `tests/test_qa_report_gate.py`: a passing Write of `qa-results/<run>/qa.md` leaves a `tree.json`
  in that run folder; a blocked Write leaves none; with `qa_fresh.py` unreadable or failing, the
  Write is allowed with one `qa_report_gate.py:` line on stderr.
- `tests/test_hooks.py`: `lint_on_edit` on a file with `import os` outside the project folder is
  quiet; the same file inside the project, by absolute path and by relative path, blocks with
  F401; a `<project>/../outside/bad.py` path is quiet. The existing F401 and clean-file tests move
  their file inside the project folder (a temp project, ruff found through `PATH`), since a temp
  file under `CLAUDE_PROJECT_DIR=<this repo>` is now outside it.

- `tests/test_skill_refs.py` (new): every `.md` under `plugins/agentic-sdlc/agents/` and
  `plugins/agentic-sdlc/skills/` has no match for `\b(steps?|items?|sections?) \d`
  (case-insensitive); a planted line in a temp file is caught, so the pattern is proven to fire.

Local only (use Claude):
- skill-creator eval loop for `plan-change`, `build-change`, `dev`, `test-change` and `commit`, on
  the cases in AC-1, AC-2, AC-3, AC-5 and AC-9 plus each skill's existing cases.
- Live runs, logged in `docs/verification-log.md`: (a) on a scratch clone of the showcase app,
  `/agentic-sdlc:dev <a request with an API criterion>`, which loads `plan-change`: the plan
  has a combined unit and `QA: integration` cell (AC-1); after Gate 1 the build writes unit tests
  only and build-change starts QA headless, which adds integration or e2e tests, runs every
  check after its last test write and writes `tree.json` (AC-2, AC-5, AC-6, AC-7);
  (b) `/agentic-sdlc:commit` right after a `ready` report, showing the skip, and once after a
  further edit, showing the verifier run (AC-9); (c) a Write of a `.py` file to the session
  scratchpad with a ruff finding, not blocked (AC-10).

## Coverage

| Item | Change | Test |
|---|---|---|
| AC-1 | `plan-change/SKILL.md` Tests and Coverage bullets | plan-change eval, API-criterion case (local, Claude); live run (a) |
| AC-2 | `build-change/SKILL.md` `## 2. Build` | build-change eval, mixed-rows case (local, Claude); live run (a) |
| AC-3 | `dev/reference.md` `## 6.`, `dev/SKILL.md` gap item | dev eval `qa-findings` with both gap kinds (local, Claude) |
| AC-4 | `qa_check.py` | `tests/test_qa_check.py` unit-added cases |
| AC-5 | `test-change/SKILL.md` steps 5 and 6, `qa/SKILL.md` | test-change evals `happy-path-only`, `weak-test` (local, Claude); live run (a) |
| AC-6 | `test-change/SKILL.md` steps 7 and 8 | test-change eval checking the Commands table (local, Claude); live run (a) |
| AC-7 | `qa_report_gate.py`, `qa_fresh.py record` | `tests/test_qa_report_gate.py` record cases |
| AC-8 | `qa_fresh.py` check | `tests/test_qa_fresh.py` |
| AC-9 | `commit/SKILL.md` steps 3 and 6, `allowed-tools` | commit eval, fresh-report case (local, Claude); live run (b) |
| AC-10 | `lint_on_edit.py` `run` | `tests/test_hooks.py` lint path cases; live run (c) |
| AC-11 | `AGENTS.md`, `plugin.json` | `git diff` read at Gate 2 |
| AC-12 | reference docs | rules-reviewer at commit; read at Gate 2 |
| AC-14 | `docs/verification-log.md` | read at the commit's Gate 2 |
| AC-13 | the files listed under Changes, references by number | `tests/test_skill_refs.py` |

## Risks

- QA's checks miss one the verifier would run (QA reads the Commands section differently), and
  commit skips it. Limited by AC-6 copying the verifier's rules word for word, and the eval; CI still runs ruff, pytest and plugin
  validate on push. Undo: drop the `qa_fresh.py` call from commit step 3.
- Git-ignored files are not in `tree.json`, so a change to one (`.env`, a local config) after the
  report does not make it stale. Same blind spot as `snapshot.py`; tests that depend on ignored
  files are rare. Accepted and stated in `commit/SKILL.md` step 3.
- Recording hashes every non-ignored file inside the PreToolUse hook; a very large repo could hit
  the hook timeout. It fails open: no `tree.json`, so commit runs the verifier.
- For a pure library, most edge cases live at unit level, so QA reports missing boundary unit
  tests to Dev instead of writing them, and the QA loop takes an extra round. That is the
  owner's split (Dev unit, QA the rest).
- Changed skill wording shifts behaviour the old evals pinned. Each changed skill's whole eval set
  runs again, not only the new cases. Undo for any part: revert its files; the three items touch
  separate files except the reference docs.
