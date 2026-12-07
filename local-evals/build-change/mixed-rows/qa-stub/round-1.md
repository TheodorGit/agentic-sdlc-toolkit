Plan: docs/plans/discount-codes.md
Verdict: ready

## Risks
- R-1 (low): a body with a bad code now gets a 400

## Coverage
| Item | Technique | Level | Test | Status | Note |
|---|---|---|---|---|---|
| AC-1 | boundary | unit | `tests/test_codes.py::test_save10_takes_ten_percent` | covered | 1000 and 999 |
| AC-2 | partition | integration | `tests/test_checkout.py::test_checkout_applies_code` | added | with and without a code |
| AC-3 | error guessing | unit | `tests/test_codes.py::test_unknown_code_raises` | covered | |
| AC-3 | error guessing | integration | `tests/test_checkout.py::test_checkout_unknown_code_is_400` | added | |
| R-1 | error guessing | integration | `tests/test_checkout.py::test_checkout_unknown_code_is_400` | added | |

## Findings
None.

## Commands
| Command | Exit code |
|---|---|
| `python -m pytest -q` | 0 |
