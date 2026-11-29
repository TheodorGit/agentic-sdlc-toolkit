# explore reference

## Heuristics for each charter

Walk the flow once as written, then apply every heuristic below. Each charter's checklist
marks each id applied (what was tried) or `n/a` (why it does not fit the flow).

- **H-1 Inputs, per field:** for each input the flow has: empty, spaces only, leading and
  trailing spaces, each stated limit and one past it, very long (300+ characters, longer
  than a typical column or label is built for) where no limit is stated, wrong type (letters
  in a number field), non-ASCII (accents, emoji, right-to-left), a duplicate of an existing
  record.
- **H-2 Markup, per shown field:** every text field the app shows again (name, title, label,
  comment), each one separately, with `<b>x</b>` and
  `<img src=x onerror="document.title='XSS-<field>'">`, only in records this run created.
  Then open every screen that shows that field, for every role, admin screens included. A
  bold `x` or a page title starting `XSS-` is a finding. Never use alert, confirm or prompt
  in a payload: a dialog stops the browser until it is closed.
- **H-3 State:** for any record with a lifecycle (pending/approved, draft/published,
  active/disabled), write a state table before testing: one row per state, one column per
  view and role, each cell what the docs say should happen. Check every cell, the first state
  before any change. Also the empty, error and success state of each screen the UI contract
  or flow doc names, and what a failed save shows. Example below.
- **H-4 Roles:** every route an admin or owner uses, pages and API, reads and writes, opened
  by URL signed out and as another role. An id changed in the URL to reach another user's
  record. Expected is a refusal, not the page.
- **H-5 Variety:** each list and detail action on at least two records, one unlike the rest:
  an id or slug that differs from its display name, punctuation, a long value.
- **H-6 Search and filter:** once per field the docs say is searched, with a word only that
  field holds. Upper and lower case. `%`, `_` and `\`. No match, one match. Filters combined.
  Sort, and paging past the last page.
- **H-7 Navigation:** back after submit, refresh mid-flow, a double-clicked submit, the same
  form in a second step after the first was saved.
- **H-8 Signals on every page:** console errors, failed or 4xx/5xx requests, text that leaks
  internals (stack traces, SQL, file paths).
- **H-9 Checks that lock:** lockout, rate limits, anything that can block the account the run
  uses. They run last, after every other charter.

### Example: a state table (H-3)

A comment that needs approval before it is public. Written before testing, from the docs:

| State | Public list | Public detail | Count badge | Admin queue | Dashboard |
|---|---|---|---|---|---|
| pending | absent | absent | not counted | present | counted as pending |
| approved | present | present | counted | absent | counted as approved |
| rejected | absent | absent | not counted | absent | counted as rejected |

Each cell is checked, starting with every cell of the pending row right after the comment is
made, before anyone moderates it. A cell that does not match is a finding.

## Charter list and charter files

`explore_check.py` checks both files against these rules and names each one broken.

**`<run>/charters.json`**, written in step 2: every charter in order, each with a non-empty
`charter` and `source`. A charter skipped now has `"status": "skipped"` and a `reason`, and
no file. Every other one names its file under `charters/` in `file` (letters, digits, `.`,
`_`, `-`, ending `.json`; no two the same). Every `docs/flows/*.md` is the `source` of some
entry.

**`<run>/scope.json`**, written only by `explore_check.py <run> --scope` (the report hook
blocks a hand-written one): the base ref, the changed paths, the `touched` flows with the paths
that touched them, and the `untouched` flows. When it exists:

- the reason `not touched by the change` fits only a flow it lists as untouched, and needs
  `scope.json` to exist at all;
- a touched flow may be skipped, in `charters.json` or in its charter file, only with the exact
  reason `outside the focus`. A blocker in a touched flow makes its charter `partly`.

```json
{"charters": [
  {"file": "01-sign-in.json", "charter": "Sign in", "source": "docs/flows/sign-in.md"},
  {"file": "02-browse-items.json", "charter": "Browse items", "source": "docs/flows/browse-items.md"},
  {"charter": "Export", "source": "docs/flows/export.md", "status": "skipped",
   "reason": "outside the focus"}]}
```

**`<run>/charters/<file>`**, written in step 3, first with every `result` and `observed`
empty, then again with them filled:

- `status`: `explored`, `partly` or `skipped`. `skipped` needs only a `reason`. `partly`
  needs a `reason` and `not_reached`, the ids not reached; every other id and at least one
  `applied` id stay required. `explored` needs all nine ids. `notes` (optional) holds the
  coverage Notes text, such as "data made through the API: <route>".
- `actions`: every list and detail action the walk met. `searched_fields`: every field the
  flow doc says search or filter covers, each with `field` and the `doc` line.
- `heuristics`: per id, `{"status": "n/a", "why": ...}` or `{"status": "applied", "items":
  [...]}`. An item has a `target`, what was `tried`, and a `result`. H-3 has `state_table`
  rows instead: a `state` and `cells`, each with `view`, `expected` and `observed`.
- H-5 has an item for every action, with `records`: two or more, each an `id` and `unlike`
  (true or false), at least one `unlike: true` with a `why`. H-6 has an item for every
  searched field, with the `word` only that field holds. While `actions` or
  `searched_fields` is not empty, H-5 or H-6 cannot be `n/a`.
- H-9 results may stay empty until the H-9 checks run at the end.

```json
{"status": "explored", "reason": "", "notes": "",
 "actions": ["open item list", "open item detail"],
 "searched_fields": [{"field": "title", "doc": "search matches the title or the summary"},
                     {"field": "summary", "doc": "search matches the title or the summary"}],
 "heuristics": {
   "H-1": {"status": "applied", "items": [
     {"target": "title field", "tried": "empty, spaces only, 300 characters, emoji", "result": ""}]},
   "H-2": {"status": "applied", "items": [
     {"target": "title shown on the item page", "tried": "markup payload in the title", "result": ""}]},
   "H-3": {"status": "applied", "state_table": [
     {"state": "draft", "cells": [
       {"view": "public list", "expected": "absent", "observed": ""},
       {"view": "owner's list", "expected": "present", "observed": ""}]},
     {"state": "published", "cells": [
       {"view": "public list", "expected": "present", "observed": ""},
       {"view": "owner's list", "expected": "present", "observed": ""}]}]},
   "H-4": {"status": "applied", "items": [
     {"target": "edit page by URL", "tried": "signed out, then as another user", "result": ""}]},
   "H-5": {"status": "applied", "items": [
     {"target": "open item list", "tried": "list with both records", "records": [
       {"id": "garden-chair", "unlike": false},
       {"id": "chair-2", "unlike": true, "why": "slug differs from its title Garden chair (blue)"}],
      "result": ""},
     {"target": "open item detail", "tried": "detail of both records", "records": [
       {"id": "garden-chair", "unlike": false},
       {"id": "chair-2", "unlike": true, "why": "slug differs from its title Garden chair (blue)"}],
      "result": ""}]},
   "H-6": {"status": "applied", "items": [
     {"target": "title", "word": "chair", "tried": "word only the title holds", "result": ""},
     {"target": "summary", "word": "weatherproof", "tried": "word only the summary holds", "result": ""}]},
   "H-7": {"status": "applied", "items": [
     {"target": "create form", "tried": "double-clicked submit, back after submit", "result": ""}]},
   "H-8": {"status": "applied", "items": [
     {"target": "every page of the flow", "tried": "console and network after each step", "result": ""}]},
   "H-9": {"status": "n/a", "why": "nothing in this flow can lock the account"}}}
```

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

<the output of explore_check.py <run> --coverage, as printed:>
| Charter | Source | Status | Heuristics | Notes |
|---|---|---|---|---|
| <flow> | `docs/flows/<file>.md` | explored / partly explored / skipped | <ids applied; then `n/a <id>: <why>`; then `not reached: <ids>`> | <reason and notes from the charter file> |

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
