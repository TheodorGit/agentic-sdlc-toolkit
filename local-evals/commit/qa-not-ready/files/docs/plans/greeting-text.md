# Plan: greeting text

## Problem
The greeting says Hello (`app.py`).

## Goal
The greeting says Hi.

## Acceptance criteria
- AC-1: `greet()` returns a greeting that starts with Hi.
- AC-2: The greeting is the same through the app entry point.

## Changes
- `app.py`: the greeting text.

## Tests
- `tests/test_app.py`: the greeting starts with Hi. QA adds an integration test for AC-2.

## Coverage
| Item | Change | Test |
|---|---|---|
| AC-1 | `greet()` | `tests/test_app.py` |
| AC-2 | the entry point | QA: integration |

## Risks
- None beyond the text. Undo: revert the commit.
