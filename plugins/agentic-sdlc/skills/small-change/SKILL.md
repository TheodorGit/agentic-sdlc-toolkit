---
name: small-change
description: Makes a small, clearly bounded change or fix without a spec or plan. Checks it against size limits first, splits anything bigger, runs the repo's local checks and hands off to /agentic-sdlc:commit; never commits. Use when the user asks for a small change or fix, such as a typo, a one-function bug fix or a renamed label, even when they do not say "small change". Not for a step of a change already in progress or of a planned change. When it is not clear the change is small, ask the user before starting.
argument-hint: "[what to change or fix]"
model: opus
allowed-tools: Read, Glob, Grep, Bash(git status --porcelain), PowerShell(git status --porcelain), Bash(python "${CLAUDE_SKILL_DIR}/scripts/size_check.py" *), Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/size_check.py" *), PowerShell(python "${CLAUDE_SKILL_DIR}/scripts/size_check.py" *), PowerShell(python3 "${CLAUDE_SKILL_DIR}/scripts/size_check.py" *)
---

# Make a small change, or say why it is not small

A one-line fix should not need a spec, a plan and a plan review, but it still needs the size
check, the repo's checks and a reviewed commit. This skill is that short path. It edits,
checks and reports; committing stays with `/agentic-sdlc:commit`, so the docs check, the rules
review and the human approval still happen.

`scripts/size_check.py` measures the change for you. It prints the limits, the code files
and changed lines, any path that is always too big, and a verdict; it exits 0 within the
limits, 1 over them, 2 when it cannot measure.

Run every command in this skill on its own, exactly as written here (use `python3` if
`python` is not found): one command per call, not joined with `;` or `&&`, not piped, and no
`echo $?` after it. Only these exact forms are pre-approved, so a joined or piped command
stops for a permission prompt, and in a headless run it is refused. The tool result already
shows the output and the exit code.

## What counts as small

- At most **3 code files** changed or created and at most **100 changed lines** (added plus
  removed), unless the repo's `AGENTS.md` sets its own `Small change limit:`; the script reads
  that line. Tests are not code files but their lines count; docs (`*.md`, `docs/`) count for
  neither.
- **Always too big**, whatever the size, because each needs a design decision someone should
  see before the code: a new or upgraded dependency; a database schema, migration or stored
  data format; auth, permissions, secrets or security settings; a public interface added,
  removed or changed in shape (API endpoint, CLI command or flag, config key, a function other
  modules or repos call); a new screen, route or user flow; deleting or moving files; CI, build
  or deploy configuration. The script catches the ones git can see; the rest are your call.

## 1. Request and limits

If `$ARGUMENTS` is empty, ask what to change. Run
`python "${CLAUDE_SKILL_DIR}/scripts/size_check.py"` and take the limits from its first line,
so your estimate and the final measurement use the same numbers. Read `AGENTS.md` and
`CLAUDE.md` for the repo's rules and its Commands section.

Run `git status --porcelain`. Changes already in the tree would ride along into the commit,
because the commit skill commits the whole tree, so ask before going on, with the choices "Continue
anyway" and "Stop". On "Continue anyway", run
`python "${CLAUDE_SKILL_DIR}/scripts/size_check.py" --save-baseline` so those changes do not
count against this one. On a clean tree, run
`python "${CLAUDE_SKILL_DIR}/scripts/size_check.py" --clear-baseline` so an old record never
counts.

## 2. Find the code

Find and read the files the change touches with Grep, Glob and Read, and the flow doc for
them when `docs/flows/` exists. Work in this conversation; a subagent would hide what you
read from the verdict.

## 3. Verdict, before any edit

Write the verdict as your next message, before any Edit or Write. It is the user's chance to
stop a change that is not small, and that chance is gone once the file is changed, so a
verdict that first appears in the final report does not count. One line:

- **Small:** `Small change: <n> code files, ~<n> lines, no always-too-big item.` Go to Make the change.
- **Unsure:** a count within 20% of a limit, a count you cannot estimate without much more
  reading, an always-too-big item that might apply, or a request that leaves a choice about
  behaviour open. A wrong guess costs a revert, so ask the user, with the choices "Do it as a
  small change", "Split it" and "Full cycle (/agentic-sdlc:dev)". A request that leaves one
  behaviour choice open gets that question; one that leaves more than one is not small.
- **Too big:** `Too big for a small change: <reason>.` Then offer up to 4 slices, but only
  slices that are small changes themselves: each shippable on its own, within the limits, and
  touching no always-too-big item, with its files and estimated size. A slice that still needs
  a schema, auth or a new interface decided first is not one the user can take now, so leave
  it out rather than list it with a warning. When no slice qualifies, offer none and say in
  one sentence why, then give only the `Later:` line. End with
  `Later: <the bigger change> - start it with /agentic-sdlc:dev <topic>`. Ask which slice to
  do now only when you offered at least one. Write nothing to disk on this path.

## 4. Make the change

With the small verdict written, read the engineering standard,
`${CLAUDE_PLUGIN_ROOT}/skills/dev/reference.md`, when `/agentic-sdlc:dev` did not already load
it; the repo's `AGENTS.md` and `CLAUDE.md` win where they differ. Then make the smallest edit
that does it. Leave surrounding code alone, even code you would tidy:
unrelated edits make the change bigger and harder to review. When the repo has tests, a fix
adds or updates a test that would have caught the bug.

## 5. Measure

Run `python "${CLAUDE_SKILL_DIR}/scripts/size_check.py"` and show its output. Exit 1 means
the real change went over a limit or touched an always-too-big path: stop and ask whether to
keep the edit and treat it as a full change, or stop there. Do not revert on your own; the
user may want the edit. Exit 2 means it could not measure: say why and stop.

## 6. Run the local checks

Run each check the repo's Commands section lists (tests, lint, type checks), one command at a
time and unpiped, so each exit code is the check's own. On a failure, stop: show the failing
lines. Fixing it here would turn a small change into an open-ended one. When the repo
documents no local checks, say that this is a gap in its SDLC and go on.

## 7. Report

Give the verdict line, the files changed, the size check's numbers, and a table of the checks
(command, exit code, summary line). End with:

`Next: run /agentic-sdlc:commit <one-line summary>.`

Do not run `git add`, `git commit` or `git push`: the commit skill is the one path to a commit, so every
change gets the same docs check, rules review and human approval.
