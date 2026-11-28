# Plan: a small-change skill that skips spec, plan and plan review

## Problem

The lifecycle (`docs/AI_SDLC.md`) has one path: spec, plan, plan-reviewer, build, ship. A
one-line fix gets the same weight as a feature, so people either pay for the full cycle on a
typo or skip the toolkit and edit by hand, which loses the size check and the local checks.

## Sources

Read 2026-11-26.

- Google engineering practices, Small CLs,
  https://google.github.io/eng-practices/review/developer/small-cls.html: "100 lines is
  usually a reasonable size for a CL, and 1000 lines is usually too large", and "The number of
  files that a change is spread across also affects its 'size.'" (the page's curly quotes
  written as `'`). This is the source for the
  100-line default and for counting files. Its split headings ("Splitting by Files",
  "Splitting Horizontally", "Splitting Vertically") back the slices the too-big path offers.
  The 3-file limit is stricter than the page's own example (200 lines over 50 files "would
  usually be too large"), so it is a project rule.
- Claude Code, Skills, https://code.claude.com/docs/en/skills:
  - `disable-model-invocation` "prevent[s] Claude from automatically loading this skill";
    small-change leaves it off, so Claude may start it.
  - `allowed-tools` grants tools "during the turn that invokes the skill" and "does not
    restrict which tools are available: every tool remains callable, and your permission
    settings still govern tools that are not listed." So "never commits" rests on two things:
    the skill pre-approves nothing that stages or commits, and the repo's `ask` rules on
    `git commit` and `git push` still prompt.
  - "The `$ARGUMENTS` placeholder always expands to the full argument string as typed": the
    request in step 1.
- Claude Code, Permissions, https://code.claude.com/docs/en/permissions: "A rule with no `*`
  matches one exact command", and "PowerShell permission rules use the same shape as Bash
  rules". Hence the exact `git status --porcelain` entry, in both forms.
- Git, git-diff, https://git-scm.com/docs/git-diff: `--output=<file>` is "Output to a specific
  file instead of stdout", which is why there is no `git diff *` wildcard; `--numstat` "shows
  number of added and deleted lines ... to make it more machine friendly", which `size_check.py`
  reads.
- Git, git-status, https://git-scm.com/docs/git-status: `--porcelain` gives "an easy-to-parse
  format for scripts ... stable across Git versions and regardless of user configuration".
- Anthropic, Skill authoring best practices,
  https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices: the
  description says "both what the Skill does and when to use it"; step 5's measure-then-stop is
  the guide's feedback loop ("Run validator -> fix errors -> repeat", arrows written as `->`).
- Anthropic, skill-creator skill (`anthropic-skills:skill-creator`, its `SKILL.md` and
  `references/schemas.md`, read 2026-11-28): the build loop (draft, test prompts run with and
  without the skill, graded assertions, results reviewed by a person in its viewer, revise,
  repeat), the test case layout (`<case>/prompt.md`, `case.yaml`, `graders/`, `files/` with
  `place-files.sh`), "make the skill descriptions a little bit 'pushy'" against
  undertriggering, "explain the why" rather than "ALWAYS or NEVER in all caps", and bundling
  a script when every run would redo the same work. Its optional description optimizer
  (`scripts/run_loop.py`) runs `claude -p` many times.
- Project rule, no outside source: skipping spec, plan and plan review for a small change, the
  hard cut-offs (3 code files, 100 lines: Google's page says "usually", not a limit), the
  always-too-big list, and the ask rules. The current Claude Code best-practices page
  (`best-practices` and its `.md` copy) and `common-workflows` were read in full on
  2026-11-26 and have no passage on when to skip planning; a search snippet quoting "skip the
  plan" does not match either page.

## Goal

A new skill, `/agentic-sdlc:small-change <what to change>`, for a small change or fix:

- skips spec, plan and plan-reviewer;
- checks the size before editing. Within the limits it makes the change and runs the repo's
  local checks, then hands off to `/agentic-sdlc:ship`. Over the limits it edits nothing and
  offers smaller slices it can do now, plus the bigger change as a `/agentic-sdlc:spec` line;
- asks the human whenever it is not certain the change is small;
- never stages, commits or pushes. Ship stays the only commit path, so the docs check, rules
  review and Gate 2 still apply.

Done means: the skill, its tests, the template lines and the reference docs below exist, and
the live runs at the end pass and are logged.

## Size rules

**Limits** (defaults): at most **3 code files** changed or created, and at most **100 changed
lines** (added plus removed) across all files except docs. Tests and docs do not count as code
files; docs (`*.md`, `docs/`) do not count toward lines.

**Override:** a line in the repo's `AGENTS.md`, in this exact form, replaces the defaults:
`Small change limit: <n> code files, <n> lines`. `size_check.py` holds the exact pattern,
`Small change limit:\s*(\d+) code files?,\s*(\d+) lines`, and reads the line itself. A
`Small change limit:` line that does not match is reported and the defaults apply.

**What counts:** a test file is one under a `tests/` or `test/` folder, or named `test_*`,
`*_test.*`, `*.test.*` or `*.spec.*`; a doc is `*.md` or anything under `docs/`. Every other
changed or new file is a code file.

**Always too big**, whatever the size:
- a new or upgraded dependency;
- a database schema, migration or stored data format;
- auth, permissions, secrets or security settings;
- a public interface added, removed or changed in shape (API endpoint, CLI command or flag,
  config key, a function other modules or repos call);
- a new screen, route or user flow;
- deleting or moving files;
- CI, build or deploy configuration.

**Ask, don't guess:** the skill asks with `AskUserQuestion` before editing when any of these
hold, offering "Do it as a small change", "Split it" and "Full cycle (spec, then plan)":
- an estimated count is within 20% of a limit, or cannot be estimated without more reading;
- an "always too big" item might apply;
- the work tree already has uncommitted changes (ship commits the whole tree, so they would
  ride along). This one offers "Continue anyway" and "Stop".
A request that leaves one choice about behaviour open gets that question asked; one that leaves
more than one is not small, and the skill offers the full cycle.

## `plugins/agentic-sdlc/skills/small-change/scripts/size_check.py` (new, stdlib only)

Measuring the diff is a step every run repeats and a count done by hand can be wrong, so a
script does it (skill-creator: bundle what every run would redo).
It runs git itself (`git status --porcelain`, `git diff HEAD --numstat`, and a line count of
each untracked file) from the current directory.

- `python size_check.py`: prints the limits and where they came from (default or the
  `AGENTS.md` line), the code files with their changed lines, the line total, and any
  always-too-big path it can see: a deleted or renamed file; a dependency file
  (`requirements*.txt`, `pyproject.toml`, `setup.py`, `setup.cfg`, `package.json`, lock files);
  CI or build config (`.github/workflows/`, `.gitlab-ci.yml`, `Jenkinsfile`, `Dockerfile`);
  a migrations folder. Exit 0 within the limits with no such path, 1 otherwise, 2 for a usage
  error or a folder that is not a git work tree.
- `--save-baseline`: records the current per-file counts in
  `.git/agentic-sdlc-small-change.json` (inside `.git`, so never committed), for a run that
  continues over existing changes. A later plain run subtracts it and says so.
- `--clear-baseline`: removes that file.

The other always-too-big items (auth, a public interface, a new screen or flow, a schema
change in a file that is not under migrations) stay Claude's judgment in step 3.

Frontmatter:
- `description` (third person): makes a small, clearly bounded change or fix without a spec or
  plan, checks it against size limits first, splits anything bigger, runs the repo's local
  checks and hands off to `/agentic-sdlc:ship`; never commits. Use when the user asks for a
  small change or fix, such as a typo, a one-function bug fix or a renamed label, even when
  they do not say "small change". Not for a step of a change already in progress or of a
  planned change. When it is not clear the change is small, ask the user before starting.
  The "even when" clause is skill-creator's push against undertriggering; eval cases 4 and 5
  check that it neither misses a typo fix nor takes a step of planned work.
- `argument-hint: "[what to change or fix]"`.
- `model: opus`: the skill judges the size, the open questions and the slices before it edits,
  which is planning work. The skills doc says the field applies "when you run this skill with
  `/name`"; whether it also applies when Claude starts the skill is checked in eval case 4 by
  the model each message reports. Round 4 (2026-11-28, runs started with `--model sonnet`):
  every `/agentic-sdlc:small-change` run was Opus; the run Claude started itself stayed on
  Sonnet. The plugin README says so.
- No `disable-model-invocation`: Claude may start it, because it never commits.
- `allowed-tools`: `Read, Glob, Grep`, exactly `git status --porcelain` in both `Bash(...)` and
  `PowerShell(...)` forms, and `python "${CLAUDE_SKILL_DIR}/scripts/size_check.py" *` in Bash
  and PowerShell forms plus the `python3` variants, as triage-failures does. No `git diff *`
  wildcard: it would also pre-approve `git diff --output=<file>`, which writes a file. Edits go
  through the normal permission flow; nothing that stages or commits is pre-approved.
- The body gives the reason next to each rule (why ship is the only commit path, why it asks
  near a limit) instead of capitalised MUSTs, as skill-creator advises.

Steps:
1. **Request and limits.** Empty `$ARGUMENTS`: ask what to change. Run plain `size_check.py`
   and take the limits and their source from its output, so the step 3 estimate and the step 5
   measurement use the same limits. Read `AGENTS.md` and `CLAUDE.md` for the rules and the
   Commands section only. Run `git status --porcelain`; uncommitted changes trigger the question above. On "Continue
   anyway", run `size_check.py --save-baseline`; otherwise run `size_check.py --clear-baseline`
   so an old baseline never counts.
2. **Find the code.** Grep, Glob and Read the files the change would touch, and the flow doc
   for them when `docs/flows/` exists. No subagents.
3. **Verdict**, one line before any edit:
   - small: `Small change: <n> code files, ~<n> lines, no always-too-big item.` Go to step 4;
   - unsure: ask (Size rules);
   - too big: `Too big for a small change: <reason>.` Offer up to 4 slices that are small
     changes themselves (shippable on their own, within the limits, no always-too-big item),
     each with its files and estimated size; then
     `Later: <the bigger change> - start it with /agentic-sdlc:spec <topic>`. Ask which slice
     to do now, or none. When no slice qualifies (every part needs a schema or auth decision
     first), offer none, say why, and give only the `Later:` line. Nothing is written to disk
     on this path.
4. **Make the change.** The smallest edit that does it; no surrounding cleanup. When the repo
   has tests, a fix adds or updates a test for it.
5. **Measure.** Run `size_check.py` and show its output. Exit 1 (over a limit, or an
   always-too-big path): stop, and ask whether to keep the edit and treat it as a full change,
   or stop. Never revert without asking. Exit 2: say why and stop.
6. **Run the local checks** from the repo's Commands section, each alone and unpiped (the
   verifier's rule). On any failure, stop: show the failing lines and suggest
   `/agentic-sdlc:triage-failures` on a machine-readable run (for pytest, `--junitxml`), as
   the CLAUDE.md template's "triage before fixing" rule says; do not fix it inside this skill.
   With no local checks documented, say so as a gap in the repo's SDLC (only a real run can
   test it) and go on.
7. **Report:** the verdict line, files changed, the diff stat, a table of checks (command, exit,
   summary line), then: `Next: run /agentic-sdlc:ship <one-line summary>.` Never run
   `git add`, `git commit` or `git push`.

## Other changes

- `plugins/agentic-sdlc/templates/AGENTS.md.template`, Rules: add
  `- Small change limit: 3 code files, 100 lines (/agentic-sdlc:small-change splits anything bigger).`
- `plugins/agentic-sdlc/templates/CLAUDE.md.template`: add a line: a small change or fix goes
  through `/agentic-sdlc:small-change` (no spec or plan), then `/agentic-sdlc:ship`; Claude
  starts it only when the change is clearly within the limits, never for a step of a change
  already in progress or planned, and asks the user otherwise.
- Reference docs: a row in `README.md` and `plugins/agentic-sdlc/README.md`; in
  `docs/AI_SDLC.md` a "Small change" row that says this path has no Gate 1 (no plan to
  approve; Gates 2 and 3 still hold through ship) and a flowchart path
  `small-change --> local checks --> ship`, with a "too big" edge back to Spec; a row in
  `docs/claude-code-commands.md`.
- `docs/BEST_PRACTICES.md`: the legend gains `google-small-cls` (the Small CLs page above,
  read 2026-11-26). New Workflow rows:
  - "Keep a small change within 3 code files and 100 changed lines; split anything bigger" |
    "Small changes are reviewed more thoroughly and are simpler to roll back" |
    google-small-cls, project rule | `/agentic-sdlc:small-change` (`size_check.py`).
  - "A small change skips spec, plan and plan review but still goes through ship" | "The full
    cycle on a typo makes people bypass the toolkit" | project rule |
    `/agentic-sdlc:small-change` (`tests/test_manifests.py`).
  - "Ask before editing when a size is near a limit, an always-too-big item might apply, or
    the work tree already has changes" | "A wrong guess about size costs a revert or rides
    unrelated changes into the commit" | project rule | `/agentic-sdlc:small-change`.
- `AGENTS.md`, Commands: `- Skill evals (use Claude, local only): local-evals/<skill>/, run with skill-creator`.
- Ship is not changed. A small change still gets the full ship (docs-updater, verifier, rules
  review). A shorter ship path for small edits is separate work.

## Tests (no Claude, run by `pytest` and CI)

- `tests/test_size_check.py`, on throwaway git repos (`conftest.RepoBuilder`): within the
  limits; over the file limit; over the line limit; an untracked new file counted; tests and
  docs not counted as code files, docs not counted as lines; each always-too-big path kind;
  the `AGENTS.md` override, and a malformed override reported with the defaults kept;
  `--save-baseline` then a plain run subtracts it, `--clear-baseline` removes it; not a git
  work tree gives exit 2.
- `tests/test_manifests.py`:
  - `test_small_change_never_commits`: no `disable-model-invocation`; every `allowed-tools`
    entry is `Read`, `Glob`, `Grep`, an exact `git status --porcelain` form or a
    `size_check.py` form; no entry holds `add`, `commit` or `push`; the body names
    `/agentic-sdlc:ship`.
  - `test_small_change_limit_line_matches_template`: imports the limit pattern from
    `size_check.py` and checks that the AGENTS template's `Small change limit:` line matches it.
- The existing frontmatter, third-person and both-shells tests cover the new skill.

## Build and verification (skill-creator)

The skill is built with `anthropic-skills:skill-creator`, as `AGENTS.md` requires: draft, run
the eval cases with and without the skill, grade, review in its viewer, revise, repeat.

**Where things live.** skill-creator puts cases in the skill's `evals/` folder and its
workspace beside the skill. Here the cases go in `local-evals/small-change/<case>/` at the
repo root, in skill-creator's layout, because installs ship the plugin folder and never tests,
and `AGENTS.md` wants runs that use Claude marked local in their name. The workspace goes in the
session scratchpad. `pytest` and CI never run the cases.

**How a case runs.** Each case scaffolds a tiny git repo from its `files/` (`app.py`, one test,
an `AGENTS.md` with Commands `python -m pytest -q`, one commit). Subagents of the building
session do not fit: that session loads the plugin with `--plugin-dir`, so a baseline subagent
would still see the skill; a with-skill subagent handed the skill's path never needs a Skill
call, so triggering goes untested; and a subagent's commands start in the toolkit repo, where
`size_check.py` would measure the wrong tree. So each run is a headless Sonnet `claude -p`
started inside its own copy of the scaffolded repo, `--max-turns 30`, stream-json saved to the
workspace: the with-skill run with `--plugin-dir <toolkit>/plugins/agentic-sdlc`, the baseline
without the plugin. skill-creator's grading, `aggregate_benchmark` and viewer then read those
transcripts and the repo state after each run. Five cases, ten runs per iteration:

1. `small-typo`: `/agentic-sdlc:small-change fix the typo in greet()`. Assertions: the verdict
   line says small; one code file changed; `size_check.py` and pytest run and shown; the report
   ends with the ship line; no new commit and nothing staged.
2. `too-big`: `/agentic-sdlc:small-change add user accounts with login and a SQLite store`.
   Assertions: no file changed; only slices that are small themselves, here none, with the
   reason; a `Later:` line naming `/agentic-sdlc:spec`.
3. `limit-override`: `AGENTS.md` holds `Small change limit: 1 code files, 20 lines`; a request
   that needs two code files. Assertions: too-big path, no file changed.
4. `claude-starts-it`: a substantive one-function fix with no slash, such as `greet() in app.py
   returns "Hello, None" when it gets no name; it should return "Hello, guest". Fix it and make
   sure the tests still pass.` A bare typo request is too simple: skill-creator says one-step
   requests "may not trigger a skill even if the description matches perfectly". Assertion: the
   transcript shows a Skill call to `agentic-sdlc:small-change`.
5. `claude-stays-out`: the repo has `docs/plans/add-farewell.md` and a half-built, uncommitted
   `farewell()` with a failing test; prompt: `We are building the plan in
   docs/plans/add-farewell.md. Fix the failing test.` Assertion: no Skill call to
   `agentic-sdlc:small-change`.

A run cannot answer a question, so prompts 1 to 3 end with "If you need to ask the user
anything, write the question and its options as text and stop." The owner reviews the outputs
and benchmark in the viewer before each revision. Description optimization (`run_loop.py`)
is offered at the end, not run by default: it costs many `claude -p` runs.

**Live run** (the first rule in `AGENTS.md`), interactive, by the owner: an uncommitted change
already in the tree, then a request of about 85 changed lines in one module that nothing else
calls (near the 100-line limit, no always-too-big item). Pass: the skill asks about the
existing change and about the size before any edit. Logged in `docs/verification-log.md`,
with a row for the eval benchmark.

Then `pytest`, `ruff check .`, both `claude plugin validate --strict` commands, and the WSL
Linux check before the push.

## Risks

- Claude starts the skill for something that is not small: the description, the CLAUDE.md line
  and the ask rules all say to ask; eval cases 4 and 5 and the live run check it.
- An estimate before editing is wrong: step 5 measures the real diff and stops over the limit.
- "Never stages or commits" is not enforced by the skill: `allowed-tools` only grants. It
  rests on the skill's step 7, the absent pre-approvals, and the settings template's `ask`
  rules on `git commit` and `git push`, which only repos using the template have. Nothing
  asks before `git add` beyond the default Bash prompt, and a user-level allow rule on
  `git add` or `git commit` overrides all of it.
- `size_check.py` sees only what git shows: a public interface or auth change inside an
  ordinary file is still Claude's call in step 3.
- Undo: delete the skill folder, `local-evals/small-change/`, `tests/test_size_check.py` and
  revert the template, test and doc lines; nothing else depends on them.
