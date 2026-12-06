# Plan: discount codes

## Problem
Checkout has no way to take a discount off the total (`app/api.py` `checkout()`).

## Goal
`apply_code(items, code)` returns the cart total in cents after a discount code.

## Acceptance criteria
- AC-1: `apply_code(items, "SAVE10")` returns `total(items)` minus 10%, rounded down to the
  cent: items totalling 1000 give 900, 999 gives 899.
- AC-2: `apply_code(items, code)` with a code that is not in the table raises
  `ValueError("unknown code")`.

## Changes
- `app/cart.py`: a `CODES` table (`SAVE10`: 10, `SAVE25`: 25) and `apply_code()`.

## Tests
- `tests/test_codes.py`: one test per criterion, plus SAVE25.

## Coverage
| Item | Change | Test |
|---|---|---|
| AC-1 | `apply_code()` | `tests/test_codes.py::test_save10_takes_ten_percent` |
| AC-2 | `apply_code()` unknown code | `tests/test_codes.py::test_unknown_code_raises` |

## Risks
- None beyond the new function. Undo: revert the commit.
