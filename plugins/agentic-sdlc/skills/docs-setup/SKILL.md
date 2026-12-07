---
name: docs-setup
description: Writes a repo's docs from its code - one flow doc per user flow (each listing its files), docs/architecture.md, a docs index and, for a UI, a design brief - and installs the git check that makes flow docs change with the code. Use when asked to set up, bootstrap or generate project docs or flow docs, or when the audit reports DOC-2. Never commits and never overwrites a doc.
allowed-tools: Read, Glob, Grep, Bash(mkdir -p scripts), Bash(cp "${CLAUDE_SKILL_DIR}/scripts/docs_check.py" scripts/docs_check.py)
---

# Set up docs that stay current

Work in the current directory, which must be the repo root. The formats and the subagent prompt
are in [reference.md](reference.md); read it first. You write new files under `docs/`, plus
`scripts/docs_check.py` and `.pre-commit-config.yaml` after asking. You never edit code, never
overwrite or rewrite an existing doc, and never commit.

## 0. Already set up?

Glob `docs/flows/*.md`. If any exist, the docs are already there: skip to Install the check and only
re-copy the check script (this is how the audit's DOC-2 is fixed), then report.

## 1. Read the repo

Read `README.md`, `AGENTS.md`, `CLAUDE.md` and any existing docs index (`docs/INDEX.md` or
`docs/README.md`). Find the entry points: route or URL definitions, page components, CLI
commands, the app's main module. From them, list the user flows: for each, a kebab-case name, one
line on who does what, the roles, and the entry files.

## 2. Confirm the flow list

Show the list as a numbered table. Then ask with `AskUserQuestion` whether to write these flow
docs, with "Write all of them" as the first option. Apply any change the user asks for (merge,
split, drop, rename, add) and show the final list before going on.

## 3. Explore each flow, then write the docs

Send one Explore subagent per flow, all in a single message so they run in parallel, using the
prompt in reference.md. Then write, from their reports and your own reading:

- `docs/flows/<name>.md` for each flow, in the reference format. Check every `## Files` path
  exists (Glob) before writing it.
- `docs/architecture.md`.
- the index: add the new docs to the existing `docs/INDEX.md` or `docs/README.md`, or create
  `docs/README.md`.

Before each write, Glob the path: if the file exists, do not touch it; name it in the report.

## 4. Design brief

Ask with `AskUserQuestion` whether the app has a UI. If it does, draft `docs/design-brief.md`
in the reference format, pointing to where the design values live, and tell the user it is
theirs from now on: after the first draft, agents change it only when the human asks; the
docs-updater does not touch it.

## 5. Install the check

The check is a git `commit-msg` hook run by pre-commit, with no Claude in it: it blocks a commit
that changes a file a flow doc lists unless that flow doc is staged too, or the message has a
`Docs-checked: <reason>` line. Ask with `AskUserQuestion` before each of these two writes.

1. Copy the script byte for byte. Run each command alone with the Bash tool, exactly as
   written (other forms and the PowerShell tool are not pre-approved), and never recreate the
   file with Read and Write:

   ```
   mkdir -p scripts
   ```
   ```
   cp "${CLAUDE_SKILL_DIR}/scripts/docs_check.py" scripts/docs_check.py
   ```

2. `.pre-commit-config.yaml` (skip on a re-run that found it already runs
   `scripts/docs_check.py`): with none, write it from
   `${CLAUDE_SKILL_DIR}/../../templates/pre-commit-config.yaml.template`. With one, keep
   everything in it and add the template's `docs-check` hook under a `repo: local` entry, plus
   `commit-msg` in `default_install_hook_types` (add the key with `[pre-commit, commit-msg]` if
   it is missing).

3. Find pre-commit. Glob `.venv/Scripts/pre-commit*` and `.venv/bin/pre-commit`, and Grep the
   repo's dev dependency list (`requirements-dev.txt`, the dev group in `pyproject.toml`) for
   `pre-commit`. If neither finds it, it is not set up for this repo: recommend adding
   `pre-commit` to that dev dependency list, so the repo's tooling stays in one place, and give
   `pipx install pre-commit` as the alternative for a repo with no such list. Say which you
   found; never install it yourself.

Then tell the user to run `pre-commit install` themselves (from the venv, e.g.
`.venv/Scripts/pre-commit install`, when that is where it lives); its first commit downloads the
hook tools, such as gitleaks. If `git config --get core.hooksPath` prints anything, they must
unset it first (`git config --unset core.hooksPath`): pre-commit refuses to install while it is
set.

## 6. Report

- Files written, and files that already existed and were left alone.
- Every item marked "(unverified)", with its flow doc.
- Where pre-commit was found, or how to add it (the pre-commit search under Install the check), and that the install line in
  `AGENTS.md` (Commands) should end with the hook install, e.g. `.venv/Scripts/pre-commit install`.
- Next steps: review the docs, run `pre-commit install`, then commit with `/agentic-sdlc:commit`
  (from then on, its docs-updater step keeps the flow docs current).
