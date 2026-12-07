# The testing standard

The standard every QA task applies. [Best practices] marks an item taken from Anthropic's
Claude Code best practices, https://code.claude.com/docs/en/best-practices; the rest is
common testing practice in this repo's own words. Work through the sections in order: the criteria say what
to test, the risks say how hard, the techniques say which cases, the level says where each
test lives, and the last section says whether a test that exists counts.

## 1. Criteria review

The acceptance criteria are what the tests must check, so a criterion nobody can test is a
problem with the criterion, not with the tests. Review them first. For each `AC-n` and `UI-n`:

- [ ] **Pass or fail without asking anyone.** A test or a person can decide it from the
  criterion alone, by running something that comes back pass or fail [Best practices].
- [ ] **One meaning.** Two readable meanings (inclusive or exclusive limit, rounded or
  truncated, per item or per order) is a finding.
- [ ] **Negative scenarios.** A change that takes input but says nothing about invalid input,
  an empty input or a failure is missing criteria.
- [ ] **Combinations agree.** Where criteria combine conditions, lay them out as a table of
  every combination: a combination no criterion decides, or two criteria that decide it
  differently, is a finding.

A problem found here is reported, not fixed: the plan belongs to whoever wrote it.

## 2. Risk analysis

Look past the criteria at what the change could break, and spend the testing where a failure
would hurt most. Before choosing tests, work out what the change can reach. Check each:

- [ ] **Every caller of a changed function**, not only the one the plan names.
- [ ] **Shared helpers** the change edits or now relies on.
- [ ] **Data and schema changes**: stored formats, migrations, defaults for old records.
- [ ] **Error paths**: what happens when a call fails, times out or gets nothing back.
- [ ] **Inputs from users or other systems**: anything not built by this code.

Give each risk a level from how likely it is and how much harm it does:

| Level | When |
|---|---|
| high | harmful (wrong money, lost or corrupted data, a security hole, a main flow broken), unless the change clearly cannot cause it |
| medium | likely but cheap to recover from, or harmful but clearly unlikely |
| low | unlikely and cheap to recover from |

A high risk gets more than a happy-path test and is tested first; a low risk can stop at one
test.

## 3. Techniques

Pick the techniques that fit the input or the behaviour. One criterion often needs several.

- [ ] **Equivalence partitions**, when an input splits into groups the code should treat
  alike. One test per group, and the invalid groups count as much as the valid ones.
- [ ] **Boundary values**, when an input is ordered (numbers, lengths, dates, counts) and has
  a limit: off-by-one mistakes live at the edges. Test the boundary and the value on each
  side (for a limit of 1 to 10: 0, 1, 2 and 9, 10, 11); the outer pair alone misses a check
  written as `==` instead of `<=`.
- [ ] **Decision table**, when the outcome depends on a combination of conditions. One test
  per combination that changes the outcome.
- [ ] **State transitions**, when behaviour depends on what happened before (logged in or
  out, draft or published, locked). Test the allowed transitions and the ones that must be
  refused.
- [ ] **Error guessing**, always, after the others. Ask of each input and output: empty,
  missing, wrong type, too long, duplicate, rounding, off by one, a None from a
  collaborator, a failed call to another system.

A happy-path test alone shows the code works once. It does not show where it stops working.

## 4. Level

Each level finds a different kind of failure, and a change usually needs tests at more than
one. The words in the first column are the ones reports use.

| Level | What it tests | Use it for |
|---|---|---|
| `unit` | one function, class or module on its own | logic, calculations, boundaries and invalid inputs inside one component |
| `integration` | components together, or the code with a real dependency (database, queue, file system, another service); API tests through the HTTP layer count here | queries, stored data, the API contract (status, body, errors), wiring between modules |
| `e2e` | the running app through its UI, as a user | user flows, what the user sees, and the pieces working together end to end |

- [ ] **Who writes which level.** Dev writes the unit tests with the code, and QA judges them: a
  missing or weak unit test is a finding for Dev, never a test QA adds. QA writes the
  integration, API and e2e tests.
- [ ] **Pick the level where the behaviour lives.** A rounding rule lives in one function; a
  filter on approved rows lives in the query; a label shown after a save lives in the UI.
  Test each where it can be seen.
- [ ] **Each level for what only it can show.** Do not repeat a boundary at e2e that a unit
  test already pins, and do not stop at a unit test when the risk is in the query, the API
  or the flow.
- [ ] **Faster levels carry the detailed cases.** Many cases at the fast levels, a few
  representative ones at the slow levels: a slow test run is skipped more often.
- [ ] **Through the interface the level's users have.** A unit test calls the public
  functions, an integration or API test calls the API or the module boundary, an e2e test
  uses the UI. None asserts on internal structure.

## 5. Judging a test

A test that exists counts as covering an item only if it passes the checks for every test and
the checks for its level. A test that fails one is a finding, and the item is still
uncovered.

**Every test, at any level:**

- [ ] **It asserts the outcome, not only that something ran.** Coverage shows code ran, not
  that its result was right. A test that asserts nothing, or only that no error was raised,
  covers nothing.
- [ ] **One behaviour per test, named after it.** Its name says what it checks. A test named
  after a criterion must assert what that criterion says.
- [ ] **No logic in the test.** Straight-line steps a reader can check at a glance: no loops
  or branches that compute the expected value.
- [ ] **Its failure shows expected and actual.** A plain `assert x == y` in pytest or
  `expect(...)` in Playwright does this; `assert ok` does not.
- [ ] **Independent and repeatable.** It sets up the data it needs, passes alone and in any
  order, and gives the same result on every run: no dependence on another test, the clock,
  random values or a shared record it did not create.

**Unit:**

- [ ] **State over mock interactions.** Assert the result or the stored state rather than that
  a mock was called; a test of a mock tests the mock.
- [ ] **Through the public interface.** No asserting on private helpers, call order or
  incidental formatting, so it does not break on an unrelated change.

**Integration and API:**

- [ ] **The real dependency, or a faithful stand-in.** The database, queue or service the
  behaviour depends on is real (a test database, a local instance) or a fake that behaves
  like it; mocking it away turns the test back into a unit test.
- [ ] **The contract, not the inside.** Assert what a caller sees: the status, the response
  body, the stored rows, the message sent.
- [ ] **Its own data, cleaned up.** It creates the records it needs with unique values and
  leaves nothing that changes another test's result.

**E2E:** hold it to the `e2e-suite` checklist,
`${CLAUDE_PLUGIN_ROOT}/skills/e2e-suite/reference.md` (locators, web-first assertions, no
fixed waits, isolation).

## Reporting

The report lists every gap, every failing test, every weak criterion and every risk left
untested, and the verdict follows from them by rule, so nothing is folded into a softer
summary. Testing by someone other than the author is the point of a QA session: "A second
session is also the easiest independent reviewer you can get" [Best practices].
