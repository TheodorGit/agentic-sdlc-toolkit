---
name: ship
description: Commit the current change after the repo's checks pass and its written rules are reviewed, with a human approving the exact files and message before the commit. Never pushes. Use when a change is ready to commit.
argument-hint: "[what the change does, used for the commit message]"
disable-model-invocation: true
---

# Ship a change: checks, rules review, human approval, commit

There are two human gates. Gate 2: nothing is committed until the human approves the
summary. Gate 3: nothing is ever pushed by this skill. Stop at the first failing step and
report why; do not work around a failure.

## 1. Collect the change

Run `git status --porcelain=v1 --branch --untracked-files=all` from the repo root.

- Stop if the first line says `HEAD (no branch)` (detached HEAD) or if no file is listed.
- Build the **add-list**: every modified, added, deleted, renamed (both paths) and untracked
  path. Git-ignored files do not appear, so they are already out.
- Leave out junk even when it is not ignored, and list it as excluded: `*.stackdump`,
  `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.ruff_cache/`, `.DS_Store`, `Thumbs.db`,
  editor swap files. Leave out anything that looks like a secret (`.env`, `*.pem`, `*.key`,
  `credentials*`) and name it as a blocker.
- Run `git diff HEAD` for the tracked changes. If the repo has no commit yet, there is no
  diff; the reviewer reads the files in the add-list instead.

## 2. Run the checks (verifier)

Delegate to the `agentic-sdlc:verifier` agent. It does not see this conversation, so tell
it: the repo root path; "run this repository's documented checks and report in your output
shape"; "do not commit, push or edit anything".

Any `RESULT: FAIL` stops the skill. Show its failure lines verbatim.

## 3. Review against the written rules (rules-reviewer)

Delegate to the `agentic-sdlc:rules-reviewer` agent. Give it:

- the repo root path and what the change is for (`$ARGUMENTS` if given, else your summary);
- the full `git diff HEAD` output;
- the untracked paths from the add-list, saying they are new files it must read in full,
  because `git diff` does not show them.

`VERDICT: VIOLATIONS` stops the skill. Show the findings. `COMPLIANT WITH NOTES` goes on to
Gate 2 with the notes shown.

## 4. Draft the commit message

Follow the repo's own commit rules from `CLAUDE.md` and `AGENTS.md` (format, length,
characters, trailers). Where they say nothing: one imperative subject line under 72
characters, ASCII only. Base it on `$ARGUMENTS` when given.

## 5. Gate 2: ask for approval, then end your turn

Show, in this order:

1. **Branch** and **add-list** (exact paths), then excluded paths with the reason.
2. **Checks:** the verifier's table.
3. **Rules review:** the verdict and any notes.
4. **Commit message**, exactly as it will be passed to `git commit -m`.

Ask the human to approve or change it. End the turn there. Never commit in the same turn as
this summary.

## 6. Commit, only after approval

On an explicit approval in the human's next message:

```
git add -- <every path in the add-list>
git commit -m "<approved message>"
```

If anything in the repo changed since the summary (`git status` differs), go back to step 1.
If a hook or permission rule blocks the commit, report it; do not retry in another form.
Show `git log -1 --stat` afterwards.

## 7. Gate 3: never push

Do not run `git push`. Print the command the human would run (for example
`git push -u origin <branch>`) and say pushing needs their go.
