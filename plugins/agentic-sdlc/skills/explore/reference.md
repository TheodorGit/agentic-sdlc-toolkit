# explore reference

## Heuristics for each charter

Walk the flow once as written, then try the ones that fit it:

- **Input:** empty, a single space, very long (300+ characters), non-ASCII (accented
  letters, emoji, right-to-left text), leading and trailing spaces, values at and just past each
  stated limit, wrong types (letters in a number field), duplicates of an existing record.
- **Markup:** `<b>x</b>` and `<img src=x onerror=alert(1)>` in a field the app shows again
  later, only in records this run created. A bold `x` or a dialog means the app renders
  user input as HTML.
- **Roles:** open each admin or owner route signed out and as a normal user, by URL; act on
  another user's record by changing an id in the URL. Expected is a refusal, not the page.
- **Navigation:** back after submit, refresh mid-flow, double-click a submit button, open
  the same form in a second step after the first was saved.
- **States:** the empty, error and success state of each screen that the UI contract or
  flow doc names; what a failed save shows.
- **Lists:** sort, filter and search with no match, one match, and special characters;
  paging past the last page.
- **Signals on every page:** console errors, failed or 4xx/5xx requests, text that leaks
  internals (stack traces, SQL, file paths).

## Severity

Judged by what a user of the system loses:

- **Critical:** a core flow (sign-in, checkout, saving data) is blocked, data is wrong or
  lost, or a user reaches what their role must not reach; no workaround.
- **Major:** a core feature is broken, but the user can still reach the goal another way.
- **Minor:** a secondary feature (sorting, filtering, a message's wording) is wrong.
- **Trivial:** cosmetic; nothing the user does is affected.

When unsure between two levels, pick the lower one.

## `explore.md` layout

```
# Explore: <app> at <URL>

<N> finding(s) (<n> Critical, <n> Major, <n> Minor, <n> Trivial) in <n> of <n> charters.
Run: <date>, browser <name, headless>, accounts <roles used>.

## 1. <title: what goes wrong, where>

Severity: <level>. Charter: <flow>.

Steps (from a fresh page):
1. ...

Expected: <quote> (`<doc path>`)
Actual: <exact text or behaviour>
Evidence: [screenshot](screens/01-<slug>.png); console: `<first error line>`;
network: `<METHOD> <path> -> <status>`
Reproduced: 2 of 2.

## Coverage

| Charter | Source | Status | Notes |
|---|---|---|---|
| <flow> | `docs/flows/<file>.md` | explored / partly / skipped | <reason when not explored; "blocked by finding N: <what it hid>"; "data made through the API: <route>"> |

## Not reproduced

- <what was seen once, and what the second attempt showed>

## Data created

- <records created, with their marker>
```

Paths in the report are relative to the report file.

## Defect draft layout (`defects/DEF-NN-<slug>.md`)

Numbered on from the highest `DEF-NN` already in the folder. A field with no content is
left out.

```
# DEF-NN: <title>

| Field | Entry |
|---|---|
| **Title** | <title> |
| **Source** | explore run `<run folder>` against <URL> |
| **Browsers / Devices** | <browser>, headless |

## Description

<one or two sentences>

## Steps to reproduce

1. ...

## Actual

## Expected

## Evidence

## Severity (guess)
```
