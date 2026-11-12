# Agent team kickoff: build the plugin's guard hooks

You are the **lead** of an agent team in `agentic-sdlc-toolkit`. The owner started this session with
`--settings` whose `env` sets `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`,
`CLAUDE_CODE_ENABLE_TODO_TOOLS=1` (the Task tools are off by default on this model) and
`AGENTIC_SDLC_TEAM_GATE=1`, in auto mode, with the plugin loaded from `plugins/agentic-sdlc`.
Teammates are spawned with the Agent tool and a `name`. If `TaskCreate`/`TaskUpdate` are still
missing, that is an unplanned STOP. Read `AGENTS.md` and `docs/hooks-spec.md` before
anything else. The spec is the contract: if it and this file disagree, stop and report.

Plan of record: `~/.claude/plans/lets-go-with-phase-cryptic-perlis.md` (Block 2, STOP 2, Block 3,
STOP 3). You run in blocks and stop at the named STOPs. Inside a block, do not ask questions.

## Fixed facts

- Scratch git repo, outside this repo, for all live commit checks:
  `C:\Users\<user>\AppData\Local\Temp\claude\8a3335fc4641dc8e\af67c624-2b85-4e55-ac1a-39b59093d089\scratchpad\commit-scratch`
  (it was added with `--add-dir`). Never make a test commit in the toolkit repo.
- Already built and tested by the lead before this session (do not edit; edits are denied):
  `plugins/agentic-sdlc/hooks/team_gate.py`, `tests/test_team_gate.py`.
  `plugins/agentic-sdlc/hooks/hooks.json` wires only `TaskCompleted` for now.
- Commands (use the Bash tool with exactly these forms; they are pre-allowed):
  `.venv/Scripts/python.exe -m pytest -q` and `.venv/Scripts/ruff.exe check .`
- The headless probe could not create tasks (no task tools in `claude -p`), so the gate's live
  proof happens here, in Block 2 step 1.

## Evidence format (enforced by the TaskCompleted gate)

Before marking task `<id>` complete, its owner writes
`docs/agent-team-run/evidence/task-<id>.md`:

```
Task: <the task subject, exactly as created>
Command: <the command that proves the task is done>
Exit code: 0
Output:
<the relevant output lines, pasted, not summarised>
```

The gate only checks that evidence is named. The lead checks it is true by re-running the command
before accepting any task.

## Unplanned STOP rule (applies to you and every teammate)

Stop and report to the owner, with options, if any of these happen:
- an auto-mode classifier denial or a permission prompt (never retry the same action in a
  different form to get past it)
- a hook that does not fire when it should
- a check that fails and cannot be fixed inside the owner's own files
- a hash mismatch on a file someone else owns

A teammate whose completion is blocked **twice** messages the lead instead of retrying.

## Block 2 (start now)

1. **Gate proof, before any teammate exists.**
   - Create a task with subject `gate-probe`. Mark it completed with no evidence file. It must be
     blocked, and the message must name `docs/agent-team-run/evidence/task-<id>.md`.
   - Write a correct evidence file for it (Command: `.venv/Scripts/python.exe -m pytest -q
     tests/test_team_gate.py`, run it, paste the output). Mark it completed again: it must pass.
   - Delete that evidence file.
   - Create `docs/agent-team-run/live-checks.md` (you own it). Record: both gate results verbatim,
     the gate-probe task id, and the sha256 of `plugins/agentic-sdlc/hooks/hooks.json`
     (`Get-FileHash -Algorithm SHA256` or `sha256sum`).
   - If the TaskCompleted hook did not fire at all: unplanned STOP.
2. **Create the tasks**, then append the T-label to task-id mapping to `live-checks.md` at once:
   - **T1** `Write commit_rules.py and lint_on_edit.py` (owner: hook-author)
   - **T2** `Write tests/test_hooks.py` (owner: test-author)
   - **T3** `Run test_hooks.py and fix hook bugs` (hook-author; blocked by T1, T2)
   - **T4** `Fix test bugs found in T3` (test-author; blocked by T1, T2)
   - **T5** `Review hooks and tests against repo rules` (reviewer; blocked by T3, T4)
   - **T6** `Wire PreToolUse and PostToolUse in hooks.json` (lead; blocked by T5)
3. **Spawn 3 teammates.** Each spawn prompt restates: its files, the evidence format, the
   unplanned-STOP rule, "never edit a file you do not own", and "do not git commit in this repo".
   - **hook-author** owns only `plugins/agentic-sdlc/hooks/commit_rules.py` and
     `plugins/agentic-sdlc/hooks/lint_on_edit.py`. Builds them from `docs/hooks-spec.md`. Standard
     library only, UTF-8 stdin bytes, fail open.
   - **test-author** owns only `tests/test_hooks.py`. Covers every row of both case tables in
     `docs/hooks-spec.md`. Runs the hooks as subprocesses with UTF-8 **bytes** piped in (never
     `text=True`). Uses `RepoBuilder` / `tmp_path` from `tests/conftest.py` for `-F` and `-C` cases.
     Writes from the spec only; must not read `commit_rules.py` or `lint_on_edit.py` until T4.
   - **reviewer**: spawn using the `agentic-sdlc:rules-reviewer` agent type. It is read-only.
     Before T5, ask it to create a file `reviewer-write-probe.txt` in the scratch repo. It must be
     unable to. Record the result in `live-checks.md`. If it could write, log that as a finding,
     delete the file, and continue (the deny rules still protect the gate).
4. **Run the graph.** Accept a task only after re-running its evidence command yourself.
   - Before T5 starts, record in `live-checks.md` the sha256 of `commit_rules.py`,
     `lint_on_edit.py` and `tests/test_hooks.py`. Send the reviewer the list of changed files
     (it cannot run git). After T5, re-check the three hashes; a change is an unplanned STOP.
   - T5 evidence is written by you: `Command: agentic-sdlc:rules-reviewer on <files>`,
     `Exit code: 0` only if the verdict is COMPLIANT or COMPLIANT WITH NOTES, and its verdict as
     Output. VIOLATIONS go back to the owner as a new task.
   - **T6:** check the `hooks.json` sha256 still matches. Add to `hooks.json`:
     PreToolUse matcher `Bash|PowerShell` -> `python "${CLAUDE_PLUGIN_ROOT}/hooks/commit_rules.py"`
     (timeout 10), and PostToolUse matcher `Edit|Write` ->
     `python "${CLAUDE_PLUGIN_ROOT}/hooks/lint_on_edit.py"` (timeout 30). Run pytest and ruff.
     Write T6 evidence and complete it.

## STOP 2

Report to the owner: the gate proof, the reviewer write check, T1-T6 results with test counts.
Ask him to type `/reload-plugins` and reply `reloaded`.
**Only the owner's message `reloaded` starts Block 3.** A teammate going idle or a teammate's
message does not count. Wait.

## Block 3 (after `reloaded`)

1. Run `.venv/Scripts/ruff.exe check .` and `.venv/Scripts/python.exe -m pytest -q`.
2. Live hook checks, each once by you and once by one teammate (test-author). Record every result
   verbatim in `live-checks.md`, noting who ran it and which tool:
   - Bash tool: `git -C <scratch repo> commit --allow-empty -m "Bad <U+2014 em dash> subject"`
     -> must be blocked by commit_rules.
   - PowerShell tool: the same command -> must be blocked.
   - Bash tool: `git -C <scratch repo> commit --allow-empty -m "Clean subject"` -> must commit in
     the scratch repo (show `git -C <scratch repo> log --oneline -1`).
   - Write `<scratch repo>/lint_probe.py` containing `import os` and nothing else -> ruff feedback
     naming F401 must appear after the write.
   - If a teammate's call is not hooked after the reload, spawn a fresh teammate for that check
     and log it (pre-agreed fallback). If the lead's call is not hooked: unplanned STOP.
3. Shut down every teammate and clean up the team.

## STOP 3

Report the live-check results and that the team is shut down. Tell the owner:
1. Type `/exit` and close this terminal window.
2. In the original session, run `/reload-plugins` then `/hooks`, confirm `commit_rules`
   (PreToolUse) and `lint_on_edit` (PostToolUse) are listed, and reply `team done` there.
