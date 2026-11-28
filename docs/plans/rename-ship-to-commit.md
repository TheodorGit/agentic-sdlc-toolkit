# Plan: rename the `ship` skill to `commit`

Step 1 of `docs/plans/toolkit-roles-refactor.md`.

## Problem

Claude Code has a built-in `/ship` that commits, pushes and opens a pull request. This plugin's
skill is also named `ship` and promises never to push (Gate 3). A user who types `/ship` instead
of `/agentic-sdlc:ship` runs the built-in and skips Gate 3. The name also tells a reader the
wrong thing: the skill stops at the commit.

## Sources

Read 2026-11-28.

- Claude Code, Commands, https://code.claude.com/docs/en/commands: `/ship` will "Commit and push
  your work ..., open a GitHub pull request for your branch if it has none" (WebFetch summary of
  the second half of the page); `/security-review` "Reviews the diff between your branch and
  origin's default branch, identifying risks like injection, auth issues, and data exposure.
  Needs an `origin` remote" (same summary). The Gate 3 line points to it because it compares the
  branch with origin, which fits the moment before a push.
- Otherwise a rename: no new behaviour.

## Goal

- `plugins/agentic-sdlc/skills/ship/` becomes `skills/commit/` with `name: commit`; the skill is
  `/agentic-sdlc:commit`. Steps 1 to 7 are unchanged.
- Step 8 (Gate 3) still never pushes and prints the push command; it also prints "Before
  pushing, run /security-review (... needs an origin remote)" and runs no command for it (a
  `git remote` call is not in the skill's `allowed-tools` and would prompt every run).
- Every live reference to the old name follows. Plans in `docs/plans/` and
  `docs/verification-log.md` keep the old name (intent docs and logs are not rewritten).

Done means: no live file names `/agentic-sdlc:ship` or `skills/ship`, the checks pass, the live
run passes and is logged, and 0.5.1 is pushed with CI green.

## Changes

- `git mv plugins/agentic-sdlc/skills/ship plugins/agentic-sdlc/skills/commit`; in its
  `SKILL.md`: `name: commit`, the title, line 107 "in this ship" becomes "in this run", and the
  Gate 3 line above. `scripts/snapshot.py` is unchanged.
- `plugins/agentic-sdlc/skills/small-change/SKILL.md`: description (line 3) and lines 13, 47,
  107, 109 name `commit` / `/agentic-sdlc:commit`.
- `local-evals/small-change/small-typo/case.yaml:4` and
  `graders/05-the-final-report-ends-with.md:7`: `/agentic-sdlc:commit`.
- `plugins/agentic-sdlc/agents/docs-updater.md`: description (line 3) and line 38.
- `plugins/agentic-sdlc/skills/docs-setup/SKILL.md:95-96`.
- `plugins/agentic-sdlc/templates/CLAUDE.md.template` lines 10 and 14, plus a new line: "The
  built-in `/ship` pushes and opens a pull request; this repo commits through
  `/agentic-sdlc:commit`."
- `plugins/agentic-sdlc/.claude-plugin/plugin.json`: "ship" in the description becomes
  "commit"; `version` `0.5.1`.
- Reference docs: `README.md` (21, 23, 24), `plugins/agentic-sdlc/README.md` (12, 14, 15),
  `docs/AI_SDLC.md` (11, 16, 17, 18, 49, and the flowchart has no `ship` node), the
  `docs/BEST_PRACTICES.md` rows on lines 63, 103, 104, 109, `docs/claude-code-commands.md:40`,
  `docs/hooks-spec.md:244`, and the comment at `tests/test_manifests.py:323`. Plain-English uses
  of "ship" stay.
- `/security-review` before the push is named in `docs/AI_SDLC.md:18` (Push / merge),
  `README.md:23` and `plugins/agentic-sdlc/README.md:14`, and gets a Workflow row in
  `docs/BEST_PRACTICES.md`: "Run `/security-review` before a push" | "It reviews the branch
  against origin's default branch, which is what the push publishes" | commands |
  `/agentic-sdlc:commit` Gate 3 (`tests/test_manifests.py`).
- Tests: `tests/test_manifests.py` `test_ship_skill_is_human_triggered_only` becomes
  `test_commit_skill_is_human_triggered_only` and also asserts `skills/ship/` does not exist,
  the body names `/security-review`, and `allowed-tools` holds nothing with `push`;
  `test_ship_home_folder_pattern` becomes `test_commit_home_folder_pattern`; line 336 asserts
  `/agentic-sdlc:commit`. `tests/test_snapshot.py`: the docstring, `SCRIPT` path and
  `test_ship_allows_exactly_the_two_snapshot_commands` (renamed) point to `skills/commit/`.

## Verification

- `ruff check .`, `pytest`, `claude plugin validate --strict .` and
  `claude plugin validate --strict plugins/agentic-sdlc`.
- A case-insensitive grep for `\bship` outside `docs/plans/` and `docs/verification-log.md`
  finds only plain-English uses (such as `AGENTS.md:11`, `BEST_PRACTICES.md:85`, `audit.py:522`,
  the "Automate and ship" heading, test and fixture text about installs).
- Live run 1, this repo: `/reload-plugins`, then `/agentic-sdlc:commit` on this change. Pass =
  the skill loads under the new name, the verifier and rules-reviewer run, Gate 2 shows the
  add-list, and after approval Gate 3 prints the push command and the `/security-review` line.
- Live run 2, a scratch git repo with a `docs/flows/x.md` and no remote: a one-line change, then
  `/agentic-sdlc:commit` through Gate 3. Pass = `snapshot.py save` and `compare` run from the new
  folder with no permission prompt, and Gate 3 prints the same lines without an origin.
- Both runs go in `docs/verification-log.md` in a second commit before the push (run 1's own
  commit cannot hold its result).
- Before the push: `wsl -d Ubuntu -- bash scripts/linux_check.sh`; after it, the CI run is green.

skill-creator: a rename plus one Gate 3 line is not a rebuild; no eval loop.

## Risks

- Undo: revert the commit; nothing else depends on the new name.
