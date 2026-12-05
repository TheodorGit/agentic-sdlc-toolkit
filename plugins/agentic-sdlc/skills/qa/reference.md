# The testing standard

The standard every QA task applies. Each item names its source in brackets:

- [Best practices]: Anthropic, Claude Code best practices,
  https://code.claude.com/docs/en/best-practices.
- [Test pyramid]: Ham Vocke, "The Practical Test Pyramid" (martinfowler.com).
- [SWE at Google 11] and [SWE at Google 12]: Software Engineering at Google, ch. 11
  "Testing Overview" and ch. 12 "Unit Testing".
- [Established practice]: common test design practice with no single source quoted here.

Work through the sections in order: the criteria say what to test, the risks say how hard,
the techniques say which cases, the level says where each test lives, and the last section
says whether a test that exists counts.

## 1. Criteria review

The acceptance criteria are what the tests must check, so a criterion nobody can test is a
problem with the criterion, not with the tests. Review them first. For each `AC-n` and `UI-n`:

- [ ] **Pass or fail without asking anyone.** A test or a person can decide it from the
  criterion alone. Claude works best with "something it can run that comes back pass or
  fail" [Best practices].
- [ ] **One meaning.** Two readable meanings (inclusive or exclusive limit, rounded or
  truncated, per item or per order) is a finding [Established practice].
- [ ] **Negative scenarios.** A change that takes input but says nothing about invalid input,
  an empty input or a failure is missing criteria [Established practice].
- [ ] **Combinations agree.** Where criteria combine conditions, lay them out as a table of
  every combination: a combination no criterion decides, or two criteria that decide it
  differently, is a finding [Established practice].

A problem found here is reported, not fixed: the plan belongs to whoever wrote it.

## 2. Risk analysis

Look past the criteria at what the change could break, and spend the testing where a failure
would hurt most: "test everything that you don't want to break" [SWE at Google 11]. Before
choosing tests, work out what the change can reach [Established practice]. Check each:

- [ ] **Every caller of a changed function**, not only the one the plan names.
- [ ] **Shared helpers** the change edits or now relies on.
- [ ] **Data and schema changes**: stored formats, migrations, defaults for old records.
- [ ] **Error paths**: what happens when a call fails, times out or gets nothing back.
- [ ] **Inputs from users or other systems**: anything not built by this code.

Give each risk a level from how likely it is and how much harm it does [Established
practice]:

| Level | When |
|---|---|
| high | harmful (wrong money, lost or corrupted data, a security hole, a main flow broken), unless the change clearly cannot cause it |
| medium | likely but cheap to recover from, or harmful but clearly unlikely |
| low | unlikely and cheap to recover from |

A high risk gets more than a happy-path test and is tested first; a low risk can stop at one
test.

## 3. Techniques

Pick the techniques that fit the input or the behaviour. One criterion often needs several.
All are established test design practice [Established practice].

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
- [ ] **Exploratory testing** for what the scripted tests miss in a running app: hand it to
  `/agentic-sdlc:explore`.

A happy-path test alone shows the code works once. It does not show where it stops working.

## 4. Level

- [ ] **The lowest level that can observe the behaviour.** Test one component on its own when
  the behaviour lives inside it; go up a level only when the behaviour lives in how
  components work together [Established practice].
- [ ] **Most tests are small unit tests.** "Write _lots_ of small and fast _unit tests_."
  [Test pyramid]. Google aims for "a mix of around 80% of our tests being narrow-scoped unit
  tests" [SWE at Google 11].
- [ ] **Fewer at each level above.** "The more high-level you get the fewer tests you should
  have." [Test pyramid]. An e2e test is for a user flow, not for a boundary a unit test can
  reach.
- [ ] **Through the public interface.** "make calls against its public API rather than its
  implementation details" [SWE at Google 12]. "Don't reflect your internal code structure
  within your unit tests. Test for observable behaviour instead." [Test pyramid].

Level words used in reports: `unit` (one component in isolation), `integration` (components
or a real dependency together), `e2e` (through the UI or the deployed app).

## 5. Judging a test

A test that exists counts as covering an item only if it passes every check here. A test
that fails one is a finding, and the item is still uncovered.

- [ ] **It asserts the behaviour, not only that the code ran.** "code coverage only measures
  that a line was invoked, not what happened as a result" [SWE at Google 11]. A test that
  calls the function and asserts nothing, or only that it did not raise, covers nothing.
- [ ] **One behaviour per test, named after it.** "write a test for each _behavior._"
  [SWE at Google 12]. "A clear test is one whose purpose for existing and reason for
  failing is immediately clear." [SWE at Google 12]. A test named after a criterion must
  assert what that criterion says.
- [ ] **State over mock interactions.** "Interaction tests tend to be more brittle than state
  tests." [SWE at Google 12]. Prefer asserting the result or the stored state over asserting
  that a mock was called; a test of a mock tests the mock.
- [ ] **No logic in the test.** "in test code, stick to straight-line code over clever
  logic" [SWE at Google 12]; "a test should be obvious upon inspection" [SWE at Google 11].
  No loops or branches that compute the expected value.
- [ ] **Its failure message names expected and actual.** It "should clearly express the
  desired outcome, the actual outcome, and any relevant parameters" [SWE at Google 12]. A
  plain `assert x == y` in pytest does this; `assert ok` does not.
- [ ] **It would not break on an unrelated change.** "a brittle test is one that fails in
  the face of an unrelated change to production code" [SWE at Google 12]: no asserting on
  private helpers, call order or incidental formatting.

## Reporting

The report lists every gap, every failing test, every weak criterion and every risk left
untested, and the verdict follows from them by rule, so nothing is folded into a softer
summary. Testing by someone other than the author is the point of a QA session: "A second
session is also the easiest independent reviewer you can get" [Best practices].
