---
name: small-change
description: Plans a small fix or change - a typo, a bug in one function, a renamed label, a tweak to a message, any change that might touch only a few files. Checks it against size limits, writes a short plan in docs/plans/, has plan-reviewer review it and stops at Gate 1, where the person approves by typing /agentic-sdlc:build-change <plan path>; the build and /agentic-sdlc:commit follow. Use for any fix or change that might be small, even when the user does not say "small change"; the size check sends anything bigger to plan-change. Not for a step of a change already in progress or of a planned change. Never edits app code and never commits.
argument-hint: "[what to change or fix]"
model: opus
allowed-tools: Read, Glob, Grep, Bash(git status --porcelain), PowerShell(git status --porcelain), Bash(python "${CLAUDE_SKILL_DIR}/scripts/size_check.py" *), Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/size_check.py" *), PowerShell(python "${CLAUDE_SKILL_DIR}/scripts/size_check.py" *), PowerShell(python3 "${CLAUDE_SKILL_DIR}/scripts/size_check.py" *), Bash(python "${CLAUDE_PLUGIN_ROOT}/skills/plan-change/scripts/plan_check.py" *), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/skills/plan-change/scripts/plan_check.py" *), PowerShell(python "${CLAUDE_PLUGIN_ROOT}/skills/plan-change/scripts/plan_check.py" *), PowerShell(python3 "${CLAUDE_PLUGIN_ROOT}/skills/plan-change/scripts/plan_check.py" *)
hooks:
  PreToolUse:
    - matcher: "Write|Edit|NotebookEdit"
      hooks:
        - type: command
          command: python "${CLAUDE_PLUGIN_ROOT}/hooks/plan_approval.py"
---

# Plan a small change, or send it to a full plan

A one-line fix should not need a spec or a long plan, but the design should still be seen
before the code is written. This skill is the short path: it measures the change, writes a
short plan, has an independent reviewer check it and stops for the person's approval. The
build is `/agentic-sdlc:build-change`, which only the person can start; committing stays with
`/agentic-sdlc:commit`, so the docs check, the rules review and the human approval still happen.

**Gate 1 is held by a hook.** From now until `/clear`, `plan_approval.py` denies every Write,
Edit and NotebookEdit inside the repo outside `docs/plans/` until the person types
`/agentic-sdlc:build-change <plan path>` as its own message. When a write is denied, say so and
stop; do not look for another way to write the file (a shell command, another tool).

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

## 3. Verdict, before the plan

Write the verdict as your next message, before any plan file. One line:

- **Small:** `Small change: <n> code files, ~<n> lines, no always-too-big item.` Go to Write the short plan.
- **Unsure:** a count within 20% of a limit, a count you cannot estimate without much more
  reading, an always-too-big item that might apply, or a request that leaves a choice about
  behaviour open. A wrong guess costs a plan, so ask the user, with the choices "Short plan"
  and "Full plan (plan-change)". A request that leaves one behaviour choice open gets that
  question; one that leaves more than one is not small.
- **Too big:** `Too big for a small change: <reason>.` Then load `agentic-sdlc:plan-change` with
  the Skill tool, passing the request, and follow it from there. Offer no slices and write
  nothing yourself.

## 4. Write the short plan

Write the plan with Write to `docs/plans/<slug>.md`: a slug of at most 5 lowercase words joined
by `-`; if that file exists, add `-2`, then `-3`. Do not use plan mode: it picks its own file
name and has its own approval step, and Gate 1 below is this skill's. The first line is the
verdict line from Verdict, before the plan. Then, in this order, with each section as short as the change allows:

- `## Problem`: what is wrong now, with evidence (file and line, or what the user sees).
- `## Sources`, when the repo's rules ask plans to cite their sources (a fix: `None: a fix`).
- `## Goal`: what changes, and what done means.
- `## Acceptance criteria`: `- AC-1: ...`, each one checkable by a test or a person without
  asking anyone.
- `## Changes`: the files to change and what changes in each.
- `## Tests`: the tests the author writes, each naming what it covers, at the level the
  behaviour lives. A fix adds or updates a test that would have caught the bug when the repo
  has tests. No QA session follows a small change by default, so write no `QA:` entry.
- `## Coverage`: one row per `AC-n`: `| AC-1 | <the change that meets it> | <the test that checks it> |`.

Hold the design to the engineering standard, `${CLAUDE_PLUGIN_ROOT}/skills/dev/reference.md`,
when `/agentic-sdlc:dev` did not already load it; the repo's `AGENTS.md` and `CLAUDE.md` win
where they differ. The smallest change that meets the criteria; surrounding code you would
tidy stays out of it.

Then run this alone, exactly as written, and fix every line it prints until it prints nothing:

```
python "${CLAUDE_PLUGIN_ROOT}/skills/plan-change/scripts/plan_check.py" <plan path>
```

## 5. Review

Delegate to the `agentic-sdlc:plan-reviewer` agent with the plan path. It has not seen this
conversation, which is the point. Show its findings in chat as it gave them, check each one
against the repo and its rules, and fold in only what breaks a criterion, a rule, correctness or
the engineering standard; say why for each finding you do not take. Run `plan_check.py` again
after any change. On `VERDICT: REVISE`, review the revised plan once more.

## 6. Gate 1: ask for approval, then end your turn

Show the plan path, the verdict line, the reviewer's verdict with what you did about each
finding, and the plan in two or three lines. End with this line, the plan path filled in, and
end the turn:

`Approve by typing, as its own message: /agentic-sdlc:build-change <plan path>. To change the plan, say what to change.`

Never start the build yourself and never edit app code: the hook blocks it, and a "yes" in chat
is not the approval. When the person asks for changes, revise the plan, run `plan_check.py` and
show Gate 1 again.

Do not run `git add`, `git commit` or `git push`: `/agentic-sdlc:commit` is the one path to a
commit, so every change gets the same docs check, rules review and human approval.
