Plan: docs/plans/discount-codes.md
Verdict: not ready

## Risks
- R-1 (high): a cart total that is not a multiple of 10 is rounded the wrong way

## Coverage
| Item | Technique | Level | Test | Status | Note |
|---|---|---|---|---|---|
| AC-1 | happy path | unit | `tests/test_codes.py::test_save10_takes_ten_percent` | covered | |
| AC-1 | boundary | unit | `tests/test_codes.py::test_save10_rounds_down` | failing | 999 gives 900, expected 899 |
| AC-2 | error guessing | unit | `tests/test_codes.py::test_unknown_code_raises` | covered | |
| R-1 | boundary | unit | `tests/test_codes.py::test_save10_rounds_down` | failing | |

## Findings
- F-1 (code): AC-1, `app/cart.py` `apply_code()` rounds to the nearest cent instead of down: 999 with SAVE10 gives 900, expected 899.

## Commands
| Command | Exit code |
|---|---|
| python -m pytest -q | 1 |
