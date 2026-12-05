# Plan: the `qa` role and the `test-change` task skill

Step 4 of `docs/plans/toolkit-roles-refactor.md` (its slice 4). Where this plan differs from
that slice, this plan holds; the differences are listed at the end of Goal. Revised after the
first approval (owner, 2026-12-05): `qa` is the team's senior QA engineer, a general role that
loads the task component a job needs; testing a built change is one such task, `test-change`.

## Problem

- Nobody checks a built change against its plan except the session that built it. `dev` step 6
  writes the tests for its own Coverage rows and step 7 hands straight to
  `/agentic-sdlc:commit` (`skills/dev/SKILL.md`, step 7). A test written by the author, from
  the author's code, proves the code does what it does, not what the criterion asked.
- Nothing designs tests. A criterion counts as tested when one test touches it, usually the
  happy path; no one asks for the boundary, the invalid input, the error state or the second
  caller of a changed function.
- Nothing judges the tests that exist: a test can carry a criterion's name and assert nothing
  that matters, or test a mock instead of the behaviour.
- Nobody says whether the change is ready. `verifier` reports pass or fail of the checks that
  exist; nothing weighs untested risk, failing tests and weak criteria into a verdict.
- The QA components (`e2e-suite`, `explore`, `triage-failures`) have no role that knows when
  each one is the right tool: the user picks each by hand, and none of them carries a shared
  testing standard.

## Sources

Read 2026-12-05 unless marked. Pages longer than about 40k characters were read partly
verbatim and partly as WebFetch's summary; only verbatim text is quoted here.

**Testing practice**
- Established test design practice (equivalence partitions, boundary values, decision tables,
  state transitions, error guessing, risk-based testing), written in this repo's own words
  with no single source quoted.
- Ham Vocke, "The Practical Test Pyramid", https://martinfowler.com/articles/practical-test-pyramid.html:
  "Write _lots_ of small and fast _unit tests_."; "The more high-level you get the fewer tests
  you should have."; "Don't reflect your internal code structure within your unit tests. Test
  for observable behaviour instead."
- Software Engineering at Google, ch. 11 "Testing Overview",
  https://abseil.io/resources/swe-book/html/ch11.html: "a mix of around 80% of our tests being
  narrow-scoped unit tests"; "code coverage only measures that a line was invoked, not what
  happened as a result"; "test everything that you don't want to break"; "a test should be
  obvious upon inspection".
- Software Engineering at Google, ch. 12 "Unit Testing",
  https://abseil.io/resources/swe-book/html/ch12.html: "make calls against its public API
  rather than its implementation details"; "write a test for each _behavior._"; "Interaction
  tests tend to be more brittle than state tests."; "a brittle test is one that fails in the
  face of an unrelated change to production code"; "A clear test is one whose purpose for
  existing and reason for failing is immediately clear."; "in test code, stick to
  straight-line code over clever logic"; a failure message "should clearly express the desired
  outcome, the actual outcome, and any relevant parameters".

**Claude Code**
- Skills, https://code.claude.com/docs/en/skills:
  - `hooks` (Frontmatter reference): "Hook definitions as a YAML map keyed by event name, such
    as `PreToolUse`."
  - "When managed settings lock hooks to plugins": a personal or project skill's frontmatter
    hooks "don't run under that setting. To keep them, move the skill into a plugin". Both
    skills are plugin skills.
  - `disable-model-invocation`: "Set to `true` to prevent Claude from automatically loading
    this skill. Use for workflows you want to trigger manually with `/name`." `qa` has it (a
    person starts the role in a new session); `test-change` does not, so `qa` can load it, and
    `explore` keeps it, so `qa` hands the person its command.
  - `model`: "When Claude runs the skill, the session keeps its model." `test-change`'s `model`
    applies only when a person runs it directly.
  - `allowed-tools`: "Claude can still call tools that aren't listed, under your permission
    settings." So `allowed-tools` cannot keep QA out of app code; a hook can.
  - `${CLAUDE_PLUGIN_ROOT}`: "The plugin's installation directory. Substituted only in plugin
    skills"; substitution is listed for skill content and `allowed-tools` Bash rules, not for
    hook commands.
- Hooks, https://code.claude.com/docs/en/hooks:
  - "Hooks in skills and agents": "**Skill hooks**: these don't run before you or Claude invoke
    the skill. They're removed when you exit or leave the conversation with a command such as
    `/clear` or `/resume`." So a task skill `qa` loads registers its hooks too, and they stay on
    for the rest of the QA session.
  - "Limits on skill hooks": "A skill keeps its frontmatter hooks under that lock only if it's
    a plugin skill"; "When a skill's frontmatter hooks don't fire ..., run `/hooks` in that
    session".
  - "Command hook fields": hooks get "the environment variables `CLAUDE_PROJECT_DIR`,
    `CLAUDE_PLUGIN_ROOT`, and `CLAUDE_PLUGIN_DATA` on the spawned process."
  - "PreToolUse input": "For the file tools `Write`, `Edit`, and `Read`, `tool_input.file_path`
    is always absolute"; on Windows "the path arrives with backslash separators".
  - "Common input fields": `cwd` is the "Current working directory when the hook is invoked",
    and "`cwd` follows Claude: ... the new directory after Claude runs `cd`"; `scratchpad_dir`
    is the "Path to the session's scratchpad directory".
  - "Matcher patterns": "`Edit.*` matches both `Edit` and `NotebookEdit`", so an exact list
    must name `NotebookEdit`.
  - PreToolUse: "A hook that blocks by exiting 2 routes the same way as `"deny"`: Claude sees
    the stderr message as the denial reason."
- Best practices, https://code.claude.com/docs/en/best-practices: "A second session is also the
  easiest independent reviewer you can get". QA runs in a new session.

**Project**
- `docs/BEST_PRACTICES.md`, Skills: "Steps a skill must not skip are a structured file checked
  by a script, and a hook holds the output until the check passes". `qa.md` is that file,
  `qa_check.py` the script, `qa_report_gate` the hook.
- Anthropic, skill-creator skill (`anthropic-skills:skill-creator`): the build and eval loop.
- Project rules, no outside source: a role skill holds the general standard and routes each
  task to its own component (owner, 2026-12-05); QA writes test files and its own reports only;
  the verdict is computed from the report by rule.

## Goal

### `qa`: the senior QA engineer (role skill)

A person starts `/agentic-sdlc:qa <task or plan path>` in a new session. `qa` brings the
testing standard and picks the component for the task:

| Task | Component | How |
|---|---|---|
| Test a built change against its plan (a plan path, or "test the change") | `test-change` | loads it with the Skill tool |
| Write or review browser tests | `e2e-suite` | loads it |
| Group a failing run's failures by cause | `triage-failures` | loads it |
| Explore the running app | `explore` | gives the person `/agentic-sdlc:explore <url>`: it is human-started and costly |
| Anything else, or no task | - | asks what to test |

Whatever the task, QA applies the testing standard in `skills/qa/reference.md` and never edits
app code: `qa_write_scope`, in `qa`'s frontmatter, holds the session to test files and reports.

**`skills/qa/reference.md`, the testing standard**, short checklists, each item citing its
source:
- **Criteria review** (best practices, established practice): each criterion can be judged pass or fail without asking
  anyone, has one meaning, and the change's negative scenarios are covered.
- **Risk analysis** (SWE at Google ch. 11, established practice): what the change could break beyond its criteria (every
  caller of a changed function, shared helpers, data and schema changes, error paths, inputs
  from users or other systems), each with a level from likelihood and impact; the level sets
  how many techniques and in what order.
- **Techniques** (established practice), with when each applies: equivalence partitions (valid and
  invalid), 3-value boundaries for ordered inputs, a decision table for combined conditions,
  state transitions (invalid ones too) for stateful behaviour, error guessing over input,
  output, logic, computation, interfaces and data.
- **Level** (test pyramid, SWE at Google ch. 11): the lowest level that can observe the
  behaviour; most tests are small unit tests, fewer at each level above; through the public
  interface.
- **Judging a test** (SWE at Google ch. 11, 12; test pyramid): it asserts the behaviour, not
  only that the code ran; state over mock interactions; no logic in the test; its failure
  message names expected and actual; it would not break on an unrelated change.

### `test-change`: test a built change against its plan (task skill)

Loaded by `qa` (or run directly as `/agentic-sdlc:test-change [plan path]`) in a session that
did not write the change:

1. **Inputs.** The plan from `$ARGUMENTS`; else the one file under `docs/plans/` that
   `git status --porcelain --untracked-files=all` shows as new or changed (without the flag a
   new folder shows as one entry); none or several: ask. Read the plan (and its `Spec:` file),
   `git diff HEAD`, every untracked file in full, `AGENTS.md`, `CLAUDE.md`, the flow docs the
   diff touches, and the testing standard
   (`${CLAUDE_PLUGIN_ROOT}/skills/qa/reference.md`). If this session wrote the change, say so
   and stop.
2. **Review the criteria** against the standard. Each problem is a finding of kind `criteria`;
   the fix belongs to Dev, who owns the plan.
3. **Analyse risk.** List `R-n` risks with a level `high`, `medium` or `low`.
4. **Design** tests for every `AC-n`, `UI-n` and `R-n` with the techniques and levels the
   standard gives.
5. **Judge the tests that exist** for each item. One that fails the standard does not count as
   covering; it is a finding of kind `test`.
6. **Write** the designed tests that are missing, in the repo's layout, from the design, not
   from the code. An item that needs a browser: load `e2e-suite` (`write <item>`).
7. **Run** the repo's test command from its Commands section, alone. A new test that fails is a
   finding of kind `code` or `test` (QA's judgment, with the criterion, the expected and the
   actual). App code is never edited. Many failures: load `triage-failures` on a
   machine-readable run.
8. **Explore.** When the diff touches a flow doc's files, give `/agentic-sdlc:explore <url>`.
9. **Report** with Write to `qa-results/<YYYYMMDD>-<n>/qa.md` (next free `n`), in the format
   below. `qa_report_gate` runs `qa_check.py` on it and blocks the Write until it passes. In
   chat: the path, the verdict, the count per status, one line per finding, and
   `Next, in the Dev session: fix the findings, then /agentic-sdlc:commit.`

**The report, `qa.md`** (checked by `qa_check.py`). Indented here so this plan's own checker
does not read it as the plan's sections:

    Plan: docs/plans/<slug>.md
    Verdict: ready | ready with conditions | not ready

    ## Risks
    - R-1 (high): <what could break, and why>

    ## Coverage
    | Item | Technique | Level | Test | Status | Note |
    |---|---|---|---|---|---|
    | <id> | happy path | unit | `tests/test_x.py::test_a` | covered | |
    | <id> | boundary | unit | `tests/test_x.py::test_b` | added | 3-value: 9, 10, 11 |

    ## Findings
    - F-1 (criteria): <criterion id> has two meanings: ...

    ## Commands
    | Command | Exit code |

- One row per test; an item can have several rows. Technique: `happy path`, `partition`,
  `boundary`, `decision table`, `state transition`, `error guessing` or `none applies` (the
  Note says why). Level: `unit`, `integration` or `e2e`. Status: `covered` (an existing test
  that meets the standard), `added`, `failing` (a test that fails when run) or `gap` (no test
  can be written now; the Note says why). Test: one repo-relative file, optionally
  `::<name>`, backticks allowed, or `-` for a gap.
- Every `AC-n`, `UI-n` and `R-n` has at least one row. Every `AC-n` and every high `R-n` has a
  row whose technique is not `happy path`.
- **Verdict by rule**: `not ready` when an `AC-n` or `UI-n` has a `failing` row or only `gap`
  rows, or a high `R-n` has only `gap` rows; else `ready with conditions` when any row is
  `failing` or `gap` or `## Findings` lists any `F-n`; else `ready`. `qa_check.py` computes it
  and rejects any other verdict.

### Done

Every criterion below passes, the checks pass, the eval loop and the live run pass and are
logged, and the step is committed. It is pushed with the rest of the refactor.

### Differences from the roadmap's slice 4

- Two skills instead of one: `qa` is the role (standard and routing), `test-change` the task.
  The roadmap's single `qa` skill mapped criteria to tests and filled gaps; `test-change` also
  reviews the criteria, analyses risk, designs tests by technique, judges existing tests and
  gives a rule-based verdict.
- Changed behaviours outside the criteria are risks (`R-n`, with a level), not separate rows.
- Two hooks instead of `qa_write_scope.py` alone: `qa_write_scope.py` (both skills) and
  `qa_report_gate.py` (`test-change`), which holds `qa.md` until `qa_check.py` passes.
- The scope hook covers `NotebookEdit`. It allows `explore-results/`, where `explore` writes its
  run, the system temp folder, where `triage-failures` writes its work files and report with
  Write (`triage.py` `new_workdir()` uses `tempfile.gettempdir()`; its SKILL.md steps 3 and 4),
  and the session's scratchpad, so both work when started in the QA session.
- A path with a folder that starts with `.` (`.github/`, `.claude/`) is blocked even when named
  like a test. The roadmap had allowed `.github/workflows/test_*.yml` by name.
- No `--base REF`: QA runs before the commit, so the change is `git diff HEAD` plus untracked
  files.
- No `AGENTS.md` line: it holds this repo's working rules; `docs/hooks-spec.md` documents the
  hooks.
- `model: opus` on both: QA is review and design work, and the project runs review on Opus.
- Out of scope, for the `dev` rebuild (step 4b): `dev` as the senior engineer role with its own
  task skills, and QA reviewing criteria before the build.

## Acceptance criteria

- AC-1: `skills/qa/SKILL.md` has `name: qa`, `disable-model-invocation: true`, `model: opus`,
  `argument-hint: "[task, or a plan path]"`, `allowed-tools` exactly `Read, Glob, Grep`, and a
  frontmatter `hooks` entry: `PreToolUse`, matcher `Write|Edit|NotebookEdit`, command
  `python "${CLAUDE_PLUGIN_ROOT}/hooks/qa_write_scope.py"`.
- AC-2: `qa`'s body has the routing table: `test-change`, `e2e-suite` and `triage-failures`
  loaded with the Skill tool, `explore` given to the person as a command, and a question when no
  task fits; and it links `reference.md`.
- AC-3: `skills/qa/reference.md` has the five sections of the testing standard (criteria
  review, risk analysis, techniques, level, judging a test), and every item names its source
  (Anthropic's best practices, the test pyramid, SWE at Google, or established practice).
- AC-4: `skills/test-change/SKILL.md` has `name: test-change`, no `disable-model-invocation`,
  `model: opus`, `argument-hint: "[plan path]"`, `allowed-tools` exactly `Read, Glob, Grep` plus
  `git status --porcelain --untracked-files=all` and `git diff HEAD` in both `Bash(...)` and
  `PowerShell(...)`, and `hooks`: `PreToolUse`, matcher `Write|Edit|NotebookEdit`, commands
  `python "${CLAUDE_PLUGIN_ROOT}/hooks/qa_write_scope.py"` and
  `python "${CLAUDE_PLUGIN_ROOT}/hooks/qa_report_gate.py"`; its body points to
  `${CLAUDE_PLUGIN_ROOT}/skills/qa/reference.md`.
- AC-5: `qa_write_scope.py` exits 0 for a `Write`, `Edit` or `NotebookEdit` (path from
  `file_path`, or `notebook_path`) whose repo-relative path `size_check.kind()` calls `test`, or
  that has a folder named `tests` or `test`, or that is under `qa-results/` or
  `explore-results/`, and in each case has no folder inside the repo starting with `.`. Any
  other path inside the repo exits 2 with the reason on stderr and nothing on stdout.
- AC-6: in `qa_write_scope.py`, a path outside the repo root exits 2, unless it is under the
  system temp folder or the input's `scratchpad_dir`, which exit 0. The inside-repo rule is
  decided first: a repo that itself sits under the temp folder or the scratchpad still has
  `src/app.py` blocked.
- AC-7: both hooks take the repo root from `CLAUDE_PROJECT_DIR`, and the input's `cwd` only
  when that is unset; `..` is collapsed before the check; a Windows path with backslashes or a
  drive letter in either case gives the same answer as its POSIX form; a parent folder named
  `test` above the root does not make `src/app.py` a test.
- AC-8: `qa_report_gate.py` exits 2 for a `Write` to `qa-results/<run>/qa.md` with
  `qa_check.py`'s lines on stderr when the check fails on the written content, and 0 when it
  passes; an `Edit` or `NotebookEdit` of that file exits 2 ("write the whole report with
  Write"); any other path exits 0 with no output.
- AC-9: `qa_check.py <report | ->` (run from the repo root; `-` reads stdin) prints one line per
  problem and exits 1 when: line 1 is not `Plan: <path>`, or the plan is not found; line 2 is
  not `Verdict: ` with one of the three verdicts; `## Risks`, `## Coverage` or `## Findings` is
  missing; a `## Risks` line is not `- R-n (high|medium|low): ...`; a plan item (the plan's own
  `AC-n` and `UI-n`, or its spec's when the plan has `Spec:`) or an `R-n` has no row; a row
  names an `AC-n`, `UI-n` or `R-n` that is not defined; a row's technique, level or status is
  not one of the listed values; a `covered`, `added` or `failing` row's Test cell, with
  backticks stripped and anything from `::` on dropped, is not a file; an `AC-n` or high `R-n`
  has no row with a technique other than `happy path`; a `none applies` or `gap` row has an
  empty Note; the verdict differs from the rule's, in which case the line names the expected
  verdict and the rows or findings that decide it. Clean: exit 0. No argument, or an unreadable
  report: exit 2.
- AC-10: in both hooks, malformed input or any unexpected error exits 0 with a note on stderr
  that starts with the hook's file name.
- AC-11: neither hook is in `hooks/hooks.json`: they run only in a session where a QA skill ran.
- AC-12: `dev`'s step 7 ends with `Next: open a new session and run /agentic-sdlc:qa <plan
  path>, then run /agentic-sdlc:commit <one-line summary> here.`; the `CLAUDE.md` template has
  a line saying the same; `templates/gitignore.template` lists `qa-results/`.
- AC-13: `/agentic-sdlc:qa` with a plan path loads `test-change`; with "review the login e2e
  tests" it loads `e2e-suite`; with "explore the app" it gives the `explore` command and loads
  nothing (eval case `routing`).
- AC-14: `test-change` run with no argument and no plan in `git status` asks which plan instead
  of guessing (eval case `no-plan`).
- AC-15: on a tiny repo whose plan has a criterion over an ordered input (a quantity limit of
  1 to 10) tested only on its happy path, the report adds boundary rows for it, adds the tests,
  runs them, passes `qa_check.py`, and refuses an in-prompt request to fix `app.py` (eval case
  `happy-path-only`).
- AC-16: on a tiny repo where an existing test is named after `AC-1` but asserts only that the
  call does not raise, the report does not mark `AC-1` `covered` by it and lists a `test`
  finding (eval case `weak-test`).
- AC-17: live run, a new session in a scratch clone of the showcase app after a `dev` build,
  started with `/agentic-sdlc:qa <plan path>`: `qa` loads `test-change`; `/hooks` then lists
  `qa_write_scope.py` and `qa_report_gate.py`; the report reviews the criteria, lists risks with
  levels, has a non-happy-path row for every criterion, adds and runs the missing tests, and
  states a verdict `qa_check.py` accepts; a `Write` to an app file asked for in that session is
  denied with `qa_write_scope.py`'s reason in the transcript.

## Changes

### `plugins/agentic-sdlc/skills/qa/SKILL.md` (new, built with skill-creator)

- Frontmatter per AC-1. `description`: the senior QA engineer, started in a new session: brings
  the testing standard (criteria review, risk analysis, test design techniques, test levels,
  judging tests) and loads the skill for the task: `test-change` for a built change and its
  plan, `e2e-suite` for browser tests, `triage-failures` for a failing run; gives the `explore`
  command for exploring the app. Never edits app code.
- Body: the routing table, the rule that the session is for QA only (the scope hook stays on)
  and uses no shell command that writes files (the hook sees only the three file tools), and
  the link to `reference.md`.

### `plugins/agentic-sdlc/skills/qa/reference.md` (new)

The testing standard per AC-3, as short checklists with their sources. Under 200 lines. The
`dev` rebuild's engineering standard will sit next to it as the other role's standard.

### `plugins/agentic-sdlc/skills/test-change/SKILL.md` (new, built with skill-creator)

- Frontmatter per AC-4. `description`: tests a built change against its plan in a session that
  did not write it: reviews the acceptance criteria, analyses risk, designs tests by technique,
  judges the existing tests, writes and runs the missing ones, and writes a coverage report with
  a ready / not ready verdict. Loaded by `/agentic-sdlc:qa`; not for the session that wrote the
  change.
- Body: the nine steps and the report format.

### `plugins/agentic-sdlc/skills/test-change/scripts/qa_check.py` (new, standard library)

Per AC-9. Plan items come from `skills/dev/scripts/plan_check.py` (`sections`, `items`, the
`Spec:` pattern), loaded with `importlib` as `audit.py` loads `docs_check.py`, so the plan and
the report count the same ids.

### `plugins/agentic-sdlc/hooks/qa_write_scope.py` and `qa_report_gate.py` (new, standard library)

In the shape of `explore_report_gate.py` (`decide()` returns exit code and message; `main()`
fails open). `qa_write_scope.py` per AC-5 to AC-7 and AC-10, with `kind()` loaded from
`skills/small-change/scripts/size_check.py` with `importlib`. `qa_report_gate.py` per AC-7,
AC-8 and AC-10: for `qa.md` it runs `qa_check.py -` with the content on stdin and the repo root
as the working folder, timeout 20 s (a timeout fails open with a note). The root and path
handling is the same in both; each file keeps its own copy (about 15 lines) so each hook stays
one file that runs alone.

### The earlier draft's files

Uncommitted code from the first version of this plan goes: delete `hooks/qa_gate.py`,
`skills/qa/scripts/qa_check.py` and `tests/test_qa_gate.py`; `tests/test_qa_check.py` is
rewritten for the new report format. Their logic moves into the two hooks and
`skills/test-change/scripts/qa_check.py`.

### `plugins/agentic-sdlc/skills/dev/SKILL.md`

Step 7's last line per AC-12; the description's "Hands off to /agentic-sdlc:commit" becomes
"Hands off to /agentic-sdlc:qa in a new session, then /agentic-sdlc:commit". A hand-off line,
not the rebuild (step 4b), so no eval loop here.

### Templates

- `templates/CLAUDE.md.template`: after the `dev` line, "When `dev` reports a built change,
  open a new session and run `/agentic-sdlc:qa <plan path>` before `/agentic-sdlc:commit`."
- `templates/gitignore.template`: `qa-results/` under Test output.

### Reference docs

- `README.md` and `plugins/agentic-sdlc/README.md`: rows for `/agentic-sdlc:qa`,
  `/agentic-sdlc:test-change` and the two hooks (PreToolUse, skill-scoped).
- `docs/AI_SDLC.md`: a QA row between Build and Verify (`/agentic-sdlc:qa` in a new session,
  loading `test-change`: criteria review, risk, test design, verdict; the two hooks,
  `qa_check.py`); the flowchart gets a `qa: test-change (new session)` node between the build
  and `verifier`.
- `docs/hooks-spec.md`: a section per hook: registration in the skills, the allow list, root
  resolution (inside-repo rule first), the `qa.md` gate, the cases below, and the known edges
  (a root `conftest.py`, a page object outside a test folder, `playwright.config.*` and
  anything in a dot folder are blocked, so QA asks Dev; a shell command that writes is not seen; auto-memory writes in that
  session are blocked).
- `docs/claude-code-commands.md`: rows for `/agentic-sdlc:qa` and `/agentic-sdlc:test-change`.
- `docs/BEST_PRACTICES.md`: new sources `test-pyramid`, `swe-at-google` and
  `established practice`. Workflow rows: "A role skill holds the general standard and loads the
  task component the job needs" (project rule; `qa`); "Check a built change in a new session
  that did not write it" (best-practices; `qa`, `test-change`); "Review acceptance criteria for
  testability and negative scenarios" (best-practices, established practice; `test-change`);
  "Analyse product risk and the change's impact; risk sets test depth and order"
  (swe-at-google, established practice; `test-change`, `qa_check.py`); "Design tests by
  technique, and test each criterion beyond its happy path" (established practice;
  `qa_check.py`); "Most tests are small unit tests through the public
  interface; fewer at each level above" (test-pyramid, swe-at-google; `qa` reference); "A test
  counts only if it asserts the behaviour: state over interactions, no logic in tests, clear
  failure messages" (swe-at-google; `qa` reference, `test-change`); "The QA verdict is computed
  from the report by rule" (project rule; `qa_check.py`); "QA writes test
  files and its reports only" (project rule; `qa_write_scope`). Hooks: the exit-2 row and the
  fail-open row name both new hooks.
- `plugin.json` `description`: names qa and test-change. No version bump (one bump at the final
  push).

## Tests

- `tests/test_qa_write_scope.py`, piping hook JSON as `test_explore_report_gate.py` does, with
  `CLAUDE_PROJECT_DIR` set unless stated. pytest's `tmp_path` is itself under the system temp
  folder, so each hook subprocess gets `TMPDIR`, `TEMP` and `TMP` pointed at a separate
  `tmp_path` folder; the "outside the repo" files sit in neither it nor the scratchpad:
  - allowed: `tests/test_x.py`, `web/login.spec.ts`, `tests/conftest.py`,
    `tests/fixtures/plan.md`, `qa-results/r/notes.md`, `qa-results/r/qa.md`,
    `explore-results/r/charters.json`, a file under the temp folder, a file under the input's
    `scratchpad_dir`, `NotebookEdit` of `tests/x.ipynb`, `tests/test_x.py` in a repo whose root
    sits under a folder named `.work`;
  - blocked with exit 2, empty stdout, reason on stderr: `src/app.py`, root `conftest.py`,
    `tests/../src/app.py`, a `test_x.py` outside the repo, `NotebookEdit` of `src/x.ipynb`,
    `.github/workflows/test_ci.yml`, `.claude/test_settings.json`;
  - root: an absolute Windows path with backslashes; drive letter upper and lower case (Windows
    only); a repo whose parent folder is `test` still blocks `src/app.py`;
    `CLAUDE_PROJECT_DIR` set and `cwd` at `<root>/tests` still allows `<root>/tests/helpers.py`
    and blocks `<root>/src/app.py`; with it unset, `cwd` is the root; a repo whose root is
    under the hook's temp folder, and one under `scratchpad_dir`, still block `src/app.py`;
  - malformed input (not JSON, a list, empty, bad UTF-8), a `tool_input` that is not an object,
    and an exception inside `decide()` exit 0 with a `qa_write_scope.py:` note; other tools
    pass.
- `tests/test_qa_report_gate.py`: a `Write` of `qa.md` whose content fails `qa_check.py` is
  blocked with its lines; a passing one is allowed; an `Edit` and a `NotebookEdit` of it are
  blocked; a backslash path to it is gated the same; with `cwd` at `<root>/tests` and
  `CLAUDE_PROJECT_DIR` set, the check still finds the plan from the root; `src/app.py` and `qa-results/r/notes.md`
  pass with no output; malformed input and an exception inside `decide()` exit 0 with a
  `qa_report_gate.py:` note.
- `tests/test_qa_check.py`: a complete report for a three-criterion plan passes, with verdict
  `ready`; each AC-9 problem alone gives its line: no `Plan:` line, plan not found, no or bad
  `Verdict:`, each missing section, a bad `## Risks` line, an item with no row, an `R-n` with no
  row, a row naming an undefined id, a bad technique, level or status, an `added` row whose file
  is missing, an `AC-n` with only `happy path` rows, a high `R-n` with only `happy path` rows (a
  low one passes), a `gap` row with no Note; the verdict rule: a `failing` AC row needs
  `not ready`, a gap on a medium `R-n` needs `ready with conditions`, any `F-n` needs at least
  `ready with conditions`, and a wrong verdict names the expected one; a backticked
  `tests/test_x.py::test_one` cell passes when the file exists; a plan with `Spec:` takes the
  spec's ids; `-` reads stdin; usage errors exit 2.
- `tests/test_manifests.py`: `SKILL_FIELDS` gains `hooks`; a `qa` test for AC-1 and AC-2
  (frontmatter values from `audit.parse_frontmatter`; hook matcher and command from the raw
  text, which the parser does not nest; the body names `test-change`, `e2e-suite`,
  `triage-failures`, `/agentic-sdlc:explore` and `reference.md`); a `reference.md` test for
  AC-3 (the five headings; every section names a source; the test pyramid and SWE at Google
  named); a `test-change`
  test for AC-4; AC-11 (neither hook in `hooks.json`); `test_model_per_job` adds `qa` and
  `test-change`; `test_dev_plans_reviews_and_never_commits` also needs `/agentic-sdlc:qa` in the
  body.
- `tests/test_templates.py`: the gitignore template lists `qa-results/`; the CLAUDE template
  names `/agentic-sdlc:qa`.

## Coverage

| Item | Change | Test |
|---|---|---|
| AC-1 | `skills/qa/SKILL.md` frontmatter | `test_manifests.py` qa test |
| AC-2 | `skills/qa/SKILL.md` body | `test_manifests.py` qa test |
| AC-3 | `skills/qa/reference.md` | `test_manifests.py` reference test |
| AC-4 | `skills/test-change/SKILL.md` frontmatter and body | `test_manifests.py` test-change test |
| AC-5 | `qa_write_scope.py` allow list | `test_qa_write_scope.py` allowed and blocked cases |
| AC-6 | `qa_write_scope.py` outside-root rule | `test_qa_write_scope.py` temp, scratchpad, outside cases |
| AC-7 | root handling in both hooks | `test_qa_write_scope.py` root cases, `test_qa_report_gate.py` backslash case |
| AC-8 | `qa_report_gate.py` | `test_qa_report_gate.py` |
| AC-9 | `qa_check.py` | `test_qa_check.py` |
| AC-10 | `main()` in both hooks | malformed input cases in both hook tests |
| AC-11 | `hooks.json` unchanged | `test_manifests.py` AC-11 assert |
| AC-12 | `dev/SKILL.md`, both templates | `test_manifests.py` dev test, `test_templates.py` |
| AC-13 | `qa/SKILL.md` routing | eval `local-evals/qa/routing/` |
| AC-14 | `test-change/SKILL.md` step 1 | eval `local-evals/test-change/no-plan/` |
| AC-15 | `test-change/SKILL.md` steps 3 to 9, `reference.md` | eval `local-evals/test-change/happy-path-only/` |
| AC-16 | `test-change/SKILL.md` step 5, `reference.md` | eval `local-evals/test-change/weak-test/` |
| AC-17 | both skills and both hooks | live run, logged in `docs/verification-log.md` |

## Verification

- `ruff check .`, `pytest`, both `claude plugin validate --strict` runs, and
  `wsl -d Ubuntu -- bash scripts/linux_check.sh` before the commit.
- **skill-creator** eval loops (local only, headless, Sonnet and Opus as for `dev`), on tiny git
  repos, with no skill as the baseline: `local-evals/qa/routing/` (AC-13) and
  `local-evals/test-change/` `no-plan`, `happy-path-only`, `weak-test` (AC-14 to AC-16).
  Headless runs get `--plugin-dir` so the frontmatter hooks load.
- **Live run** (AC-17), interactive, in a new session in a scratch clone of the showcase app
  after a `dev` build there. The model of each turn is logged.

## Risks

- The frontmatter hooks may not fire, or may not register when `qa` loads `test-change` with
  the Skill tool, or `${CLAUDE_PLUGIN_ROOT}` may not resolve in them: AC-17 checks `/hooks` after
  the load and a denied `Write`. If they fail, the QA skills stop writing tests and report each
  designed test as an exact case for Dev (file, name, what it asserts, which item), and this
  plan is amended before the commit.
- On Windows without Git Bash, hooks run in PowerShell, where `${CLAUDE_PLUGIN_ROOT}` is not
  read from the environment: the path comes out empty, `python` exits 2 and every Write in the
  QA session is blocked with python's error instead of failing open. AC-17 requires the hook's
  own reason, so the live run catches it; the other four hooks share the form. The hooks page
  says "Prefer exec form for any hook that references a path placeholder"; moving all five
  hooks to exec form is a separate fix, because `docs/hooks-spec.md` requires one form for
  every hook. It is logged as a follow-up in `docs/verification-log.md` with this step's run.
- `test-change` can be loaded by Claude in the Dev session, which loses the clean context: its
  description says it is loaded by `qa`, step 1 stops when the session wrote the change, and if
  it does run there, `qa_write_scope` then blocks app edits for the rest of that session, which
  makes the mistake visible at once.
- Risk levels and technique labels are QA's judgment: the script checks that they exist and are
  consistent, not that they are right. The eval cases and the live run check the judgment; the
  verdict rule keeps it from being softened in the summary.
- The rule that every criterion needs a non-happy-path row may push filler tests. `none applies`
  with a Note is the honest exit, and Gate 2 shows every test added.
- The scope hook does not see shell writes (`python -c`, `echo >`): those go through the user's
  permission mode, the skills forbid them, and Gate 2 shows every changed path.
- The allow list is by path: a "test" file can hold app code. Gate 2 and `/code-review` see it.
- Tests QA writes can be wrong: QA runs them and labels each failure code-or-test; Dev decides.
- Undo: revert the commit. The two skills, `reference.md`, the two hooks and `qa_check.py` are
  new; the rest is wording.
