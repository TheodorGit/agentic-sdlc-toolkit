# Plan: limit the quantity per cart line

## Problem
`add_item()` in `app.py` takes any quantity, so a line can hold 0, -2 or 500 items.

## Goal
`add_item()` accepts a quantity from 1 to 10 and rejects any other.

## Acceptance criteria
- AC-1: `add_item(cart, sku, qty)` adds the line when `qty` is an integer from 1 to 10
  inclusive, and raises `ValueError("quantity must be 1 to 10")` for any other `qty`,
  leaving the cart unchanged.
- AC-2: `count(cart)` returns the sum of the quantities of all lines.

## Changes
- `app.py`: `add_item()` checks `qty` against `MAX_QTY = 10`.

## Tests
- `tests/test_app.py`: `test_add_item_accepts_quantity` (AC-1), `test_count` (AC-2).

## Coverage
| Item | Change | Test |
|---|---|---|
| AC-1 | `add_item()` check | `test_add_item_accepts_quantity` |
| AC-2 | `count()` unchanged | `test_count` |

## Risks
- A caller that passes 0 now gets an error. Undo: revert the commit.
