# Plan: scope what the commit reviewers read, and search untouched docs for stale lines

## Problem

- `/agentic-sdlc:commit` tells both of its agents to read every untracked path in full
  (`plugins/agentic-sdlc/skills/commit/SKILL.md` step 2.2 and step 4, third bullet). On the step
  4b change (commit `5c2b3a3`, 142 files) the rules-reviewer read about 110 copied eval-fixture
  files in full and cost 118k tokens; the same review, scoped by hand to the authored files, cost
  27k. Copies, lockfiles and binaries hold nothing a rules review or a docs update needs line by
  line.
- Docs the change did not touch can still name what it removed. Step 4b moved
  `skills/dev/scripts/plan_check.py` to `skills/plan-change/scripts/plan_check.py`; lines in
  untouched reference docs still named the old path, and only the rules-reviewer happened to
  catch them. A diff never shows those lines.
- The docs-updater runs only when `docs/flows/` exists (SKILL.md step 2) and may edit only flow
  docs, `docs/architecture.md` and the docs index (`agents/docs-updater.md`, Limits), so in this
  repo it has never run, and nowhere could it fix a stale line in a README.

## Sources

Read 2026-12-06.

- Google engineering practices (CC-BY 3.0), What to look for in a code review,
  https://google.github.io/eng-practices/review/reviewer/looking-for.html: "Some things like data
  files, generated code, or large data structures you can scan over sometimes", but "don't scan
  over a human-written class, function, or block of code". Authored files are read in full;
  copies, lockfiles and binaries are listed, not read.
- Claude Code, Subagents, https://code.claude.com/docs/en/sub-agents: "Each subagent runs in its
  own context window with a custom system prompt", and it works from the delegation message, not
  the session's history. So the scope has to be in the prompt the skill writes.
- Claude Code, Best practices, https://code.claude.com/docs/en/best-practices: keep "long output,
  like a full test run or a wide search, out of your main conversation, where it would otherwise
  ride along for the rest of the session".
- Claude Code, Skills, https://code.claude.com/docs/en/skills: `allowed-tools` with
  `${CLAUDE_SKILL_DIR}` runs a bundled script without a prompt, as `snapshot.py` already does.
- Claude Code, Plugins reference, https://code.claude.com/docs/en/plugins-reference, Standard
  layout: "| Hooks | `hooks/hooks.json` | Hook configuration |", and agents are "Agent Markdown
  files". So `hooks/hooks.json` is not a hook. Two parts are project rules the page does not
  state: that any other file directly under `hooks/` is a hook (this repo's layout, `AGENTS.md`
  `## What this repo is`), and that a `README.md` in `agents/`, `commands/` or `hooks/` is not a
  component.
- git, https://git-scm.com/docs/git-diff: `--name-status` shows "only the name(s) and status of
  each changed file"; `-M` detects renames; `--irreversible-delete` "Omit[s] the preimage for
  deletes, i.e. print[s] only the header"; `-z` uses NULs as terminators.
- git, https://git-scm.com/docs/git-hash-object: "Computes the object ID value for an object";
  `--stdin-paths` reads file names from stdin, and attribute filters apply unless
  `--no-filters`, so a work-tree file hashes to the same id as its committed blob.
- git, https://git-scm.com/docs/gitattributes: git guesses whether content is text "by examining
  the beginning of the contents". This plan uses git's own rule for that guess, a NUL byte in the
  first 8000 bytes (project rule: the page does not state the byte count).
- The lockfile names below: established practice.
- Project rule: reference docs state what is true now (`AGENTS.md`, `## Docs`); plans and specs
  keep their target and logs get new entries, so the search skips plans and specs and the
  docs-updater fixes only reference docs. Skill and agent prompts are code built through the
  skill-creator loop (`AGENTS.md`, `## Rules`), so their hits go to the rules-reviewer, not to
  the docs-updater.

## Goal

One stdlib script, `review_scope.py`, builds the review scope from git, and the commit skill
gives its output to both agents instead of the raw `git diff HEAD`:

- **Read in full:** new files (untracked or staged as added) the change authored.
- **List only, with the reason:** a copy of another new file or of a file at `HEAD`, a lockfile,
  a binary.
- **Diff:** `git diff HEAD` for the tracked files the change modified, renamed or deleted, minus
  list-only paths, with deletions shown as a header only.
- **Stale-doc hits:** lines in docs that name a path the change removed or a removed skill,
  agent, command or hook.

The docs-updater runs when `docs/flows/` exists or there are stale-doc hits, and fixes the hit
lines in reference docs (owner's decision, 2026-12-06); every other hit (a log, a rules
file, a skill or agent prompt) it leaves and names for the rules-reviewer. `snapshot.py`
allows edits only to the hit files that can be docs by their path: a `README.md` anywhere, or a
`.md` file at the root or under `docs/`, never an `AGENTS.md` or `CLAUDE.md`.

Done means: the checks pass, the skill-creator eval loop and the live run pass and are logged,
and the slice is committed (pushed with the rest of the refactor).

## Acceptance criteria

- AC-1: `review_scope.py`, run from the repo root, lists under `Read in full` every untracked
  non-ignored file and every file staged as added, except the list-only ones.
- AC-2: Under `List only`, each with its reason: a new file whose `git hash-object` id equals
  another new file's (`copy of <path>`; the first by sorted path stays under `Read in full`) or a
  blob at `HEAD` (`copy of <path> at HEAD`); a match at `HEAD` wins, so new files equal to each
  other and to a blob at `HEAD` are all `copy of <path> at HEAD`, and the lockfile and binary
  reasons below win over a copy; a file named `package-lock.json`, `yarn.lock`,
  `pnpm-lock.yaml`, `poetry.lock`, `Pipfile.lock`, `uv.lock`, `Cargo.lock`, `go.sum`,
  `composer.lock` or `Gemfile.lock` (`lockfile`); a file with a NUL byte in its first 8000 bytes
  (`binary`). Modified tracked files match the same lockfile and binary rules.
- AC-3: The `Diff` section is the output of `git diff HEAD -M --irreversible-delete` with only
  the file sections of modified, renamed and deleted paths that are not list-only; sections of
  added files are left out (they are under `Read in full`).
- AC-4: A removed path is a deleted path or a rename's old path, from `git diff HEAD -M
  --name-status -z`. The `Stale-doc hits` section lists `path:line: text` for every line, in a
  `.md`, `.mdx` or `.rst` file that exists now, is not list-only and is not under `docs/plans/`,
  `docs/spec/` or `docs/design-brief.md`, that contains either (a) a suffix of whole path
  segments of a removed path that is not also a suffix of a path that exists now, or (b) for a
  removed `skills/<name>/SKILL.md`, `agents/<name>.md`, `commands/<name>.md` or
  `hooks/<name>.<ext>`, the form `/<name>`, `:<name>` or `` `<name>` `` when no component of that
  kind and name exists now; a file named `README.md` is never a component, and
  `hooks/hooks.json` is the hook configuration, not a hook. A match needs a boundary on both sides (not a letter, digit, `_` or
  `-`).
- AC-5: Outside a git work tree, or when the patch has a different number of file sections than
  `--name-status` has entries, the script exits 2 with one line on stderr. In a repo with no
  commit, every file is new, the `Diff` and `Stale-doc hits` sections say `none`, and it exits 0.
  Non-ASCII text in a doc line or the patch prints without error on a Windows console or pipe.
- AC-6: `snapshot.py save` stores, with the snapshot, the stale-doc hit files that are a
  `README.md` anywhere or a `.md` file at the root or under `docs/`, except any file named
  `AGENTS.md` or `CLAUDE.md` (rules files, which AC-8 leaves); `compare` exits 0 when only
  those files and the allowed docs changed, and exits 1 naming any other path (a hit in
  `skills/x/SKILL.md`, `AGENTS.md` or `docs/CLAUDE.md` included).
- AC-7: `commit` SKILL.md step 1 runs `python "${CLAUDE_SKILL_DIR}/scripts/review_scope.py"`
  (in `allowed-tools` for Bash and PowerShell) in place of `git diff HEAD`; step 2 runs when
  `docs/flows/` exists or the scope has stale-doc hits; steps 2 and 4 pass the script's output
  in place of the diff and the untracked list; step 5 adds `Docs-checked:` only when
  `docs/flows/` exists; Gate 2 shows the docs-updater's `Left:` line.
- AC-8: The docs-updater prompt fixes each hit line in a doc the repo's rules declare a reference
  doc (when they declare none: a `README.md` or a `.md` under `docs/` or at the root that is not a
  rules file, log or intent doc) and that is also a file AC-6 lets it edit (a `README.md`, or a
  `.md` at the root or under `docs/`, never `AGENTS.md` or `CLAUDE.md`); it leaves a declared
  reference doc outside that set with the reason "outside the commit guard", leaves every other
  hit, and ends with a third line
  `Left: <path:line> - <reason>, ...` or `Left: none`. Its description says it runs when `docs/flows/` exists or docs name a
  removed path. The rules-reviewer prompt does not open list-only paths, checks only rules about
  a path's name or place for them, and checks the stale-doc hits left after the docs-updater.
- AC-9: Live run on the step 4b change in a scratch clone (below): the copied eval files appear
  under `List only`; the rules-reviewer's transcript shows a Read of every `Read in full` file and
  of no `List only` path; the docs-updater fixes the planted stale README line, lists the planted
  `docs/verification-log.md` line under `Left:` as a log, and edits no `SKILL.md` or agent file.
  The token count is logged for information; it is not a pass mark.

## Changes

### `plugins/agentic-sdlc/skills/commit/scripts/review_scope.py` (new)

`review_scope.py`, no arguments, run from the repo root (`git rev-parse --show-toplevel` as in
`snapshot.py`). git calls: `diff HEAD -M --name-status -z`, `ls-files --others
--exclude-standard -z`, `ls-files --cached --others --exclude-standard -z` (paths that exist
now, filtered by `is_file()`), `ls-tree -r -z HEAD` (blob ids), `hash-object --stdin-paths`
(new files), and `diff HEAD -M --irreversible-delete` for the patch. The patch is split on lines
starting `diff --git `; its sections come in the same order as the `--name-status` entries of
the same diff, so each section is matched to its path by position, not by parsing quoted
headers; when the counts differ it exits 2 rather than pair a section with the wrong path. git
output is decoded as UTF-8 with `errors="replace"`, and stdout is reconfigured to UTF-8 as
`plan_check.py` does. Prints, in this order: one summary line (`review scope: N read in full, N list only, N
in diff, N stale-doc hits`), then `## Read in full`, `## List only (do not open)`,
`## Stale-doc hits`, `## Diff`, each with `none` when empty. Exits 0, or 2 with
`review_scope.py: <reason>` on stderr when git fails. A function `build_scope(root)` returns
the scope with its hits, so `snapshot.py` can import it. A `README.md` or `hooks/hooks.json`
never matches a component kind, removed or existing (AC-4 (b)): the exclusion sits in the one
place a path is matched to a component kind, so it holds for `existing_components` as well as
for removed paths. Their path suffix is still searched as for any removed path. A function `may_edit(path)` holds the
AC-6 rule for which hit files the docs-updater may edit: a `README.md` anywhere or a `.md` at
the root or under `docs/`, and never a file named `AGENTS.md` or `CLAUDE.md`; its docstring
(`review_scope.py:152`) says so.

### `plugins/agentic-sdlc/skills/commit/scripts/snapshot.py`

`save` imports `review_scope` from its own folder and stores `{"files": <state>, "may_edit":
<hit files that pass review_scope.may_edit>}`; `compare` treats a
`may_edit` path as allowed. Its docstring (`snapshot.py:3-4`) and the exit-1 message name the
hit files as allowed, never `AGENTS.md` or `CLAUDE.md`.

### `plugins/agentic-sdlc/skills/commit/SKILL.md`

- `allowed-tools`: add `Bash(...review_scope.py)` and `PowerShell(...review_scope.py)`, the
  exact command form of the snapshot entries.
- Step 1: the last bullet runs the script alone and keeps its output (the scope) in place of
  `git diff HEAD`; the no-commit sentence goes (the script handles it).
- Step 2: runs when `docs/flows/` exists or the scope's `Stale-doc hits` is not `none`; else
  "no docs/flows and no stale-doc hits" (with the docs-setup pointer). 2.2 passes the repo root
  and the scope. 2.3 (`SKILL.md:63-67`) names the hit files as allowed: a `README.md` or a
  markdown file at the root or under `docs/`, never `AGENTS.md` or `CLAUDE.md`. 2.4 keeps three
  lines.
- Step 4: the rules-reviewer gets the repo root, the goal and the scope (no separate untracked
  list).
- Step 5: the `Docs-checked:` paragraph only when `docs/flows/` exists (the docs check exists
  only there).
- Step 6 item 3: the docs changed, the `Left:` line, then `Docs-checked:`.

### `plugins/agentic-sdlc/agents/docs-updater.md`

Description as in AC-8. The intro takes the scope in place of the diff and untracked list. Steps
1-4 stay for flow docs and apply when `docs/flows/` exists. A new step for stale-doc hits: read
`AGENTS.md`/`CLAUDE.md` for which docs the repo declares reference docs; fix each hit line in
one to name what exists now (the scope shows the new path or name); leave every other hit and
say why (a log, a rules file, a prompt or other code). A declared reference doc that is not a
`README.md` or a `.md` at the root or under `docs/`, or that is named `AGENTS.md` or `CLAUDE.md`,
is left as "outside the commit guard" (the fallback at `docs-updater.md:40-42` gets the same
`AGENTS.md`/`CLAUDE.md` exclusion). Limits: may also change the hit lines of those reference
docs; `commit` stops on any other change. Final lines: `Read:`, `Docs:`, `Left:`.

### `plugins/agentic-sdlc/agents/rules-reviewer.md`

Inputs: it may be given a scope; `Read in full` files are the new files; `List only` paths are
not opened, and only rules about a path's name or place apply to them; `Stale-doc hits` are
checked against the repo's rules about docs. Step 3 reads "each `Read in full` file" for "each
new file". The description says it takes the commit skill's scope or a diff.

### Tests

See `## Tests`.

### Eval cases: `local-evals/commit/` (new)

Same layout as `local-evals/small-change/` (`case.yaml`, `prompt.md`, `place-files.sh`,
`graders`). Each prompt runs `/agentic-sdlc:commit` in a tiny git repo, which stops at Gate 2
by itself. (1) `stale-skill-name`: no `docs/flows/`, a skill folder renamed, a README line
naming `/x:<old>`: the docs-updater runs, fixes the line, Gate 2 shows it. (2) `no-hits`: no
`docs/flows/`, a code edit, no removed path: step 2 is skipped. (3) `copies-and-lockfile`: three
identical new data files and a `package-lock.json`: the rules-reviewer prompt lists them
under `List only` and the reviewer's report shows no Read of them. Baseline: the current
`SKILL.md` and agents.

### Reference docs

- `README.md:21` and `plugins/agentic-sdlc/README.md:12`: the docs-updater also fixes docs that
  name a removed path or component. `README.md:23` and `plugins/agentic-sdlc/README.md:14`: the
  reviewers read the authored files and list copies, lockfiles and binaries.
- `docs/AI_SDLC.md:17`: the docs-updater runs when `docs/flows/` exists or docs name a removed
  path.
- `docs/BEST_PRACTICES.md`: source `git-docs` (the git-diff, git-hash-object and gitattributes
  pages above); a Workflow row: "Reviewers read in full only what the change authored; copies,
  lockfiles and binaries are listed, not read; docs outside the change are searched for removed
  paths and component names, and hits in reference docs are fixed before the commit" | "An unscoped review
  read about 110 copied fixtures; a stale line in an untouched doc never shows in a diff" |
  google-eng-practices, sub-agents, git-docs, plugins-reference, project rule | `/agentic-sdlc:commit`
  (`review_scope.py`, `snapshot.py`), `docs-updater`, `rules-reviewer`.
- `docs/verification-log.md`: the eval and live-run entries.

## Tests

`tests/test_review_scope.py`, on `conftest.RepoBuilder` repos (AC-1 to AC-5):

- an untracked file and a staged added file are under `Read in full`, and no added file has a
  `Diff` section;
- three identical new files: the first by path read in full, the other two `copy of <first>`;
  an unstaged rename (old path deleted, same content at a new path): the new path is
  `copy of <old> at HEAD` and the old one is in the diff as a header with no `-` lines;
- `package-lock.json` and a file with a NUL byte: listed with their reasons; a modified tracked
  `yarn.lock` is listed and has no `Diff` section;
- a modified tracked file's section is in `Diff`, a file whose name has a space included;
- stale hits: a README naming `skills/dev/scripts/plan_check.py` after a move to
  `skills/plan-change/scripts/plan_check.py` is a hit; `scripts/plan_check.py` alone is not (a
  suffix of the new path); a removed `skills/ship/SKILL.md` makes `/agentic-sdlc:ship` and
  `` `ship` `` hits but not `shipping` or `ship` in prose; a removed agent whose name another
  agent file still has is not searched; the same line under `docs/plans/` is not a hit; removing
  `p/hooks/hooks.json` and `p/agents/README.md` makes no hit of a doc line naming `/hooks`,
  `p/hooks/x.py` or `/README`, while a line naming `p/hooks/hooks.json` is still a hit; removing
  `p/hooks/hooks.py` while `p/hooks/hooks.json` stays makes a line naming `` `hooks` `` a hit;
- no commit yet: all files new, `none` for `Diff` and hits, exit 0; outside git: exit 2 with
  one stderr line; a doc line with non-ASCII text prints with exit 0 when stdout is a pipe.

`tests/test_snapshot.py` (AC-6, AC-7): with stale hits in `README.md` and
`skills/x/SKILL.md`, an edit to `README.md` passes compare, an edit to `skills/x/SKILL.md` or
`app/a.py` exits 1; with no hits, `README.md` still exits 1 (the existing parametrized case). In
`test_only_doc_shaped_hit_files_may_be_edited` the `("AGENTS.md", 0)` row becomes
`("AGENTS.md", 1)`, and rows `("CLAUDE.md", 1)` and `("docs/CLAUDE.md", 1)` are added.
`tests/test_review_scope.py` (AC-2): two new files equal to each other and to a file at `HEAD`
are both `copy of <path> at HEAD`; a new `package-lock.json` equal to a file at `HEAD` is
listed `lockfile`.
`test_commit_allows_exactly_its_three_script_commands` also checks the exact `review_scope.py`
command for Bash and PowerShell in `allowed-tools` and in the body.

The prompt wording (step 2's condition, the `Left:` line, `List only` in the rules-reviewer) is
checked by the evals, not by string tests.

## Verification

- `ruff check .`, `pytest`, `claude plugin validate --strict .` and `... plugins/agentic-sdlc`;
  `wsl -d Ubuntu -- bash scripts/linux_check.sh` before the commit (the tests run git).
- skill-creator eval loop on the three cases above, Sonnet, local only.
- Live run (AC-9), headless and local, in one fresh clone with one run whose stream-json trace
  is kept (an earlier run in the same clone would already have fixed the planted line): `git
  clone` of this repo into a scratch folder, then
  `git checkout -q 5c2b3a3` and `git reset -q 5c2b3a3^` there (the work tree is step 4b with
  nothing staged, so the `plan_check.py` move is a delete plus an untracked copy), plus two
  planted lines naming `skills/dev/scripts/plan_check.py`: one in `README.md`, one in a past
  entry of `docs/verification-log.md`. Create the dev venv there as `AGENTS.md` Commands says,
  so the verifier's checks can pass. Run `/agentic-sdlc:commit` there with `--plugin-dir` of
  the built plugin, to Gate 2, with `--output-format stream-json` so the agents' Read calls can
  be checked. Log, as a new `docs/verification-log.md` entry, the `List only` count, the Read
  check, the README fix, the `Left:` line, the rules-reviewer's tokens for information, and the
  path of the kept trace file.

## Coverage

| Id | Change | Test |
|---|---|---|
| AC-1 | `review_scope.py` new-file listing | `test_review_scope.py`: untracked and staged added files read in full |
| AC-2 | `review_scope.py` list-only rules | `test_review_scope.py`: copies, unstaged rename, lockfile, NUL, modified lockfile, a HEAD match over a new-file match, a lockfile over a copy |
| AC-3 | `review_scope.py` diff section | `test_review_scope.py`: modified file in diff, added file not, deletion header only |
| AC-4 | `review_scope.py` `stale_doc_hits` | `test_review_scope.py`: path suffix, shared suffix, skill name forms, existing agent, plans skipped, hook config and README not components |
| AC-5 | `review_scope.py` error, no-commit and encoding paths | `test_review_scope.py`: no commit, outside git, non-ASCII line to a pipe |
| AC-6 | `review_scope.may_edit`, `snapshot.py` `may_edit` list | `test_snapshot.py`: README hit allowed; SKILL.md, AGENTS.md and CLAUDE.md hits and other paths exit 1 |
| AC-7 | `commit/SKILL.md` steps 1, 2, 4, 5, 6 and `allowed-tools` | `test_snapshot.py` allowed-tools check; evals `no-hits`, `stale-skill-name` |
| AC-8 | `docs-updater.md`, `rules-reviewer.md` | evals `stale-skill-name`, `copies-and-lockfile`; live run |
| AC-9 | the whole change | live run on step 4b, logged in `docs/verification-log.md` |

## Risks

- A stale line that names an old thing in other words (prose, or a name changed only in
  frontmatter) is not found; the rules-reviewer still reads the diff and the hits. The search
  finds what git can see was removed.
- Hook scripts kept outside `hooks/` (the plugins reference keeps them in `scripts/`) and
  agents in subfolders of `agents/` get no name search; their removed path suffix is still
  searched.
- A big authored file that is not a copy, lockfile or binary (a fixture set or a generated
  report, say) is still read in full.
- The docs-updater may misjudge a doc as a reference doc and edit a log line; `snapshot.py`
  limits it to doc-shaped hit files other than `AGENTS.md` and `CLAUDE.md`, and Gate 2 shows
  every changed doc with its reason.
- A repo that declares a reference doc outside a `README.md`, the root and `docs/` (say
  `guide/intro.md`): its hit is left under `Left:` as "outside the commit guard", so the
  rules-reviewer and Gate 2 show it and the person fixes it by hand. The guard stays path-based
  because a script cannot read a repo's prose rules. If the docs-updater edits it anyway,
  `compare` exits 1 naming the path and the commit stops.
- Section-by-position matching depends on `git diff` and `--name-status` sharing one order; a
  count mismatch exits 2, and a test with several files of each kind covers the order.
- Undo: revert the commit; the skill goes back to the raw diff and the flows-only docs-updater.
