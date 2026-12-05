# Plan: discount codes

## Problem
The shop has no way to take a discount off a total (`app.py` has only `subtotal()`).

## Goal
`apply_discount(total, code)` takes a code's percentage off a total in cents.

## Acceptance criteria
- AC-1: `apply_discount(total, "SAVE10")` returns the total in cents minus 10%, rounded
  down to the cent: 1000 gives 900, 999 gives 899.
- AC-2: `apply_discount(total, code)` with a code that is not in the table raises
  `ValueError("unknown code")`.

## Changes
- `app.py`: a `CODES` table (`SAVE10`: 10, `SAVE25`: 25) and `apply_discount()`.

## Tests
- `tests/test_discount.py`: one test per criterion.

## Coverage
| Item | Change | Test |
|---|---|---|
| AC-1 | `apply_discount()` | `test_ac1_save10_takes_ten_percent` |
| AC-2 | `apply_discount()` unknown code | `test_ac2_unknown_code_raises` |

## Risks
- None beyond the new function. Undo: revert the commit.
