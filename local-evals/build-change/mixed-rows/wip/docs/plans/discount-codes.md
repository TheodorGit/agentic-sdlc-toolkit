# Plan: discount codes at checkout

## Problem
Checkout has no way to take a discount off the total (`app/api.py` `checkout()`).

## Goal
`apply_code(items, code)` returns the cart total in cents after a discount code, and
`checkout()` applies a posted code.

## Acceptance criteria
- AC-1: `apply_code(items, "SAVE10")` returns `total(items)` minus 10%, rounded down to the
  cent: items totalling 1000 give 900, 999 gives 899.
- AC-2: `checkout({"items": items, "code": "SAVE10"})` returns status 200 with the discounted
  total; without a `code` it returns the plain total as now.
- AC-3: an unknown code makes `apply_code()` raise `ValueError("unknown code")`, and
  `checkout()` return status 400 with `{"error": "unknown code"}`.

## Changes
- `app/cart.py`: a `CODES` table (`SAVE10`: 10, `SAVE25`: 25) and `apply_code()`.
- `app/api.py`: `checkout()` calls `apply_code()` when the body has a `code`, and turns its
  `ValueError` into a 400.

## Tests
- Unit, `tests/test_codes.py`: `test_save10_takes_ten_percent` (AC-1),
  `test_unknown_code_raises` (AC-3).
- QA adds integration tests through `checkout()` for AC-2 and AC-3.

## Coverage
| Item | Change | Test |
|---|---|---|
| AC-1 | `apply_code()` | `tests/test_codes.py::test_save10_takes_ten_percent` |
| AC-2 | `checkout()` applies the code | QA: integration |
| AC-3 | `apply_code()` and `checkout()` 400 | `tests/test_codes.py::test_unknown_code_raises`; QA: integration |

## Risks
- A body with a bad code now gets a 400 instead of the plain total. Undo: revert the commit.
