---
name: commit
description: Commits the current change after the docs are updated, the repo's checks pass and its written rules are reviewed, with a human approving the exact files and message before the commit. Never pushes. Use when a change is ready to commit.
argument-hint: "[what the change does, used for the commit message]"
disable-model-invocation: true
allowed-tools: Bash(python "${CLAUDE_SKILL_DIR}/scripts/snapshot.py" save), Bash(python "${CLAUDE_SKILL_DIR}/scripts/snapshot.py" compare), PowerShell(python "${CLAUDE_SKILL_DIR}/scripts/snapshot.py" save), PowerShell(python "${CLAUDE_SKILL_DIR}/scripts/snapshot.py" compare), Bash(python "${CLAUDE_SKILL_DIR}/scripts/review_scope.py"), PowerShell(python "${CLAUDE_SKILL_DIR}/scripts/review_scope.py")
---

# Commit a change: docs, checks, rules review, human approval, commit

There are two human gates. Gate 2: nothing is committed until the human approves the
summary. Gate 3: nothing is ever pushed by this skill. Stop at the first failing step and
report why; do not work around a failure.

## 1. Collect the change

Run `git status --porcelain=v1 --branch --untracked-files=all` from the repo root.

- Stop if the first line says `HEAD (no branch)` (detached HEAD) or if no file is listed.
- Build the **add-list**: every modified, added, deleted, renamed and untracked path.
  Git-ignored files do not appear, so they are already out. For a rename already staged
  (`R` in the index column, `R  old -> new`), only the new path goes in: git has already
  staged the old path's removal, and `git add` refuses a path that is in neither the work
  tree nor the index, which fails the whole add.
- Leave out junk even when it is not ignored, and list it as excluded: `*.stackdump`,
  `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.ruff_cache/`, `.DS_Store`, `Thumbs.db`,
  editor swap files. Leave out anything that looks like a secret (`.env`, `*.pem`, `*.key`,
  `credentials*`) and name it as a blocker.
- Build the **scope** the agents read, instead of the raw `git diff HEAD`. Run it alone, from the
  repo root, exactly as written, and keep its whole output:

  ```
  python "${CLAUDE_SKILL_DIR}/scripts/review_scope.py"
  ```

  It lists the new files to `Read in full`; the `List only` paths (copies of other files, lockfiles,
  binaries), which nobody opens; the `Stale-doc hits`, lines in docs outside the change that name
  a path or a skill, agent, command or hook the change removed; and the `Diff` of the modified,
  renamed and deleted files. If `python` is not found, use `python3`. Exit 2 is an error: stop and
  show it.

## 2. Update the docs (docs-updater)

Only when `docs/flows/` exists or the scope's `Stale-doc hits` is not `none`. Otherwise say "no
docs/flows and no stale-doc hits; `/agentic-sdlc:docs-setup` starts the flow docs" and go to
step 3.

1. Save a snapshot of the work tree (it hashes every non-ignored file and keeps the result in
   the system temp folder; nothing in the repo changes). Run it alone, from the repo root,
   exactly as written:

   ```
   python "${CLAUDE_SKILL_DIR}/scripts/snapshot.py" save
   ```

2. Delegate to the `agentic-sdlc:docs-updater` agent. Give it the repo root and the whole scope.
3. Compare, run alone and exactly as written:

   ```
   python "${CLAUDE_SKILL_DIR}/scripts/snapshot.py" compare
   ```

   It prints the docs that changed. Exit 1 means a path changed outside `docs/flows/`,
   `docs/architecture.md`, the docs index and the stale-doc hit files that are a `README.md` or
   a markdown file at the root or under `docs/`, never `AGENTS.md` or `CLAUDE.md` (code, skill and
   agent files, rules files, `docs/design-brief.md`, `docs/plans/`, `docs/spec/`): stop the skill, name each path it printed and tell the human to
   revert it.
   Exit 2 is an error: stop and show it. If `python` is not found, use `python3` in both
   commands. If either command asks for approval, that is expected after a subagent has run:
   ask the human to approve it.
4. Keep the agent's last three lines (`Read: ...`, then `Docs: changed ...` or
   `Docs: no change - <reason>`, then `Left: ...`) for Gate 2.
   If it changed files, go back to step 1 to rebuild the add-list and the scope, without running
   the docs-updater again.

## 3. Run the checks (verifier)

Delegate to the `agentic-sdlc:verifier` agent. It does not see this conversation, so tell
it: the repo root path; "run this repository's documented checks and report in your output
shape"; "do not commit, push or edit anything".

Any `RESULT: FAIL` stops the skill. Show its failure lines verbatim.

## 4. Review against the written rules (rules-reviewer)

Delegate to the `agentic-sdlc:rules-reviewer` agent. Give it:

- the repo root path and what the change is for (`$ARGUMENTS` if given, else your summary);
- the whole scope from step 1, rebuilt if step 2 changed files. It has no separate list of new
  files: `Read in full` names them, because `git diff` does not show them.

`VERDICT: VIOLATIONS` stops the skill. Show the findings. `COMPLIANT WITH NOTES` goes on to
Gate 2 with the notes shown.

## 5. Draft the commit message

Follow the repo's own commit rules from `CLAUDE.md` and `AGENTS.md` (format, length,
characters, trailers). Where they say nothing: one imperative subject line under 72
characters, ASCII only. Base it on `$ARGUMENTS` when given. Add a trailer (such as
`Co-Authored-By:`) only when the repo's rules, the human or Claude Code's own commit
attribution guidance for this session ask for one; never on your own.

When `docs/flows/` exists, step 2 ran and the add-list holds no file under `docs/flows/`, the
message gets a
second paragraph, `Docs-checked: <reason>`, so the repo's docs check accepts the commit. The
reason is the last docs-updater run's "no change" reason, or
`flow docs unchanged; docs-updater changed <paths>` when a run changed only other docs.
Decide this from the add-list, not from the last run alone: after a loop-back the last run
may report no change while the commit stages flow docs an earlier run changed.

## 6. Gate 2: ask for approval, then end your turn

Show, in this order:

1. **Branch** and **add-list** (exact paths), then excluded paths with the reason.
2. **Plans:** always shown. Each `docs/plans/` path in the add-list on its own line. Then
   search those files with Grep, case-insensitive, for home folder paths (pattern
   `[a-z]:[\\/]users[\\/]|/home/|/users/|~[\\/]|\$home|%userprofile%`) and list each hit as
   `path:line: text`, or write `no home folder paths found`. With no plan in the add-list,
   write `Plans: none`.
3. **Docs:** the docs every docs-updater run in this run changed, each with its reason, or
   the "no change" reason; the `Left:` line (stale-doc hits it did not fix; the rules-reviewer
   saw them); then the `Docs-checked:` line if step 5 added one. Skip when step 2 did not run.
4. **Checks:** the verifier's table.
5. **Rules review:** the verdict and any notes.
6. **Commit message**, exactly as it will be passed to `git commit`.

Ask the human to approve or change it. End the turn there. Never commit in the same turn as
this summary.

## 7. Commit, only after approval

On an explicit approval in the human's next message, run these as two separate commands, never
joined with `;` or `&&`:

1. `git add -- <every path in the add-list>` on its own. If it exits non-zero, stop: show
   its output and commit nothing. Never run `git commit` after a failed `git add`: the commit
   would hold only what was staged before, not the approved change.
2. `git commit -m "<approved subject>"`.

With a `Docs-checked:` line, pass it as a second `-m`:
`git commit -m "<approved subject>" -m "Docs-checked: <reason>"`.

If anything in the repo changed since the summary (`git status` differs), go back to step 1;
run the docs-updater again only if a path outside `docs/` changed.
If a hook or permission rule blocks the commit, report it; do not retry in another form.
Show `git log -1 --stat` afterwards.

## 8. Gate 3: never push

Do not run `git push`. Print the command the human would run (for example
`git push -u origin <branch>`) and say pushing needs their go. Then print:
`Before pushing, run /security-review (it reviews the branch against origin/HEAD; if it fails
with "ambiguous argument 'origin/HEAD...'", run git remote set-head origin <default branch>
once, then retry).` Run no command for this step.
