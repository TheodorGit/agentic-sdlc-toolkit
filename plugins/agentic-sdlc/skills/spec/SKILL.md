---
name: spec
description: Asks the user the few questions that frame a feature or product, drafts the details for them to review, then writes a short spec in docs/spec/, with a UI contract for UI work, checkable acceptance criteria, labelled assumptions and open questions. Use when asked to spec, scope or define requirements for something before planning it.
argument-hint: "[topic, e.g. a small todo API]"
model: opus
---

# Write a spec: frame, draft, decide

The user decides what the thing is; you draft how it behaves; the user reviews the draft.
Nothing goes into the spec as a decision unless the user made it. Defaults the user did
not change are labelled **Assumption**; anything unsettled goes to **Open questions**.
This skill writes one new file and nothing else. It never overwrites a file, commits or
pushes.

## 1. Topic and output path

- The topic is `$ARGUMENTS`. If it is empty, ask what to spec before anything else.
- The output path is `docs/spec/<YYYYMMDD>-<slug>.md` under the repo root (the current
  directory if it is not a git repo): today's date as you know it, and a slug of at most 5
  words from the topic (lowercase, words joined by `-`).
- If that file exists, do not touch it. Ask for another path, offering the same name ending
  in `-2` (then `-3`) first. Ask again if that one exists too. Never write over an existing
  file.
- Read the repo's `README.md`, `AGENTS.md`, `CLAUDE.md` and existing `docs/spec/` files, and
  these docs, each only if present: the docs index (`docs/README.md` or `docs/INDEX.md`),
  `docs/architecture.md`, the `docs/flows/*.md` the index links for flows the topic touches,
  and `docs/design-brief.md` when the topic has a UI. Anything they already settle (stack,
  roles, existing labels and messages) is not asked again; cite it as given. Keep the list
  of docs you read for the spec's `Reads:` line.

## 2. Frame: ask what shapes everything, before drafting

Ask with `AskUserQuestion`, in one round where possible, only the framing questions the
topic and repo do not already answer:

- **Purpose:** why this exists and what it will be used for.
- **Users:** who uses it, and how (people in a UI, developers calling an API, a script).
- **Stack and runtime:** language, framework, data store, where it runs.
- **Already decided:** anything the user has fixed, including what it must not do.

Options here are examples, not a menu: say in the question that a typed answer is
welcome. Free text the user writes is the strongest signal in the interview; build on it.
If an answer changes what the thing is for (a demo becomes a test bed, an internal tool
becomes public), re-derive what follows from the new purpose instead of carrying on with
the old one. A follow-up framing round is only for a question that shapes everything else
(purpose, users, platform, stack). A detail question, such as where a file lives or which
fields a record has, belongs in the draft (Draft the details) or in Ask only the real decisions left.

## 3. Draft the details, then review them

From the framing, draft the details yourself:

- **Scope** for this version, and **Later** for what clearly belongs to a future version.
- **Flows:** trigger, steps, result, and the error cases that matter.
- **Acceptance criteria:** one per flow, scope item and important error case. Each is
  **checkable**: a test or a person can say pass or fail without asking anyone. "Fast" is
  not checkable; "a list request for 100 items returns in under 200 ms on the dev
  machine" is.
- **Contract details** where they apply: data fields, endpoints, error shape, limits.
- **UI contract**, for UI work only, numbered `UI-1`, `UI-2`, ... so a plan's Coverage table
  can cite each item: routes or screens and which roles can open each; exact labels, buttons
  and messages (an existing one quoted from the flow doc or code with its path, a new one
  marked `(new)`); the empty, error and success states of each screen; the test data a test
  needs (seed records, accounts, edge values).
- **Constraints** that follow from the stack and purpose.

Present the draft for review with `AskUserQuestion`: group the items (scope, flows,
criteria, UI contract, constraints), `multiSelect`, and ask which to keep. Put the exact
wording in each option so the user sees what they keep. The user can drop, keep or rewrite
any item ("Other").

- **Every acceptance criterion and UI contract item is shown**, because tests will assert
  them word for word. A question holds at most 4 options and a call at most 4 questions, so
  split a group over as many questions as it needs (for example "Criteria 1 of 3") and use a
  second call when one is not enough. Scope, flows and constraints are shown in full the
  same way.
- Only Contract (the API and data contract) and Risks may skip review; they go in as
  labelled drafts.

- An item the user kept or rewrote is a decision and goes in the spec as written.
- Anything the user never saw goes in marked **Assumption**: items they skipped with
  "keep the rest" or "good enough", and anything you add yourself without asking, such as
  Risks, a version number in Stack, or the Contract. A whole section the user never saw
  opens with the line `Assumption: drafted, not reviewed.`
- A dropped item is gone. Do not ask about it again and do not move it to Non-goals,
  Later or Open questions unless the user put it there.

## 4. Ask only the real decisions left

After the review, ask about an item only if all three hold:

1. the answer changes what gets built;
2. no sensible default exists;
3. the user has not already answered it, in any form, in this conversation.

Never ask about an option the user did not pick, a feature nobody mentioned, or a
"contradiction" that is really two compatible statements (for example "isolate users"
and "cross-user errors are low priority"). Anything that fails the three tests but is
still unknown goes to Open questions without asking. If the user says to stop, stop
asking and write the spec with what you have.

## 5. Check consistency, then write the spec

Before writing, check every kept item against every later answer. Later decisions win:
if a choice in Ask only the real decisions left made an earlier item wrong (a server-side redirect after the user
picked a client-side UI), reword the item to fit. Every feature an item relies on must
appear in Scope, Contract or UI contract; if one does not (a seeded bug in pagination when there is no
pagination), fix the item or move the gap to Open questions. Every label, button or message
in the UI contract either carries a path where Grep finds it now, or is marked `(new)`; fix
any that does neither. List each such change in the report. This is a consistency fix, not a new decision: never change what the user chose.

Create the folder if needed and write the file with the Write tool. Plain ASCII. Short
sections, bullets over prose. Leave out a section with no content, except **Acceptance
criteria** and **Open questions**, which are always present ("None" if empty). Non-goals
are things this will never do; Later is not yet. The `Reads:` line lists the docs you read
in Topic and output path: the plan is written later, in another session, and this line is the only record
of what the spec was built on.

```markdown
# Spec: <topic>

Written from an interview on <YYYY-MM-DD>. Items marked Assumption were not shown to the
user for review; open questions are not decided.

Reads: <repo-relative paths of the docs read under Topic and output path>

## Purpose
## Users
## Stack and runtime
## Scope
## Later
## Non-goals
## Flows
### <flow name>
- Trigger:
- Steps:
- Result:
- Errors:
## Contract
## UI contract
- UI-1: <route, label, state or test data item>
## Acceptance criteria
- AC-1: <checkable statement>
## Constraints
## Risks
## Open questions
- <question>
```

## 6. Report

Reply with only:
- the path written;
- the count of flows, acceptance criteria, UI contract items, assumptions and open questions;
- each item the consistency check reworded or recorded as an Assumption, old and new wording;
- the open questions themselves;
- one line: "Next: in a fresh session, /agentic-sdlc:dev <path written>. It loads plan-change, which writes the plan,
  starting `Spec: <path written>`, with a `## Coverage` row per acceptance criterion and UI
  contract item."

Do not restate what the user kept or checks that changed nothing.
