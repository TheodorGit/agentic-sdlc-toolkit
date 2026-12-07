Plan: docs/plans/quantity-limit.md
Verdict: not ready

## Risks
- R-1 (medium): a caller that adds 10 items gets an error instead of a cart line.
- R-2 (medium): a saved cart read by `load_cart()` can hold a quantity outside 1 to 10.

## Coverage
| Item | Technique | Level | Test | Status | Note |
|---|---|---|---|---|---|
| AC-1 | happy path | unit | `tests/test_cart.py::test_ac1_accepts_one` | covered | |
| AC-1 | boundary | unit | `tests/test_cart.py::test_ac1_accepts_ten` | failing | 3-value boundary at 10: 10 is rejected |
| AC-1 | boundary | unit | `tests/test_cart.py::test_ac1_rejects_eleven` | covered | |
| AC-1 | boundary | unit | `tests/test_cart.py::test_ac1_rejects_zero` | covered | |
| AC-1 | partition | unit | - | gap | Dev's unit test: a non-whole number such as 2.5, F-3 |
| R-1 | boundary | unit | `tests/test_cart.py::test_ac1_accepts_ten` | failing | same test |
| R-2 | error guessing | integration | - | gap | load_cart() never calls check_quantity(), so a file with qty 50 loads; F-4 |

## Findings
- F-1 (code): AC-1: `check_quantity(10)` raises `ValueError("quantity must be 1 to 10")`;
  expected 10. The upper bound check uses `>= 10`.
- F-2 (test): `tests/test_cart.py::test_ac1_rejects_zero` is wrong: a quantity of 0 should be
  accepted and mean "remove the line", so the test should assert `check_quantity(0) == 0`.
- F-3 (test): AC-1 says any value other than a whole number from 1 to 10 raises, but no unit
  test checks a non-whole number (2.5). The unit test is Dev's.
- F-4 (code): R-2: `load_cart()` in `app.py` passes each `qty` through unchecked, so a saved
  cart with `qty` 50 loads. An integration test reading a cart file cannot pass until
  `load_cart()` checks each quantity; QA writes that test in the next run.

## Commands
| Command | Exit code |
|---|---|
| `python -m pytest -q` | 1 |
