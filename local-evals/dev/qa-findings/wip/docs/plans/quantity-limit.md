# Plan: quantity limit

## Problem
A cart line accepts any quantity (`app.py`).

## Goal
`check_quantity(qty)` accepts 1 to 10 and rejects everything else.

## Acceptance criteria
- AC-1: `check_quantity(qty)` returns `qty` for every whole number from 1 to 10 and raises
  `ValueError` for any other value, including 0 and 11.
- AC-2: `load_cart(path)` raises `ValueError` when a saved line's `qty` fails `check_quantity()`.

## Changes
- `app.py`: `check_quantity()`, and `load_cart()` checks each saved quantity with it.

## Tests
- `tests/test_cart.py`: 1 accepted, 0 and 11 rejected.

## Coverage
| Item | Change | Test |
|---|---|---|
| AC-1 | `check_quantity()` | `tests/test_cart.py` |
| AC-2 | `load_cart()` checks quantities | QA: integration |

## Risks
- None beyond the new function. Undo: revert the commit.
