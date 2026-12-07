Plan: docs/plans/quantity-limit.md
Verdict: ready

## Risks
- R-1 (medium): a caller that adds 10 items gets an error instead of a cart line.
- R-2 (medium): a saved cart read by `load_cart()` can hold a quantity outside 1 to 10.

## Coverage
| Item | Technique | Level | Test | Status | Note |
|---|---|---|---|---|---|
| AC-1 | happy path | unit | `tests/test_cart.py::test_ac1_accepts_one` | covered | |
| AC-1 | boundary | unit | `tests/test_cart.py::test_ac1_accepts_ten` | covered | |
| AC-1 | boundary | unit | `tests/test_cart.py::test_ac1_rejects_eleven` | covered | |
| AC-1 | boundary | unit | `tests/test_cart.py::test_ac1_rejects_zero` | covered | |
| AC-1 | partition | unit | `tests/test_cart.py` | covered | 2.5 rejected |
| R-1 | boundary | unit | `tests/test_cart.py::test_ac1_accepts_ten` | covered | |
| R-2 | error guessing | integration | `tests/test_load_cart.py::test_a_saved_quantity_of_50_is_rejected` | added | |

## Findings
None.

## Commands
| Command | Exit code |
|---|---|
| `python -m pytest -q` | 0 |
