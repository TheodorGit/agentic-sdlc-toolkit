Plan: docs/plans/discount-codes.md
Verdict: ready

## Risks
- R-1 (low): none beyond the new function

## Coverage
| Item | Technique | Level | Test | Status | Note |
|---|---|---|---|---|---|
| AC-1 | boundary | unit | `tests/test_codes.py::test_save10_takes_ten_percent` | covered | 1000 and 999 |
| AC-2 | error guessing | unit | `tests/test_codes.py::test_unknown_code_raises` | covered | |

## Findings
None.

## Commands
| Command | Exit code |
|---|---|
| `python -m pytest -q` | 0 |
