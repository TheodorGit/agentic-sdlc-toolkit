# Plan: explore only the flows a change touches

Step 2 of `docs/plans/toolkit-roles-refactor.md` (its slice 5).

## Problem

`/agentic-sdlc:explore` charters every flow in `docs/flows/` on every run. The last full run on
the seeded-bugs app took 456 turns plus a 34-turn resume (`docs/verification-log.md`,
2026-11-27), so nobody can afford to run it after each change. Most changes touch a few flows,
and the flow docs already list each flow's files under `## Files` (the docs check and
`docs_check.py` rely on that list).

## Sources

Read 2026-11-29.

- Martin Fowler's site, Paul Hammant, "The Rise of Test Impact Analysis",
  https://martinfowler.com/articles/rise-test-impact-analysis.html: "Test Impact Analysis (TIA)
  is a technique that helps determine which subset of tests for a given set of changes"; the map
  can work "at the source-file level"; and about tag-based suites, "Teams might choose to have
  CI jobs that use a smaller suite per commit, and then also a nightly build job that runs all
  tests." This plan picks charters the same way, by changed files mapped to flows, and keeps the
  full sweep (`--all`) for when the map can miss something.
- git, https://git-scm.com/docs/git-diff: `git diff <commit>` is "to view the changes you have in
  your working tree relative to the named <commit>"; `--name-only` shows "only the name of each
  changed file" and `-z` uses "NULs as output field terminators" (summary of the page);
  `--no-renames` turns rename detection off, so a renamed file lists both paths.
- git, https://git-scm.com/docs/git-ls-files: `--others` shows "other (i.e. untracked) files";
  `--exclude-standard` adds ".git/info/exclude, .gitignore in each directory, and the user's
  global exclusion file"; with `-z` "the filename is output verbatim"; run from a subdirectory
  it "usually outputs paths relative to the current directory", so the script runs git from the
  repo root.
- Claude Code, Skills, https://code.claude.com/docs/en/skills (summary of the page's second
  half): `argument-hint` is the "Hint shown during autocomplete to indicate expected arguments";
  `allowed-tools` lists "Tools Claude can use without asking permission during the turn that
  invokes this skill", and the grant clears with the user's next message (as the plan-reviewer
  quoted it; it matches the 2026-11-26 resumed run, which lost the skill's tools); using
  `${CLAUDE_SKILL_DIR}` in the body and in `allowed-tools` "lets a skill run a bundled script
  without a permission prompt"; for guaranteed behaviour, a hook runs "whether or not Claude is
  following the skill". The existing `explore_check.py *` rule already covers the new form.
- Project rule: steps a skill must not skip are a structured file checked by a script and held
  by a hook (`docs/BEST_PRACTICES.md`, the explore row); `scope.json` follows it.

## Goal

- Without `--all`, explore runs `explore_check.py <run> --scope` first, charters only the flows
  the change touches, and lists the rest in `charters.json` as skipped with the reason
  `not touched by the change`.
- `--all` keeps today's full sweep. `--base <REF>` compares with a commit other than `HEAD`.
- The script, not the model, decides which flows are touched, and the report gate rejects a
  touched flow skipped as untouched.

Done means: the checks pass, the skill-creator eval loop and the live run pass and are logged,
and the slice is committed. It is pushed with the rest of the refactor (see Roadmap below).

## Changes

### `skills/explore/scripts/explore_check.py`: the `--scope` form

`explore_check.py <run> --scope [--base REF]`. `--base` without `--scope`, or a `REF` that starts
with `-` (git would read it as an option), is a usage error (exit 2). The repo root is `<run>/../..` (as `flow_docs_problems` already assumes); git runs with
that folder as its working directory.

1. Exit 2 with one line when: the root is not a git work tree; `<root>/docs/flows/` has no `.md`
   file; `git rev-parse --verify <REF>^{commit}` fails (default `REF` is `HEAD`, so a repo with
   no commit also stops here, with a line saying there is no commit to compare with).
2. Changed paths: `git diff --name-only --no-renames -z <REF> --` plus
   `git ls-files --others --exclude-standard -z`, minus anything under `explore-results/`.
   `--no-renames` keeps a renamed file's old path, which an old `## Files` entry may still name.
3. Each flow doc is **touched** when one of its `## Files` entries covers a changed path, when
   the flow doc itself changed, or when it has no `## Files` entries (it cannot be matched, so it
   is explored rather than missed). `parse_files` and `covers` are imported from
   `skills/docs-setup/scripts/docs_check.py` with `importlib`, as `audit.py` does, so folder and
   glob entries match the same way the docs check matches them.
4. Create `<run>` if needed and write `<run>/scope.json`:
   `{"base": REF, "changed": [...], "touched": [{"flow": "docs/flows/x.md", "because":
   ["app/a.py"]}], "untouched": ["docs/flows/y.md"]}` (`because` for a doc with no `## Files`
   entries: `["no ## Files entries"]`). Print `base: REF`, `changed: N files`, one
   `touched: <flow> (<paths>)` line and one `untouched: <flow>` line per flow. Exit 0, also when
   nothing changed (the skill handles an empty touched list).

The full check (bare form, `--coverage`, `--gate`) gains, next to `flow_docs_problems`:

- An entry skipped with the reason `not touched by the change` needs `<run>/scope.json`
  ("run --scope first") and a `source` listed under `untouched` in it.
- With `scope.json`, every `touched` flow is the source of an entry. That entry may be skipped,
  in `charters.json` or through `"status": "skipped"` in its charter file, only with the exact
  reason `outside the focus`. Any other reason, reworded ones included, is a problem line. A
  blocker in a touched flow makes the charter `partly`, not skipped.
- A `scope.json` that is not valid JSON in that shape is a problem line.

### `hooks/explore_report_gate.py`

`TARGET` adds `scope.json`: a Write of `explore-results/<run>/scope.json` exits 2 with
"scope.json is written only by explore_check.py --scope; run the script instead", as `check.log`
does today. The skill already has no Edit (`disallowed-tools`).

### `skills/explore/SKILL.md`

- `description`: "... one charter per user flow the current change touches (every flow with
  --all) ...". `argument-hint`: `"[app URL] [focus] [--all] [--base REF] [--defects]"`.
  `model: opus`, `disable-model-invocation: true` and `allowed-tools` unchanged.
- Step 2 opens with **Scope**: unless `$ARGUMENTS` has `--all`, run
  `python "${CLAUDE_SKILL_DIR}/scripts/explore_check.py" <run> --scope` (with `--base <REF>`
  when given), alone and exactly as written. Charter only the touched flows; every other flow doc
  goes in `charters.json` as skipped, reason `not touched by the change`. On exit 2, or when no
  flow is touched, show the script's lines, give the two reruns (`/agentic-sdlc:explore <url>
  --all` and `/agentic-sdlc:explore <url> <focus> --all`) and end the turn. It does not ask and
  go on: the skill's `allowed-tools` grant lasts only for the turn that invoked it (Skills page),
  so a run continued after an answer would prompt on every browser call. A focus narrows within
  the touched flows. With `--all`, every flow as today.
- The criteria sources in step 2 (flow docs, `docs/spec/`, design brief) stay: the roadmap's
  slice 5 dropped the `docs/spec/` read, but the revised roadmap keeps `spec` as a Dev skill.
  The roadmap's other two slice-5 items move: reading the plan in `docs/plans/` as a criteria
  source waits for roadmap step 3, when plans gain `## Acceptance criteria`; the `--base <REF>`
  line in `qa` step 6 is written with `qa` in step 4.
- Step 6 (reply) adds the skipped flows by name and says `--all` explores them.

### Roadmap

`docs/plans/toolkit-roles-refactor.md` lines 3-4 and 13-14: the steps are committed one by one
and pushed together once the whole refactor is done, with one version bump (0.6.0) before that
push, as slice 6 already says. The owner decided this on 2026-11-29. This changes a decision
in a plan that is not yet built; it does not rewrite the plan to match code.

### Reference docs

- `skills/explore/reference.md` (the rules `explore_check.py` enforces): the
  `not touched by the change` and `outside the focus` reasons, the `scope.json` rule above, and
  that `scope.json` is written only by the script.
- `README.md:26`, `plugins/agentic-sdlc/README.md:17`: explore charters the flows the change
  touches, `--all` for every flow. `README.md:31`, `plugins/agentic-sdlc/README.md:21`: the hook
  also blocks writes to `scope.json`.
- `docs/AI_SDLC.md:13`: explore runs on the flows the change touches.
- `docs/hooks-spec.md`: the `TARGET` pattern (line 214) and a `scope.json` row next to row 4.
- `docs/BEST_PRACTICES.md`: source `test-impact-analysis` (the Fowler page above) and a Workflow
  row: "Explore only the flows a change touches, mapped from the changed files to each flow
  doc's `## Files`; keep a full sweep on request" | "A full sweep costs hundreds of turns; most
  changes touch a few flows" | test-impact-analysis, project rule |
  `/agentic-sdlc:explore` (`explore_check.py --scope`, hook `explore_report_gate`).

## Tests

`tests/test_explore_check.py`, on `conftest.RepoBuilder` repos with three flow docs:

- a changed file listed by one flow: that flow touched, the other two untouched; `scope.json`
  and the printed lines match;
- a folder entry (`app/`) and a glob entry (`static/*.js`) in `## Files`;
- an untracked new file covered by a flow; an untracked file under `explore-results/` ignored;
- the flow doc itself changed; a `git mv` of a listed file (the old path still matches);
- a flow doc with no `## Files` entries is touched with `no ## Files entries`;
- `--base <commit>`: a change committed after that commit counts;
- exit 2: not a git repo, no `docs/flows/`, a bad ref, a ref starting with `-`, no commit yet,
  `--base` without `--scope`;
- full check: a touched flow skipped as `not touched by the change` fails; an untouched one
  passes; that reason with no `scope.json` fails; a touched flow skipped as `outside the focus`
  passes; a touched flow skipped with a reworded reason (`Not touched by the change.`) fails; a
  touched flow whose charter file says `"status": "skipped"` with another reason fails; a
  malformed `scope.json` fails.

`tests/test_explore_report_gate.py`: a Write of `explore-results/r1/scope.json` (POSIX,
Windows backslashes, `sub/../`) exits 2 with empty stdout.
`tests/test_manifests.py`: explore's `argument-hint` names `--all` and `--base`, and its body
names `--scope`.

## Verification

- `ruff check .`, `pytest`, `claude plugin validate --strict .` and `... plugins/agentic-sdlc`.
- `wsl -d Ubuntu -- bash scripts/linux_check.sh` before this slice's commit: the new tests run
  git in subprocesses, and with pushes batched, CI would first see them at the final push.
- **skill-creator** (step 2 is rebuilt): cheap cases in `local-evals/explore/`, each a tiny git
  repo with three flow docs and a baseline commit, a prompt that stops after `charters.json`
  (no browser), the old `SKILL.md` as the baseline: (1) one-flow diff: one charter, two skipped
  `not touched by the change`, `scope.json` written by the script; (2) a diff no flow lists: no
  charter, the reply asks `--all`, a focus or stop; (3) `--all`: no `--scope` call, three
  charters.
- **Live run** (headless, local): a scratch repo built from the seeded-bugs tree
  (`git archive seeded-bugs`, fresh `git init`, no history, no remote), whose baseline commit is
  that tree with the two search seeds (`6027193`, `e2935e4`) reversed; the uncommitted change
  puts them back. The changed files are `app/api_public.py` and `tests/test_api_public.py`, which
  four of the seven flow docs list (browse-catalogue, edit-components, read-walkthrough,
  send-feedback). Checked 2026-11-29 on the branch itself: `git ls-tree seeded-bugs docs/flows/`
  lists seven docs (`main` has eight), `git show seeded-bugs:docs/flows/<doc>` gives the four,
  and no commit after `e2935e4` touches either file (`git log seeded-bugs -- <both>`), so the
  reversal applies cleanly. Own venv, fresh DB, server on 127.0.0.1:8799, the same flags as the
  2026-11-27 run. Pass = `scope.json` lists those four as touched, only they are chartered, the
  other three are skipped `not touched by the change`, both search bugs (`%`/`_` wildcards, search
  ignoring the summary) are reported, the gate passes, and the turn count is logged next to the
  490 of the full run.
- Logged in `docs/verification-log.md`.

## Risks

- A flow broken through a shared file its `## Files` does not list is skipped. The reply names
  the skipped flows and `--all` stays; the live run shows how much one shared file widens the
  scope (four of seven flows here).
- Paths with odd characters: `-z` on both git calls avoids quoting.
- Undo: revert the commit; `--all` behaviour is unchanged by it.
