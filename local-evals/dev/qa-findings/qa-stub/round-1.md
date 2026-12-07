Plan: docs/plans/quantity-limit.md
Verdict: ready

## Risks
- R-1 (medium): a caller that adds 10 items gets an error instead of a cart line.

## Coverage
| Item | Technique | Level | Test | Status | Note |
|---|---|---|---|---|---|
| AC-1 | happy path | unit | `tests/test_cart.py::test_ac1_accepts_one` | covered | |
| AC-1 | boundary | unit | `tests/test_cart.py::test_ac1_accepts_ten` | covered | |
| AC-1 | boundary | unit | `tests/test_cart.py::test_ac1_rejects_eleven` | covered | |
| AC-1 | boundary | unit | `tests/test_cart.py::test_ac1_rejects_zero` | covered | |

## Findings
None.

## Commands
| Command | Exit code |
|---|---|
| `python -m pytest -q` | 0 |
