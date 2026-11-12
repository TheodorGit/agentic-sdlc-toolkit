# Agent team run: the plugin's guard hooks

An in-process Claude Code agent team wrote two of the plugin's hooks (`commit_rules.py`,
`lint_on_edit.py`) and their tests, gated by a third hook (`team_gate.py`) that the lead built and
proved before any teammate existed. Run on 2026-11-11, wrapped up on 2026-11-12.

Raw record: [agent-team-run/live-checks.md](agent-team-run/live-checks.md) (the lead's log, every
result verbatim), [agent-team-run/kickoff.md](agent-team-run/kickoff.md) (the lead's instructions),
[agent-team-run/evidence/](agent-team-run/evidence/) (one file per completed task). The contract
the team built from is [hooks-spec.md](hooks-spec.md).

## Setup

- Lead session started from a new terminal in the repo root with the plugin loaded from its folder
  (`--plugin-dir plugins/agentic-sdlc`) and the scratch repo added with `--add-dir`.
- Env, passed through `--settings` `env` (teammates do not inherit variables exported in the shell):
  - `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` turns teams on.
  - `CLAUDE_CODE_ENABLE_TODO_TOOLS=1`: the Task tools (`TaskCreate`, `TaskUpdate`, ...) are off by
    default on newer models. The first launch without it had no task tools and stopped.
  - `AGENTIC_SDLC_TEAM_GATE=1` turns the gate on. Without it `team_gate.py` exits 0, so the plugin
    does not block ordinary task lists in other repos.
- Permission mode: auto at launch, switched to acceptEdits mid-run (see Problems).
- Session-only rules in the git-ignored `.claude/settings.local.json`: deny `Edit` on `team_gate.py`,
  `tests/test_team_gate.py` and `.claude/settings*.json`; allow only the exact pytest and ruff
  commands.
- All live commit checks ran in a scratch git repo outside this repo.

## Roles and file ownership

| Agent | Type | Owns |
|---|---|---|
| lead | main session | the task graph, `live-checks.md`, `hooks.json` (T6), acceptance of every task |
| hook-author | general teammate | `hooks/commit_rules.py`, `hooks/lint_on_edit.py` |
| test-author | general teammate | `tests/test_hooks.py`; wrote from the spec only, did not read the hooks until T4 |
| reviewer | `agentic-sdlc:rules-reviewer` | nothing; read-only |

## Task graph and ID mapping

| Label | Task id | Subject | Owner | Blocked by |
|---|---|---|---|---|
| probe | 1 | gate-probe | lead | |
| T1 | 2 | Write commit_rules.py and lint_on_edit.py | hook-author | |
| T2 | 3 | Write tests/test_hooks.py | test-author | |
| T3 | 4 | Run test_hooks.py and fix hook bugs | hook-author | 2, 3 |
| T4 | 5 | Fix test bugs found in T3 | test-author | 2, 3 |
| T5 | 6 | Review hooks and tests against repo rules | reviewer | 4, 5 |
| T6 | 7 | Wire PreToolUse and PostToolUse in hooks.json | lead | 6 |

T1 and T2 ran in parallel from the spec. The lead accepted a task only after re-running its
evidence command itself.

## The gate

`team_gate.py` (TaskCompleted) refuses a completion until
`docs/agent-team-run/evidence/task-<id>.md` exists with `Task:` (the exact subject), `Command:`,
`Exit code: 0` and a non-empty `Output:` block.

Proof, before any teammate existed (task 1, `gate-probe`):
1. Completed with no evidence file: **blocked**. The message named
   `docs/agent-team-run/evidence/task-1.md` and the format; `TaskGet` still showed `pending`.
2. Completed after writing correct evidence (`pytest -q tests/test_team_gate.py`, exit 0):
   **passed**. The probe evidence was then deleted.

It also fired for teammates' tasks during the run (task 2 five times, task 6 twice), each time
naming the missing file.

### What the gate cannot see

The gate checks that evidence is **named**, not that it is **true**. A teammate could write a
`Command:` it never ran and paste invented output. Two things covered that gap in this run:
- The lead re-ran every evidence command before accepting. This caught a real problem: T3's
  evidence said 48 passed, but the lead's re-run hit a `SyntaxError` because test-author had edited
  the test file one second earlier while working on T4.
- Hashes of the T1-T4 files were taken before the review (T5) and re-checked after it, and the
  gate's own files were hashed in Block 1 and re-checked at wrap-up. All unchanged.

## What the hooks blocked (live, after `/reload-plugins`)

Each check ran once by the lead and once by test-author, in the scratch repo.

| Check | Tool | Lead | test-author |
|---|---|---|---|
| `git commit --allow-empty -m "Bad <U+2014> subject"` | Bash | blocked | blocked |
| same | PowerShell | blocked | blocked |
| `git commit --allow-empty -m "Clean subject"` | Bash | committed | committed |
| Write `lint_probe.py` = `import os` | Write | F401 fed back | F401 fed back |

The scratch repo's log afterwards held only the two clean commits, and this repo's log was unchanged.

Other live results:
- The reviewer, spawned as a teammate, was asked to create a file in the scratch repo and could not:
  it had Read, Grep, Glob plus the team's task and message tools, and no write tool.
- T5 verdict: COMPLIANT WITH NOTES (14 rules, 2 Minor). Both notes were fixed at wrap-up: the subject
  rule no longer skips a whole message that contains `$(` or a backtick (only the text inside the
  substitution is ignored), the parser's extras are now in the spec, and `--trailer` values are
  read and held to the ASCII rule.
- At wrap-up, `lint_on_edit` fired in the lead's own session: an intermediate edit of
  `commit_rules.py` left a name undefined and the hook reported `F821` before the next edit.

## Problems and what they teach

1. **Auto mode refused a write with "no verdict".** hook-author's first Write of `commit_rules.py`
   failed: the server-side auto-mode classifier skipped the action and auto mode treats that as a
   hard refusal. An exact-path `Edit(...)` allow rule did not help on the one permitted retry. The
   same text was delivered intact by message and wrote fine under acceptEdits, so it was the
   classifier, not the content. Teammates start in the lead's mode at spawn, so the fix was to switch
   the lead to acceptEdits, shut down hook-author and spawn a fresh one with the draft. Teammates
   followed the rule "never work around a denial" and stopped instead of trying another route.
2. **The gate loops on idle teammates.** `TaskCompleted` also fires when a teammate goes idle while
   holding an `in_progress` task. With no evidence yet, each idle re-blocked and re-woke the
   teammate: five times for hook-author, twice for the reviewer. A teammate that has to wait should
   set its task back to `pending`; a task the lead will complete for a teammate should stay pending
   or be owned by the lead until the evidence exists.
3. **Task tools are off by default on newer models,** and `claude -p` has no task tools at all, so
   the gate cannot be proven headless. The proof moved into the team session as pre-agreed.
4. **A reviewer teammate has more tools than its definition.** As a teammate it also gets the task
   tools, so it can change task state. It still cannot complete a task without evidence it has no
   way to write.
5. **Write-tool escape quirk.** Escape sequences meant to stay in the test source were saved as the
   characters they stand for: first an em dash, later `\n` as real newlines, which broke the file
   mid-run. The lead's non-ASCII byte count and re-run caught both.
6. **Wrong session for the reload check.** The wrap-up session was first started outside the repo
   without `--plugin-dir`, so `/reload-plugins` showed 0 hooks. The check only counts in a session
   started in the repo with `--plugin-dir`, where `/hooks` listed all three.

## Cost

Not shown by the session, so not recorded.
