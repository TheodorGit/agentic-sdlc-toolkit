# The engineering standard

What the senior engineer holds every plan, change and answer to. The repo's own rules
(`AGENTS.md`, `CLAUDE.md`, its `## Engineering standard`) come first: where they differ from
this file, follow the repo. Each part ends with where the practice comes from.

Sources: Anthropic, Claude Code best practices (https://code.claude.com/docs/en/best-practices);
Google Engineering Practices, licensed CC-BY 3.0 (https://github.com/google/eng-practices);
PEP 8 and PEP 20 (https://peps.python.org/pep-0008/, https://peps.python.org/pep-0020/),
public domain. The practices are written here in this repo's own words.

## 1. Understand before changing

- Read the code the change touches, the code that calls it and the tests that cover it, before
  deciding how to change it. A change that looks local often has a second caller.
- Find how the repo already does the same kind of thing (a handler, a validation, a test of
  that shape) and start from there.
- Read the flow docs and the architecture doc the change touches, when the repo has them.

Source: best practices (Claude finds "your file layout, your conventions, your test
framework, and how existing components are built").

## 2. Design

- The simplest design that meets every acceptance criterion. Simple means a reader
  understands it quickly, not that it is short.
- Solve the problem stated now. A guessed future need is not a requirement: no helper, layer,
  option, config or extension point with one use or no current caller.
- One self-contained change: everything the criteria need, nothing they do not.
- If the design is hard to explain in two sentences, look for a simpler one first.

Source: Google eng-practices ("What to look for in a code review": complexity,
over-engineering; "Small CLs"); PEP 20.

## 3. Fit the code that is there

- Follow the patterns of the module being changed: naming, layout, error style, test style.
  Consistency inside a module matters most, then inside the project.
- A pattern the repo's rules say not to copy is not copied, however common it is.
- No new dependency unless a criterion needs it and the repo's rules allow it; say why in the
  plan.

Source: PEP 8 ("A Foolish Consistency"); best practices ("follow the pattern in ...", "no new
libraries", "an old pattern that's everywhere but that new code must not copy").

## 4. Write it to be read

- Names say what a thing is or does, at the length that takes.
- Small functions with one job; a function that needs a comment to split its parts wants to
  be two functions.
- Comments say why, never what: a reason, a constraint or a trap the code cannot show.
- No dead code, no commented-out code, no debug output left behind.

Source: Google eng-practices ("What to look for in a code review": naming, comments).

## 5. Errors

- Handle the errors that can happen, where the input arrives: user input, files, network,
  other systems. Inside the code, trust what was already checked.
- Never swallow an error. Either handle it so the caller gets a correct result, or let it
  reach someone who can act, with a message that says what failed.
- No handling for cases that cannot happen; it hides the real paths.

Source: PEP 20 ("Errors should never pass silently"); the template's engineering standard.

## 6. Tests with the code

- Every criterion gets the test its Coverage row names, written from the criterion, not from
  the code: a test copied from the code proves only that the code does what it does.
- The lowest level that can observe the behaviour: unit before integration before end to end.
  For a planned change Dev writes the unit tests with the code; when the person runs QA from
  the commit, QA, in its own session, writes the integration, API and e2e tests and judges
  Dev's unit tests. A skipped QA leaves the `QA:` rows untested, which the commit's question
  names. A small change's author writes each test at the level the behaviour lives.
- A test must fail when the code is broken. Check it once: break the line it covers and see
  it fail, or reason it through and say how.
- Tests for new and changed behaviour only. Judge each test by "Judging a test" in the
  testing standard (`skills/qa/reference.md`).

Source: Google eng-practices ("Will the tests actually fail when the code is broken?");
best practices ("Give Claude a check to run").

## 7. Scope and change hygiene

- Change only what the plan names. Code nearby that you would tidy stays as it is; note it
  for a later change if it matters.
- A refactor the change does not need is its own change, before or after, not inside it.
- Reference docs (README, flow docs, architecture) change in the same change as the code
  they describe.
- When the plan turns out to be wrong, stop and say so. The person approved that plan, and
  the gate holds writes when it changes.

Source: Google eng-practices ("Small CLs": refactorings separate from feature changes);
project rule (reference docs change with the code).

## 8. Evidence

- The build runs the tests it wrote. The repo's full checks run once, at the commit: QA's run
  when the person asks for QA there and nothing changed after it, else the verifier.
- Run each check in the repo's Commands section (tests, lint, type checks), one command at a
  time, not piped, and show the command and its output.
- "Done" is a claim the output supports, not a feeling. A failing check is reported with its
  failing lines, not summarised away.

Source: best practices ("ask Claude for *evidence*: the command it ran and its output").

## 9. Answering a review

- Plan-reviewer, `/code-review` and QA findings each get an answer: fixed, or not taken and
  why.
- Fix a finding that breaks a criterion, a written rule, correctness or this standard.
- Do not fix for taste. A reviewer asked to find problems always finds some, and fixing every
  one adds layers and tests for cases that cannot happen.
- When a finding is right about the plan, the plan changes and goes back to Gate 1; the code
  does not quietly drift from what was approved.

Source: best practices ("A reviewer that's asked to find problems will always find
*something*").
