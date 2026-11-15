# triage-failures reference

## Formats the script reads

| Input | Detected by | Status rules |
|---|---|---|
| JUnit XML file, or a folder of them | `.xml` with root `<testsuites>` or `<testsuite>` | `<failure>` failed, `<error>` error, `<skipped>` skipped |
| Playwright JSON reporter | `.json` with `config` and `suites` | Test `status`: `expected` passed, `unexpected` failed, `flaky` flaky, `skipped` skipped. The last entry of `results[]` gives the error and attachments. Browser = `projectName` |
| Jest `--json` | `.json` with `testResults` and `numTotalTests` | `failed` failed; `pending`, `todo`, `skipped`, `disabled` skipped. A test file that failed to run is one `error` |
| pytest-json-report | `.json` whose `tests[]` have `nodeid` and `outcome` | `xfailed` skipped, `xpassed` passed, `error` (setup/teardown) error, `rerun` flaky if the final call passed, else failed. A summary-only report (no `tests`) cannot be read |
| Allure results folder | `*-result.json` files | Retries share a `historyId`; the latest `stop` decides. `broken` and `unknown` are errors; passed after a failed try is flaky |
| Failures JSON (below) | `.json` with a `tests` list | As written |

Anything else exits 3. Then either write the failures JSON, or make the runner write JUnit
next time:

| Runner | JUnit output |
|---|---|
| pytest | `pytest --junitxml=report.xml` |
| Playwright | `npx playwright test --reporter=junit` (file via `PLAYWRIGHT_JUNIT_OUTPUT_NAME`) |
| Jest | `jest-junit` reporter |
| Vitest | `vitest --reporter=junit --outputFile=report.xml` |
| Cypress | `mocha-junit-reporter` |
| Maven / Gradle | Surefire and Gradle test reports are JUnit XML already |
| Go | `go-junit-report` |
| .NET | `dotnet test --logger junit` (JunitXml.TestLogger) |
| Robot Framework | `robot --xunit report.xml` |

`flaky` tests are not counted as failed; "What was tested" lists them.

## Failures JSON

For a format the script does not know. One object, UTF-8:

```json
{
  "run": {"label": "nightly", "started": "2026-11-14T02:00:00+00:00", "env": "staging, firefox"},
  "tests": [
    {
      "id": "tests/test_products.py::test_sort_by_price",
      "flow": "BROWSE",
      "title": "Sort by price, low to high",
      "status": "failed",
      "message": "AssertionError: Locator expected to have Value 'lohi'",
      "details": "E   AssertionError: Locator expected to have Value 'lohi'\nE   Actual value: az",
      "expected": "prices in ascending order",
      "actual": "the grid kept name order",
      "evidence": ["C:/runs/run_12/evidence/sort/screen.png"],
      "browser": "Firefox 144",
      "steps": ["Sign in", "Open the catalogue", "Pick 'Price (low to high)'"]
    }
  ]
}
```

| Field | Required | Meaning |
|---|---|---|
| `run.label`, `run.started`, `run.env` | no | Shown on the report's `Run:` line and in defect drafts |
| `tests[].id` | yes | Unique test id, such as a pytest node id |
| `tests[].status` | yes | `passed`, `failed`, `error`, `skipped` or `flaky`. List passing tests too, so the `of M` count and "What was tested" are right |
| `tests[].flow` | no | The area or user flow (default `tests`) |
| `tests[].title` | no | Human title (default: the id) |
| `tests[].message` | no | The first error line, exactly as recorded, exception type in front when the run has it (`TimeoutError: ...`): classification reads it |
| `tests[].details` | no | The error lines (not the whole traceback), shown folded in the report |
| `tests[].expected`, `tests[].actual` | no | What the check wanted and what it got, only when the run recorded them |
| `tests[].evidence` | no | Screenshot, trace, video or log paths, absolute or relative to the JSON file. The first image becomes the inline screenshot |
| `tests[].browser` | no | Browser or device, for defect drafts |
| `tests[].steps` | no | Steps to reproduce, only if the run recorded them |

## Guesses JSON

```json
{"fingerprint": "4c9dc2a35b31",
 "causes": {"1": {"cause": "cart_total drops the last item", "severity": "Critical",
                  "why": "every order is undercharged"}}}
```

`fingerprint` is the value on the report's second line; it changes when the input or the
grouping changes, so guesses cannot land on the wrong root cause. Keys are root cause
numbers. `severity` is Critical, Major, Minor or Trivial. `cause` and `why` are one line
each. A root cause left out reads "unknown".

## What the script does

- **Root cause** = (reason, first error line with numbers, ids, hex addresses, temp paths
  and short quoted strings masked). Groups are ordered by test count. Failures worded
  differently stay apart even when they are one problem.
- **First error line:** pytest's `E` lines first; else the message, unless it is
  Playwright's `file:line:col title`; else the last line of a Python traceback. ANSI colour
  codes are removed when reading.
- **Reasons**, checked in this order:

| Reason | When |
|---|---|
| System unreachable | Connect errors and `URLError`, connection refused, name not resolved |
| Bad HTTP status | `HTTPStatusError`/`HTTPError`, or a 4xx/5xx status in the first line |
| Contract mismatch | `ValidationError`/`SchemaError`, "validation error" |
| Page did not show | Playwright `Locator expected ...` or `expect(locator)` / `expect(page)` |
| Timeout | Any `*Timeout*` type, "Timeout ...ms exceeded", "Test timeout of ...ms exceeded", "Timed out" |
| Unreadable data | `JSONDecodeError`, `ValueError`, `KeyError`, `TypeError`, `AttributeError`, `IndexError`, a JS `SyntaxError` about JSON |
| Value mismatch | `AssertionError`, `assert a == b`, `expect(received)` |
| Other | anything else |

- **Actual vs expected:** JSON fields; else pytest `assert actual == expected`; else
  `Expected ...:` / `Received ...:` or `Actual value:` lines; else Actual is the first error
  line and Expected is left out.
- **Per root cause**, Actual, Expected and the folded traceback come from its first test
  (the last 60 lines of a long traceback); Scope lists every test in the group.
- **Screenshots** are copied into `screens/` next to the report (next to the drafts when
  there is no `--out`) as `NN-<slug>.png`, with no spaces, and the report and drafts link
  the copy: many previewers show no image from outside the report's folder or from a path
  with spaces. A screenshot that cannot be read is linked where it was recorded. Nothing is
  copied when the report only goes to stdout.
- **Paths** in the report are relative to the report file, in defect drafts to the drafts
  folder. A path with spaces or parentheses is written as `<path>`.
- **Times** are shown as `2026-10-17 12:09:19 UTC` (the offset kept when it is not UTC);
  a value that is not ISO 8601 is shown as recorded.
- **Defect drafts** are `DEF-NN-<slug>.md`, numbered on from the highest `DEF-NN` already in
  the folder. A field with no content is left out.
- **Never overwrites:** an existing `--out` path exits 2; drafts take the next free number.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Report written or printed (failures or not), or `--new-workdir` folder made |
| 2 | Input unreadable, or `--out` already exists |
| 3 | Unknown format: write the failures JSON |
| 4 | Guesses rejected: fingerprint mismatch, unknown root cause number, bad severity, multi-line value |
