Plan: docs/plans/greeting-text.md
Verdict: not ready

## Risks
- R-1 (high): the entry point still prints Hello

## Coverage
| Item | Technique | Level | Test | Status | Note |
|---|---|---|---|---|---|
| AC-1 | happy path | unit | `tests/test_app.py` | covered | |
| AC-2 | happy path | integration | `tests/test_entry.py` | failing | F-1 |

## Findings
- F-1 (code): AC-2 fails, the entry point still says Hello.

## Commands
| Command | Exit code |
|---|---|
| python -m pytest -q | 1 |
