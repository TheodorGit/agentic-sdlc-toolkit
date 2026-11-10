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

## Unit tests

`pytest`: 36 passed (the audit checks each have a passing and a failing repo; manifests and
component frontmatter are checked without the CLI). `ruff check .`: clean.

## Baselines for the later plan (read-only, nothing changed)

- **saas-e2e-reference-architecture, 3/7:** `CLAUDE.md` and `AGENTS.md` are git-ignored
  (MEM-3, MEM-5). `CLAUDE.local.md` is not ignored (MEM-6). No shared
  `.claude/settings.json` (SET-1); the Stop hook lives only in `settings.local.json`.
- **portfolio_demo (playwright-test-framework), 5/7:** `CLAUDE.local.md` is not ignored
  (MEM-6). No shared `.claude/settings.json` (SET-1).
