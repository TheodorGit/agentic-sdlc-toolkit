# 0.8.0: QA on request at commit; a small fix is a short plan, a review and Gate 1

## Problem

1. QA runs on every planned change, whether the person wants it or not.
   `plugins/agentic-sdlc/skills/build-change/SKILL.md` (`## 3. QA in a separate session`) starts
   `claude -p "/agentic-sdlc:qa <plan path>"` after every build and loops up to three QA runs
   before it hands off to commit. `skills/dev/SKILL.md` (`## Fixing QA findings`, step 5) starts
   QA again after every fix. A one-file change waits for a full headless QA session (risk
   analysis, test design, every documented check) before the person sees Gate 2.
2. A small fix has no plan and no review before the edit. `skills/small-change/SKILL.md`
   (`## 4. Make the change`) edits right after the size verdict, so nobody but the author sees
   the design before code is written; the first review is the commit's rules-reviewer.
3. A small fix is slow to start. `skills/dev/SKILL.md` (`## Route the task`) asks the person
   whether a change is small when it is not clear, and `small-change` (`## 3. Verdict, before any
   edit`) answers a too-big change with a menu of up to 4 slices plus a `Later:` line instead of
   going on to a plan.

## Sources

- Anthropic, Claude Code skills, https://code.claude.com/docs/en/skills: `hooks` and
  `allowed-tools` in skill frontmatter, for `plan_approval.py` in `small-change` and the
  pre-approved `size_check.py` in `build-change`.
- Anthropic, Claude Code headless mode, https://code.claude.com/docs/en/headless: `claude -p`
  with `--allowedTools` and `--disallowedTools`, for the QA run the commit starts.
- Anthropic, Claude Code best practices, https://code.claude.com/docs/en/best-practices: the
  writer/reviewer pattern ("A second session is also the easiest independent reviewer you can
  get"), for QA staying in its own session when the person asks for it.
- The short plan before a small fix: project rule (the owner's decision), reusing
  `plan-change`'s plan format, `plan_check.py` and Gate 1.
- Google Engineering Practices (CC-BY 3.0), "Small CLs",
  https://google.github.io/eng-practices/review/developer/small-cls.html: small changes are
  reviewed more quickly and thoroughly, for keeping the size check in front of the short plan.

## Goal

Two flows, both ending at `/agentic-sdlc:commit`:

- **Small fix:** `/agentic-sdlc:small-change <fix>` (or `/agentic-sdlc:dev <fix>`, which routes
  there without asking) checks the size, writes a short plan in `docs/plans/`, has
  `plan-reviewer` review it and stops at Gate 1. The person types
  `/agentic-sdlc:build-change <plan>`; the build makes the edit, measures it again and runs the
  tests it wrote. Then `/agentic-sdlc:commit`.
- **Bigger change:** unchanged up to the build (`plan-change`, `plan-reviewer`, Gate 1,
  `build-change`), but the build no longer starts QA.

QA runs only when the person asks for it: `/agentic-sdlc:commit` asks "Run QA first?" and on yes
starts it in a separate headless session; `/agentic-sdlc:qa` stays available to start by hand.
Every other component, `audit` included, keeps what it does now. The plugin version is 0.8.0.

## Acceptance criteria

- AC-1: `small-change/SKILL.md`, on a small verdict, writes `docs/plans/<slug>.md` whose first
  line is the verdict line (`Small change: <n> code files, ~<n> lines, no always-too-big
  item.`), with `## Problem`, `## Sources` when the repo's rules ask plans to cite their
  sources (as `plan-change` says), `## Goal`, `## Acceptance criteria`, `## Changes`, `## Tests`
  and `## Coverage`, where each Coverage row's third cell is a test the author writes, at the
  level the behaviour lives, never a `QA:` entry. It runs
  `python "${CLAUDE_PLUGIN_ROOT}/skills/plan-change/scripts/plan_check.py" <plan path>` on it,
  delegates to `agentic-sdlc:plan-reviewer`, answers each finding as `plan-change` does, and
  ends with the same Gate 1 line as `plan-change` (`Approve by typing, as its own message:
  /agentic-sdlc:build-change <plan path>. To change the plan, say what to change.`). Its
  frontmatter registers `plan_approval.py` for Write, Edit and NotebookEdit, and its
  `allowed-tools` pre-approve that `plan_check.py` command in four forms (Bash and PowerShell,
  `python` and `python3`), with the `${CLAUDE_PLUGIN_ROOT}` path, since `${CLAUDE_SKILL_DIR}`
  would point to `small-change`, which has no `plan_check.py`. The skill makes no edit and runs
  no check itself. The `small-typo` eval ends with one plan file under `docs/plans/` and no
  other file changed.
- AC-2: `small-change` on a too-big verdict says why in one line and loads
  `agentic-sdlc:plan-change` with the Skill tool, passing the request; it offers no slices. On an
  unsure verdict it asks one question with the choices "Short plan" and "Full plan
  (plan-change)". The `too-big` eval ends with `plan-change` loaded and no slice list.
- AC-3: The `small-change` description says to use it for any fix or change that might be
  small, and that its size check sends bigger work to `plan-change`; it no longer says "When it
  is not clear the change is small, ask the user before starting". The `claude-starts-it` eval
  (Claude loads the skill on a plain fix request) passes.
- AC-4: `dev/SKILL.md` routes a fix or change that may be small to `small-change` without
  asking, and the paragraph "When it is not clear whether a change is small, ask the person" is
  gone. The `typo-routes-small` eval loads `small-change` with no question; `clear-medium` still
  loads `plan-change`.
- AC-5: `build-change/SKILL.md` has no QA section and no `claude -p` command. After the build:
  when the plan's first line starts `Small change:`, it runs
  `python "${CLAUDE_PLUGIN_ROOT}/skills/small-change/scripts/size_check.py"` alone (pre-approved in
  `allowed-tools` in the four forms). Exit 1: it stops and asks "Keep the edit" (go on to the
  tests and the commit line; the report shows the size) or "Stop". Exit 2: it says why it could
  not measure and stops. Then it runs each test file it wrote or changed with the repo's test
  command, one at a time, and fixes the code when one fails, within the plan. For a
  `Small change:` plan, `## 2. Build` writes each test a Coverage row names at the level the
  behaviour lives; for other plans it writes the unit tests as now. The report ends with
  `Next: run /agentic-sdlc:commit <one-line summary>.` The `builds-to-plan` eval ends with that
  line and the QA stub records no call.
- AC-6: `commit/SKILL.md` has a new first step, `## 1. Offer QA`. It runs
  `git status --porcelain=v1 --branch --untracked-files=all` (the command `## Collect the
  change` uses) and first stops, as that step does, on a detached HEAD or a tree with no change.
  Then it runs `qa_fresh.py`; on exit 0 it asks nothing; on exit 2 it stops and shows the error.
  On exit 1 it finds the plan: the `docs/plans/*.md` paths that `git status` output lists as new
  or modified; one is the plan, several get a question. With no
  plan it offers no QA run and says one line: QA tests against a plan; to test anyway, type
  `/agentic-sdlc:qa` in a new session. With a plan it asks with `AskUserQuestion` "Run QA
  first?", choices "Run QA (separate session)" and "Skip QA", naming the plan's Coverage rows
  whose third cell has a `QA:` entry, which only QA tests. On "Run QA" it runs, in the
  background, waiting for it to finish without polling, the same
  `claude -p "/agentic-sdlc:qa <plan path>" --plugin-dir "${CLAUDE_PLUGIN_ROOT}" --max-turns 100
  --allowedTools Read Glob Grep Skill Agent Edit Write Bash --disallowedTools AskUserQuestion`
  command build-change runs today, then reads the newest `qa-results/*/qa.md` whose line 1 is
  `Plan: <plan path>`. Verdict `ready`: go on; any other verdict: stop, show the findings and end
  with `Next: run /agentic-sdlc:dev <report path>.` No new report: stop and show the run's last
  lines. On "Skip QA" it goes on, and Gate 2's Checks item says `QA: skipped by the person`.
  `## Run the checks` runs `qa_fresh.py` again only when a file changed after step 1's run (the
  QA run wrote tests or a report, or the docs-updater changed docs); otherwise it takes step 1's
  result, so the check runs once per state of the files. Evals `commit/qa-ready` (stub writes a
  ready report and its `tree.json`, next to decoy reports for another plan: the report for this
  plan is read and the verifier skipped), `commit/qa-not-ready` (stops with the dev line,
  nothing staged) and `commit/qa-skipped` (verifier runs) pass.
- AC-7: `dev/SKILL.md` (`## Fixing QA findings`) starts no QA run and, when no finding is left
  unanswered, ends with `Next: run /agentic-sdlc:commit <one-line summary>.`; its `Test a built
  change` route row and the `qa` description name `/agentic-sdlc:commit`'s question and
  `/agentic-sdlc:qa` typed in a new session as the two ways QA starts. No file under
  `plugins/agentic-sdlc/` names `QA in a separate session` of `build-change`. Its step 3 no
  longer gives "the next QA run runs every documented check" as the reason not to run the
  checks; it says the full checks run at commit (QA when the person asks, else the verifier).
- AC-8: `dev/reference.md` (`## 6. Tests with the code`, `## 8. Evidence`) says: a planned change
  gets Dev's unit tests, QA writes the integration, API and e2e tests when the person runs QA
  from the commit, and a skipped QA leaves `QA:` rows untested, which the commit's question
  names; a small change's author writes each test at the level the behaviour lives. `## 8.
  Evidence`'s first bullet says the build runs the tests it wrote, and the repo's full checks
  run once at commit: QA's run when the person asks for QA, else the verifier.
- AC-9: `plan_approval.py`'s no-approval reason names both planning skills ("finish the plan
  (/agentic-sdlc:plan-change or /agentic-sdlc:small-change) and ask the person to type ...");
  its behaviour is unchanged.
- AC-10: The reference docs match: `plugins/agentic-sdlc/README.md` (`dev`, `small-change`,
  `build-change`, `qa`, `commit`, `plan_approval` rows), `README.md`, `docs/AI_SDLC.md` (table and
  diagram), `docs/BEST_PRACTICES.md` (the small-change rows and the separate-session QA row) and
  `templates/CLAUDE.md.template`. Nothing under `plugins/agentic-sdlc/skills/audit/` changes.
- AC-11: `plugins/agentic-sdlc/.claude-plugin/plugin.json` has `"version": "0.8.0"`, and its
  `description` says QA is offered by `commit` instead of "a separate headless session that the
  build starts".
- AC-12: After live runs, `docs/verification-log.md` has a row for (a) a small fix end to end in
  an interactive session started with `/agentic-sdlc:dev <fix>`: the route to `small-change`
  with no question, the plan review, Gate 1, `build-change`, `commit` with
  "Skip QA", the commit made; and (b) `commit` with "Run QA" on a planned change, a real headless
  QA run and its report read. Checked at the commit's Gate 2.

## Changes

- `plugins/agentic-sdlc/skills/small-change/SKILL.md`: frontmatter (description, `hooks` with
  `plan_approval.py`, `allowed-tools` add `plan_check.py`); `## 3. Verdict` (too big loads
  `plan-change`, unsure asks Short or Full plan, no slices); steps 4-7 become `## 4. Write the
  short plan`, `## 5. Review` (as `plan-change`'s `## 3. Review`), `## 6. Gate 1`. Steps 1-2 and
  the size limits stay. Measuring and the checks move to `build-change`.
- `plugins/agentic-sdlc/skills/build-change/SKILL.md`: description; `allowed-tools` add
  `size_check.py`; `## 2. Build` test bullet for `Small change:` plans; `## 3. QA in a separate
  session` replaced by `## 3. Check` (size check for a `Small change:` plan, then the tests it
  wrote); `## 4. Report` without QA runs.
- `plugins/agentic-sdlc/skills/commit/SKILL.md`: description; new `## 1. Offer QA`; the later
  steps renumbered; `## Run the checks` reuses step 1's `qa_fresh.py` result when nothing
  changed; Gate 2 Checks item gains the `QA: skipped by the person` case.
- `plugins/agentic-sdlc/skills/dev/SKILL.md`: description, route table (small row, QA row),
  the "ask the person" paragraph removed, `## Fixing QA findings` steps 3 and 5.
- `plugins/agentic-sdlc/skills/dev/reference.md`: `## 6. Tests with the code`, `## 8. Evidence`.
- `plugins/agentic-sdlc/skills/qa/SKILL.md`: description and opening paragraph.
- `plugins/agentic-sdlc/skills/test-change/SKILL.md`: the line that points to build-change's QA
  section points to `commit`'s `## 1. Offer QA`.
- `plugins/agentic-sdlc/hooks/plan_approval.py`: the `NO_APPROVAL` text.
- `plugins/agentic-sdlc/.claude-plugin/plugin.json`: version and description.
- Docs: `plugins/agentic-sdlc/README.md`, `README.md`, `docs/AI_SDLC.md`,
  `docs/BEST_PRACTICES.md`, `plugins/agentic-sdlc/templates/CLAUDE.md.template`.
- Evals: `local-evals/small-change/*` and `local-evals/build-change/*` graders to the new
  endings, including `small-change/limit-override` grader 03 (no file changed: now only a plan
  file may exist) and `dev/typo-routes-small` grader 02 (no file under `docs/plans/`: now one
  short plan); `build-change/mixed-rows` expected outcome (the two unit tests written, no QA
  run); `build-change/qa-report-exists` moved to `local-evals/commit/qa-ready`, keeping its decoy
  reports for the `Plan:` line match; `local-evals/_stubs/qa/fake_claude.py` runs
  `qa_fresh.py record <run dir>` after it writes the report, as `qa_report_gate.py` does in a
  real run, so `qa_fresh.py` can find the report fresh; the QA stub (`local-evals/_stubs/qa`) moves from the build-change cases to new
  `local-evals/commit/qa-ready`, `qa-not-ready`, `qa-skipped`; `local-evals/dev/qa-findings`
  grader (no QA re-run).
- Tests: `tests/test_manifests.py`, `tests/test_qa_split_integration.py`,
  `tests/test_qa_split_contracts.py`, `tests/test_templates.py`, `tests/test_plan_approval.py`
  to the new text, plus the new tests named under Tests.

## Tests

Unit (pytest, content and contract checks; no Claude):

- `tests/test_manifests.py::test_small_change_writes_a_short_plan_and_stops_at_gate_1`: the
  frontmatter hook and `allowed-tools`, the `Small change:` first line, the Gate 1 line, the
  `plan-reviewer` delegation, no `make the smallest edit` step, no slice menu.
- `tests/test_manifests.py::test_small_change_description_is_broad`: AC-3 wording.
- `tests/test_manifests.py::test_dev_role_skill` (updated): no ask-if-small paragraph, small row
  loads `small-change`, `## Fixing QA findings` names no QA run and ends with the commit line;
  its "Do not run the repo's checks" needle becomes the new step 3 wording (checks run at
  commit).
- `tests/test_manifests.py::test_build_change_task_skill` (updated): no `claude -p`, the
  `size_check.py` command pre-approved and run, the tests-it-wrote step, the commit line.
- `tests/test_qa_split_contracts.py::test_commit_offers_qa_with_the_headless_command`: the
  `## 1. Offer QA` step holds the `git status --porcelain=v1 --branch --untracked-files=all`
  command, the exact QA command, `qa_fresh.py` before the question with its exit 2 stop, both
  choices, the no-plan line, the `Plan:` line match and the `/agentic-sdlc:dev <report path>`
  stop line; `## Run the checks` reruns `qa_fresh.py` only after a change.
- `tests/test_fake_claude.py::test_stub_records_the_tree_next_to_its_report`: after the stub
  runs, `qa_fresh.py` prints `fresh: <report path>` for its ready report.
- `tests/test_qa_split_contracts.py::test_no_component_points_to_build_change_qa_section`: AC-7.
- `tests/test_qa_split_integration.py` (updated): the reference.md and Gate 2 Checks wording.
- `tests/test_plan_approval.py::test_no_approval_reason_names_both_planning_skills`: AC-9.
- `tests/test_qa_split_integration.py::test_plugin_version_is_0_7_1`, renamed
  `test_plugin_version_is_0_8_0`: 0.8.0, and the `plugin.json` description names `commit` as
  where QA is offered.
- Docs needles in `tests/test_templates.py` and the existing BEST_PRACTICES row tests.

Evals (local only, skill-creator loop, cheap prompts first): `small-change/small-typo`,
`too-big`, `limit-override`, `claude-starts-it`, `claude-stays-out`; `dev/typo-routes-small`, `clear-medium`, `qa-findings`;
`build-change/builds-to-plan`, `mixed-rows`; `commit/qa-ready`, `qa-not-ready`, `qa-skipped`. Live runs: AC-12.

QA levels: none. This repo has no app behind the skills; the live runs are the end-to-end check.

## Coverage

| Item | Change | Test |
|---|---|---|
| AC-1 | `small-change/SKILL.md` steps 4-6 and frontmatter | `tests/test_manifests.py::test_small_change_writes_a_short_plan_and_stops_at_gate_1`; eval `small-change/small-typo` |
| AC-2 | `small-change/SKILL.md` `## 3. Verdict` | `tests/test_manifests.py::test_small_change_writes_a_short_plan_and_stops_at_gate_1`; eval `small-change/too-big` |
| AC-3 | `small-change/SKILL.md` description | `tests/test_manifests.py::test_small_change_description_is_broad`; eval `small-change/claude-starts-it` |
| AC-4 | `dev/SKILL.md` route table | `tests/test_manifests.py::test_dev_role_skill`; evals `dev/typo-routes-small`, `dev/clear-medium` |
| AC-5 | `build-change/SKILL.md` `## 3. Check`, `## 4. Report` | `tests/test_manifests.py::test_build_change_task_skill`; eval `build-change/builds-to-plan` |
| AC-6 | `commit/SKILL.md` `## 1. Offer QA`, Gate 2 | `tests/test_qa_split_contracts.py::test_commit_offers_qa_with_the_headless_command`; evals `commit/qa-ready`, `qa-not-ready`, `qa-skipped` |
| AC-7 | `dev/SKILL.md`, `qa/SKILL.md`, `test-change/SKILL.md` | `tests/test_qa_split_contracts.py::test_no_component_points_to_build_change_qa_section`; eval `dev/qa-findings` |
| AC-8 | `dev/reference.md` | `tests/test_qa_split_integration.py` (updated reference.md needles) |
| AC-9 | `hooks/plan_approval.py` | `tests/test_plan_approval.py::test_no_approval_reason_names_both_planning_skills` |
| AC-10 | the five reference docs | `tests/test_templates.py` and the BEST_PRACTICES row tests; `git diff --stat` shows nothing under `skills/audit/` |
| AC-11 | `plugin.json` | `tests/test_qa_split_integration.py::test_plugin_version_is_0_8_0` |
| AC-12 | `docs/verification-log.md` | live runs (a) and (b), checked at Gate 2 |

## Risks

- A person who always picks "Skip QA" ships `QA:` rows with no test. The question names those
  rows, and Gate 2 says QA was skipped, so it is a visible choice, not a silent gap.
- A small fix now costs a plan file and a `plan-reviewer` run before the edit, which is slower
  than today's direct edit for a typo. That is the owner's choice for the review it buys; if it
  proves too slow, the review can drop to the commit's rules-reviewer alone.
- Short plans in `docs/plans/` pile up. The repo's rule deletes a plan once the change is
  pushed; repos without that rule keep them, which `commit`'s Gate 2 already lists under Plans.
- The commit's QA run writes test files and `qa-results/` into the tree before the add-list is
  built, so they are committed with the change. That is intended; `commit` already lists them.
- Undo: every change is skill text, one hook message, an eval stub and tests. Reverting the
  commit restores 0.7.1 behaviour in this repo; installed copies get it only with another version
  bump, so the revert ships as 0.8.1.
