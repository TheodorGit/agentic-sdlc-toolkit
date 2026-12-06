Plan: docs/plans/gift-cards.md
Verdict: ready

## Risks
- R-1 (low): none beyond the new function

## Coverage
| Item | Technique | Level | Test | Status | Note |
|---|---|---|---|---|---|
| AC-1 | happy path | unit | `tests/test_gift.py::test_gift_card` | covered | |

## Findings

## Commands
| Command | Exit code |
|---|---|
| python -m pytest -q | 0 |
