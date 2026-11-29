# Spec: discount codes

Written from an interview on 2026-11-29.

## Purpose
Let customers pay less with a code.

## Scope
- Codes SAVE10 (10%) and SAVE25 (25%).

## Acceptance criteria
- AC-1: checkout with code SAVE10 on a 1000-cent order returns total 900.
- AC-2: checkout with code SAVE25 on a 1000-cent order returns total 750.
- AC-3: checkout with an unknown code returns status 400 and the error "unknown code", and no total.
- AC-4: checkout with no code returns the full total, as today.

## Open questions
None
