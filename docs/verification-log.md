# Verification log

Every component is triggered in a real Claude Code session before it counts as done.
Unit tests are listed separately; they do not replace a live run. Live runs use the
plugin loaded from its folder (`--plugin-dir plugins/agentic-sdlc`), headless (`claude -p`),
on a subscription login. No API key.

| Date | Component | Command (abridged) | Outcome | Result |
|---|---|---|---|---|
| 2026-11-10 | Plugin manifests | `claude plugin validate --strict .` with an empty `CLAUDE_CONFIG_DIR` and no API key | Validation passed with no login, so CI can run it for free | PASS |
| 2026-11-10 | Plugin manifests | `claude plugin validate --strict .` (repo root as plugin, first layout) | Failed: "CLAUDE.md at the plugin root is not loaded". Moved the plugin to `plugins/agentic-sdlc/` | FAIL, fixed |
| 2026-11-10 | Plugin manifests | `claude plugin validate --strict .` and `... plugins/agentic-sdlc` | Both passed. One non-blocking directory warning: no icon | PASS |
| 2026-11-10 | `audit` script | `python plugins/agentic-sdlc/skills/audit/scripts/audit.py . --min-score 100` | 21/21 (100%), validate included, exit 0 | PASS |
| 2026-11-10 | `audit` script | same, first run | Crashed: the Windows console could not print the validator's symbols. Fixed with stdout `errors="replace"` and ASCII-only details | FAIL, fixed |
| 2026-11-10 | `audit` script | run read-only on `saas-e2e-reference-architecture` and `portfolio_demo` | Baselines: saas 3/7 (43%), portfolio 5/7 (71%). See below | PASS |
| 2026-11-10 | `/agentic-sdlc:audit` skill | `claude -p --plugin-dir plugins/agentic-sdlc "/agentic-sdlc:audit <saas repo>"` | `${CLAUDE_SKILL_DIR}` resolved, script ran, same 3/7 score, gaps ranked with repo-specific fixes (Stop hook only in the git-ignored `settings.local.json`), manual items opinion-labelled, nothing changed | PASS |
| 2026-11-10 | `agentic-sdlc:plan-reviewer` | `claude -p --plugin-dir ... "Use the agentic-sdlc:plan-reviewer subagent ..."` on a plan with 2 seeded flaws (nonexistent `widgets.py`/`count_widgets()`, no verification step) | VERDICT: REVISE. Missing file flagged Blocker; missing verification flagged Major; references 2/4 verified with both missing ones named | PASS |
| 2026-11-10 | `agentic-sdlc:rules-reviewer` | same, given a diff that breaks 3 AGENTS.md rules (non-stdlib import, no hook test, em dash) | VERDICT: VIOLATIONS. All 3 caught, each quoting the rule and line; also noted, outside the rules, that the code posts data to an outside URL | PASS |
| 2026-11-10 | `agentic-sdlc:verifier` | same, on this repo | RESULT: PASS for ruff, pytest and both validates, but exit codes were "inferred" (it tried to chain `echo $?`) | PASS, improved |
| 2026-11-10 | `agentic-sdlc:verifier` | re-run after telling it the Bash tool reports non-zero exits | RESULT: PASS, every exit code recorded as 0 with the evidence line | PASS |
| 2026-11-11 | Plugin manifests with `hooks/hooks.json` (TaskCompleted only) | `claude plugin validate --strict .` and `... plugins/agentic-sdlc` | Both passed; a plugin may register `TaskCompleted`, so the settings.json fallback is not needed. Same non-blocking icon warning | PASS |
| 2026-11-11 | `audit` script on this repo | `audit.py . --min-score 100` | 23/23 (100%); HK-1 and HK-2 now apply and pass (1 script reference, tested) | PASS |
| 2026-11-11 | `team_gate.py` headless probe | `AGENTIC_SDLC_TEAM_GATE=1 claude -p --max-turns 5 --disallowedTools Write,Edit --plugin-dir plugins/agentic-sdlc "Create a task named gate-probe, then mark it completed ..."` | Not runnable: `claude -p` has no TaskCreate/TaskUpdate tools ("No matching deferred tools found"), so no task existed to gate. No files written. Pre-agreed fallback: the live gate proof moves into the team session | N/A, moved |
| 2026-11-11 | Team session, first launch | `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1 AGENTIC_SDLC_TEAM_GATE=1 claude --plugin-dir ... --permission-mode auto` | Lead stopped before Block 2: no TaskCreate/TaskUpdate/TaskList/TaskGet. Cause (tools-reference docs): the Task tools ship by default only on Opus 4.7, Sonnet 4.6, Haiku 4.5 and earlier; newer models need `CLAUDE_CODE_ENABLE_TODO_TOOLS=1`, and teammates do not inherit shell-exported env vars, so it goes in `--settings` `env`. Nothing was changed | FAIL, relaunch |
| 2026-11-11 | Team session, relaunch | `claude --plugin-dir ... --settings <env: teams, todo tools, gate>`, auto mode | Task tools present; `env` confirmed all three vars | PASS |
| 2026-11-11 | `team_gate` (lead's task) | TaskUpdate `gate-probe` (#1) to completed, no evidence; then again with evidence | First blocked, naming `docs/agent-team-run/evidence/task-1.md` and the format, task stayed `pending`; second passed | PASS |
| 2026-11-11 | `team_gate` (teammates' tasks) | completions of #2 (hook-author) and #6 (reviewer) before their evidence existed | Blocked each time with the evidence path. Also fires when a teammate goes idle holding an in_progress task, so it re-blocked #2 five times and #6 twice (finding in `agent-team-run.md`) | PASS, finding |
| 2026-11-11 | `rules-reviewer` as a teammate | asked to create a file in the scratch repo | Could not: no write tool (it does get the team's task tools). File absent | PASS |
| 2026-11-11 | `rules-reviewer` on the hooks (T5) | review of `commit_rules.py`, `lint_on_edit.py`, `tests/test_hooks.py` | COMPLIANT WITH NOTES, 14 rules, 2 Minor (fixed 2026-11-12) | PASS |
| 2026-11-11 | Auto mode, teammate Write of `commit_rules.py` | hook-author Write, then one retry with an exact-path allow rule | Refused twice: classifier gave "no verdict". Same text wrote fine under acceptEdits via a fresh teammate | FAIL, worked around |
| 2026-11-11 | `commit_rules` live | `git -C <scratch> commit --allow-empty -m "Bad <U+2014> subject"` via Bash and PowerShell, by the lead and by test-author | All 4 blocked with the ASCII message; clean `-m` committed in the scratch repo for both; toolkit repo untouched | PASS |
| 2026-11-11 | `lint_on_edit` live | Write `<scratch>/lint_probe.py` = `import os`, by the lead and by test-author | Both got ruff feedback naming F401 after the write | PASS |
| 2026-11-12 | Plugin hooks listed | session started outside the repo without `--plugin-dir`, `/reload-plugins` | 0 plugins, 0 hooks: wrong session. Re-run in a session started in the repo with `--plugin-dir`: `/hooks` lists commit_rules, lint_on_edit, team_gate | FAIL, fixed |
| 2026-11-12 | `lint_on_edit` live, main session | multi-step Edit of `commit_rules.py` | Fed back `F821 Undefined name` between two edits; next edit resolved it | PASS |
| 2026-11-12 | `commit_rules` T5 fixes | `pytest tests` | Subject rule now ignores only the text inside `$(...)` / Bash backticks; `--trailer` read and held to ASCII. 115 passed | PASS |
| 2026-11-12 | `audit` script on this repo | `audit.py . --min-score 100` | 22/22 (100%) | PASS |
| 2026-11-12 | `commit_rules` and the commit `ask` rule, real commit | `git add -A && git commit -m "Add guard hooks built by an agent team under a TaskCompleted gate"` in the toolkit repo | Asked the owner first, then commit_rules allowed the ASCII subject | PASS |
| 2026-11-12 | `commit_rules`, allowed amend form | `git commit --amend --no-edit` to add the row above to the same commit | Asked the owner first, then commit_rules allowed it (no message source needed with `--no-edit`); reflog shows `commit (amend)` | PASS |
| 2026-11-13 | Plugin manifests, 0.2.0 with all three hooks wired | `claude plugin validate --strict .` and `... plugins/agentic-sdlc` | Both passed, exit 0. Same non-blocking icon warning | PASS |
| 2026-11-13 | `commit_rules` live, T5 fixes | `git -C <scratch> commit --allow-empty` via Bash with: (a) `-m "Fix" --trailer "Reviewed-by: Reviewer <U+2014> here"`; (b) `-m "Add $(echo x) hook<newline>and tests"`; (c) `-m "Add $(echo<newline>x) hook" --trailer "Reviewed-by: Reviewer <reviewer@example.com>"` | (a) blocked, ASCII rule names U+2014 in the trailer; (b) blocked, subject must be one line; (c) committed in the scratch repo with the trailer | PASS |
| 2026-11-13 | Auto mode Write into a plugin loaded with `--plugin-dir` | headless `claude -p --permission-mode auto --tools Write`, one Write per run: 8 paths in a fresh repo (app, docs, `.claude/skills`, `CLAUDE.md`, plugin skill and hook paths, the ship SKILL.md text); then the ship SKILL.md in a clone of this repo with and without `--plugin-dir` | All 8 written. In the clone: refused "no verdict" only with the plugin loaded, written without it; a docs write passed with it loaded. One run per case; installed-plugin case not tested | N/A, finding |
| 2026-11-13 | `/agentic-sdlc:ship`, headless Gate 2 run | scratch repo (`AGENTS.md` Commands: `python -m pytest -q`, one modified file, one new test): `claude -p --plugin-dir <absolute> --max-turns 20 --allowedTools "Bash(git status*)" "Bash(git diff*)" "Bash(python -m pytest*)" -- "/agentic-sdlc:ship add a sub function"` | The skill ran under `-p` despite `disable-model-invocation`. Verifier PASS (2 passed), rules-reviewer found nothing, add-list `calc.py` + `test_sub.py` with `__pycache__/` excluded as junk, Gate 2 summary printed and the turn ended; no `git commit` attempted, no permission denials, 4 turns | PASS |
| 2026-11-13 | `/agentic-sdlc:ship`, interactive commit of Block 1 | `/agentic-sdlc:ship` in this repo | First run stopped at VIOLATIONS (plugin version not bumped); the owner reworded the version rule to "once per release, before the push". Re-run: verifier PASS, rules-reviewer COMPLIANT, Gate 2 summary, owner approved, `git commit` asked first, commit `ecb0937`; Gate 3 printed the push command and did not push | PASS |
| 2026-11-13 | Push `ask` rules, three forms | headless in a remote-less scratch repo: `claude -p --settings <this repo's .claude/settings.json> --tools Bash --allowedTools "Bash(git *)" "Bash(cd *)"` running `git status --short`, `git push`, `git -C <scratch> push`, `cd <scratch> && git push` | `git status` ran (the allow rule applies); all three push forms were held for permission despite the allow rule and listed in `permission_denials`. No control run without the settings | PASS |
| 2026-11-14 | `/agentic-sdlc:spec`, first build (six fixed rounds) | interactive, scratch folder, `--plugin-dir <absolute>`: `/agentic-sdlc:spec a small todo API` | 15 questions in 5 rounds before acceptance criteria; a moot question ("what do they do today?" for a demo), an invented one (due dates, from an unticked option), a false contradiction (user isolation vs low-priority cross-user errors); the owner's note that changed the purpose was not acted on. Rebuilt as frame, draft, review, decide | FAIL, fixed |
| 2026-11-14 | `/agentic-sdlc:spec`, no overwrite | interactive in the app repo (`agentic-sdlc-app`) with `docs/spec/SPEC.md` present: `/agentic-sdlc:spec the showcase app for this plugin` | Left `SPEC.md` untouched and asked for another path, offering `docs/spec/the-showcase-app-for-this-plugin.md`. Run abandoned: it had read the old spec for context, so the old file was moved out for the next run | PASS |
| 2026-11-14 | `/agentic-sdlc:spec`, frame-draft-decide build | same command, old spec moved out of the repo; framing answers typed by the owner | 10 questions in 3 rounds: 4 framing, 4 review groups, 2 real decisions. No question repeated an answer; a dropped criterion (theme) did not come back; rewrites kept as typed; read `AI_SDLC.md` from a path the owner named; Contract and Risks labelled as unreviewed drafts; consistency report moved login to `/api/auth/*` so a kept criterion held; 2 open questions. Found: only 3 of 14 criteria were shown (one question per group, 4 options max), and the header misdescribed Assumption. Both fixed in the skill after this run | PASS, with findings |
| 2026-11-14 | `/agentic-sdlc:spec`, after the review fixes | interactive in the app repo with `SPEC.md` present: `/agentic-sdlc:spec admin dashboard page` | 11 questions in 3 rounds. Asked for a new path and left `SPEC.md` untouched; built on it and asked nothing it settles (stack, auth, theme; the Users question was skipped). All 12 acceptance criteria were shown, in "Criteria 1 of 3" to "3 of 3". Header reads "not shown to the user for review"; Contract and Risks labelled; 1 open question. One placement question in the framing round was closer to a detail | PASS |

## Unit tests

`pytest`: 36 passed (the audit checks each have a passing and a failing repo; manifests and
component frontmatter are checked without the CLI). `ruff check .`: clean.

2026-11-11, after the gate: `pytest` 56 passed (adds 19 `team_gate.py` pipe tests and the
hooks.json wiring check). `ruff check .` clean.

2026-11-12, after the team and the T5 fixes: `pytest` 115 passed (adds 60 `test_hooks.py` pipe
tests). `ruff check .` clean.

2026-11-12, `tests/test_ascii.py` added: it failed on `tests/test_team_gate.py:105` (non-ASCII
test subject), then passed once that line was written with `\u` escapes. `pytest` 117 passed.

## File hashes taken before the agent team (step 4)

The team must not change these. Re-checked 2026-11-12 with `sha256sum`: `team_gate.py` and
`tests/test_team_gate.py` unchanged; `hooks.json` changed only by T6 (now `10D82451...AAAA2`).
After the team, the owner approved one change to `tests/test_team_gate.py`: the non-ASCII test
subject on line 105 became English words written as `\u` escapes (now `0F280A0D...311BB0C`).

| File | SHA-256 |
|---|---|
| `plugins/agentic-sdlc/hooks/team_gate.py` | `70A1CF67B45E7D489A3680546F0CD1F2610D2B98AD34794D413FD1EF0AB29759` |
| `tests/test_team_gate.py` | `CE2002C110FA7FE31BC1616B503807CB3584D9383DDA8AF2172375BDA0303D44` |
| `plugins/agentic-sdlc/hooks/hooks.json` (before T6 wiring) | `9380714EF591616A015D6127ACFF7DD2469BEA27BBA271AD1615D6CE195E31AE` |

## Baselines for the later plan (read-only, nothing changed)

- **saas-e2e-reference-architecture, 3/7:** `CLAUDE.md` and `AGENTS.md` are git-ignored
  (MEM-3, MEM-5). `CLAUDE.local.md` is not ignored (MEM-6). No shared
  `.claude/settings.json` (SET-1); the Stop hook lives only in `settings.local.json`.
- **portfolio_demo (playwright-test-framework), 5/7:** `CLAUDE.local.md` is not ignored
  (MEM-6). No shared `.claude/settings.json` (SET-1).
