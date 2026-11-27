# Plan: explore's heuristics, a per-charter checklist, and the model choice

## Problem

Scored against the 9 seeded bugs on the showcase app's `seeded-bugs` branch
(`docs/verification-log.md`, 2026-11-26 rows):

| Run | Model | Found | Turns |
|---|---|---|---|
| Full run 1 | Sonnet | 4 of 9, lockout seen once | 115 (107, then 8 after a resume) |
| Full run 2 | Sonnet | 4 of 9 | 114 |
| Baseline, wording of `61ee09a` | Opus | 7 of 9 | 303 |

The Sonnet runs never found three bugs, and each miss is a test-design choice the skill
leaves open:
- a public view checked only before feedback existed and after it was moderated, never
  while it was pending;
- a detail action tried on one record, whose name equals its slug, never on one that differs;
- markup put in the feedback text, never in the name.

Both models missed search dropping a field in some runs. Run 2 stopped by its own choice at
114 of 250 turns. Two more skill bugs showed in the Opus run:
- the suggested `onerror=alert(1)` payload opened a blocking dialog that no pre-approved
  tool can close;
- the run folder is picked in step 5, after step 4 has already taken screenshots, and Glob
  lists files, not folders.

`reference.md` has 7 one-line heuristics, no state analysis, nothing that forces them to be
applied, and no example.

The sources below cover each gap: Anthropic's skill authoring guide for the example, the
checklist and the model test; OWASP's testing guide for markup, roles and lockout; and
Hendrickson's *Explore It!* for charters, variations and states.

## Sources

Read 2026-11-26. Claims marked (book) come from a book and cannot be fetched; the reviewer
marks them unverified.

- Anthropic, Skill authoring best practices,
  https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices:
  - "Examples convey the desired style and level of detail to Claude more clearly than
    descriptions alone": the worked state-table example.
  - Feedback loops, "Run validator -> fix errors -> repeat" (the page's arrows written as
    `->`), and "Only proceed when validation passes": the per-charter checklist that must be
    filled before the report.
  - "Skills act as additions to models, so effectiveness depends on the underlying model. Test
    your Skill with all the models you plan to use it with": the Model section.
- Claude Code, Skills, https://code.claude.com/docs/en/skills: the `model` field sets the model
  "for the turn when you run this skill with `/name`"; explore is `disable-model-invocation`,
  so it always runs that way. `allowed-tools` grants "clear when you send your next message",
  which fits the logged loss of pre-approvals on a resumed session.
- OWASP Web Security Testing Guide v4.2:
  - Stored XSS (WSTG-INPV-02),
    https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/07-Input_Validation_Testing/02-Testing_for_Stored_Cross_Site_Scripting/:
    "identify all points where user input is stored into the back-end and then displayed by
    the application", and "All areas of the application accessible by administrators should be
    tested": H-2. Its example payloads use `alert(...)`; H-2 uses `document.title` instead,
    because a dialog stalls the browser tools (2026-11-26 Opus run in
    `docs/verification-log.md`).
  - Bypassing authorization schema (WSTG-ATHZ-02),
    https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/05-Authorization_Testing/02-Testing_for_Bypassing_Authorization_Schema/:
    "Is it possible to access that resource even if the user is not authenticated?" and "Is it
    possible to access administrative functions if the tester is logged in as a non-admin
    user?": H-4.
  - Insecure direct object references (WSTG-ATHZ-04),
    https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/05-Authorization_Testing/04-Testing_for_Insecure_Direct_Object_References/:
    "modify the value of the parameter used to reference objects and assess whether it is
    possible to retrieve objects belonging to other users": H-4.
  - Weak lock out mechanism (WSTG-ATHN-03),
    https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/04-Authentication_Testing/03-Testing_for_Weak_Lock_Out_Mechanism/:
    "Attempt to log in with the correct password" after the lockout, and "perform this test at
    the end of your test plan to avoid losing testing time by being locked out": H-9.
- Elisabeth Hendrickson, *Explore It!* (Pragmatic Bookshelf, 2013),
  https://pragprog.com/titles/ehxta/explore-it/. The page lists the chapters "Charter Your
  Explorations", "Find Interesting Variations", "Vary Sequences and Interactions", "Discover
  States and Transitions" and the appendix "Test Heuristics Cheat Sheet". Taken from them
  (book): charters per flow (step 2), H-1 and H-5 (variations), H-7 (sequences), H-3 (states).
  The cheat sheet's old standalone URL (testobsessed.com) fails with a certificate error and is
  not cited.
- Project rule, no fetched source: H-6's `%`, `_` and `\` (OWASP's SQL injection page does not
  cover LIKE wildcards), and H-8.
- Enforcement (added after run 1, below):
  - Skill authoring best practices, "Create verifiable intermediate outputs": "The
    "plan-validate-execute" pattern catches errors early by having Claude first create a plan
    in a structured format, then validate that plan with a script before executing it", with
    "Machine-verifiable: Scripts provide objective verification" and "Make validation scripts
    verbose with specific error messages". "Set appropriate degrees of freedom": low freedom
    when "Operations are fragile and error-prone; Consistency is critical; A specific sequence
    must be followed".
  - Claude Code, Skills, https://code.claude.com/docs/en/skills (read 2026-11-27), "Claude
    stops following a skill": "Claude skipped a rule that must hold every time: move the rule
    into a hook in a settings file or a plugin's `hooks/hooks.json`. Claude Code runs that hook
    when its event occurs ... whether or not Claude is following the skill." Supporting files:
    a skill's scripts live in its directory and run through `${CLAUDE_SKILL_DIR}`, which is
    also substituted in `allowed-tools` Bash rules.
  - Claude Code, Hooks, https://code.claude.com/docs/en/hooks (read 2026-11-27): skill
    frontmatter hooks are "removed when you exit or leave the conversation with a command such
    as `/clear` or `/resume`", the reason the gate is a plugin hook. PreToolUse Write input has
    `file_path` ("always absolute"; on Windows with backslashes) and `content`. "Exit with code
    2 to block the action ... The message that comes with the block is your hook's stderr", and
    "Claude receives the hook's stderr as the tool's error".
  - Claude Code, Plugins reference, https://code.claude.com/docs/en/plugins-reference:
    standard layout `hooks/hooks.json`, "Hook configuration"; `${CLAUDE_PLUGIN_ROOT}` is the
    "Absolute path of the plugin's installed version" for "Scripts, binaries, and config files
    bundled with the plugin".

## Enforcement (after run 1)

Run 1 (verification log, 2026-11-26) scored 7 of 9, the same as before the refactor, and
missed the same two seeds. The transcript shows why: the run never wrote a checklist while
testing. It moved from charter to charter and wrote the H-1 to H-9 entries only in the final
report, from memory, marking H-5 and H-6 applied. It had opened the feedback panel only on
records whose name equals their slug, and searched only with words from the name. The one
heuristic with a written artifact before testing, H-3's state table, is the one that caught a
seed both Sonnet runs missed. A sentence in SKILL.md is a request; the run treats it as
optional when it is inconvenient. So the steps that matter are moved out of prose into a file
format, a script that checks it, and a hook that blocks the report until the check passes.

One job per file. The skill's own script checks the skill's files, as e2e-suite's
`e2e_lint.py` does, and lives in the skill folder. The gate is a Claude Code hook, so it lives
in `hooks/` like every other hook here (`docs/hooks-spec.md`) and is registered in
`hooks/hooks.json`. The skills doc sends a rule Claude skipped to exactly that place, and a
plugin hook, unlike a skill frontmatter hook, is not removed on `/resume`. The hook calls the
script; nothing calls back.

### Charter list and charter files (structured plan, written while testing)

In step 2 the run writes `<run>/charters.json` with the Write tool, listing every charter in
order:

```json
{"charters": [
  {"file": "01-sign-in.json", "charter": "Sign in", "source": "docs/flows/sign-in.md"},
  {"file": "02-browse-catalogue.json", "charter": "Browse catalogue",
   "source": "docs/flows/browse-catalogue.md"},
  {"charter": "Export", "source": "docs/flows/export.md", "status": "skipped",
   "reason": "outside the focus"}]}
```

An entry skipped at this point holds `status: "skipped"` and a `reason`, and has no file.
Every other entry names a file under `<run>/charters/`, and the script reports a listed file
that is missing, so a charter that is never tested is named rather than dropped. One list
costs one Write, not one per charter.

In step 3 the run writes each charter's file with the Write tool, in the schema `reference.md`
gives. Two lists come first and are written from the walk and the flow doc, before any
variation is tried: `actions` (every list and detail action the walk met, the scope of H-5)
and `searched_fields` (every field the flow doc says search or filter covers, with the doc
line). The script then requires an item for each entry, so the run cannot pass by listing only
the items it happened to test.

```json
{"status": "explored", "reason": "", "notes": "",
 "actions": ["open card list", "open feedback panel"],
 "searched_fields": [{"field": "name", "doc": "matches q in name or summary"},
                     {"field": "summary", "doc": "matches q in name or summary"}],
 "heuristics": {
   "H-1": {"status": "applied", "items": [{"target": "search box", "tried": "...", "result": "..."}]},
   "H-3": {"status": "applied", "state_table": [{"state": "pending", "cells": [
             {"view": "public detail", "expected": "absent", "observed": "present"}]}]},
   "H-5": {"status": "applied", "items": [{"target": "open feedback panel", "records": [
             {"id": "verifier", "unlike": false},
             {"id": "commit-rules", "unlike": true, "why": "slug differs from name commit_rules"}],
             "result": "..."}]},
   "H-6": {"status": "applied", "items": [{"target": "summary", "word": "...",
             "result": "..."}]},
   "H-9": {"status": "n/a", "why": "nothing in this flow can lock the account"}}}
```

The list holds each charter's name and source; a charter file holds only what the run did.
`status` is `explored`, `partly` or `skipped`; Table B gives what each needs. A charter can
be skipped during testing (a finding blocked it) after the list was written. `notes` holds
the coverage table's Notes text ("blocked by finding N: <what it hid>", "data made through
the API: <route>").

The example is cut down to show the shape and names showcase-app records. The one in
`reference.md` is a complete file with generic names that passes `--design`, since the run
copies whatever it shows; a test holds it to that.

### `plugins/agentic-sdlc/skills/explore/scripts/explore_check.py` (new, stdlib only)

`python explore_check.py <run> [--design NAME | --file NAME | --coverage | --gate]`. The skill
runs every form; the hook runs `--gate`. `<run>` is the run folder's path, relative to the
current directory or absolute. `NAME` is a charter file's name exactly as `charters.json`
lists it under `file`, for example `02-browse-catalogue.json`. The script is the only writer
of `<run>/check.log` (the hook blocks a Write to it).

**Principles.** These decide any case the tables leave out.
1. Anything the run writes (`charters.json`, charter files) is data. Any defect in it is a
   problem line and exit 1: a missing file, a file that is not UTF-8 or not JSON, a missing
   key, a wrong type at any key, a wrong value. Every read checks the type before use. Exit 3
   is only for a bug in the script itself: `main` is wrapped, and an exception that escapes
   the checks exits 3 with one stderr line `explore_check.py: <error>` and nothing on stdout.
2. Problems are collected and printed at the end on stdout, one per line, as
   `<where>: <what>`. `<where>` is the `<run>` argument as given (Table A row 2),
   `charters.json`, `check.log` or `charters/<NAME>`, plus the key path when there is one,
   for example
   `charters/02-browse-catalogue.json: heuristics.H-5.items[0] "open feedback panel": no record marked unlike (records: verifier, spec)`.
   Exit 1 exactly when at least one line is printed.
3. UTF-8 throughout. At start the script calls
   `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` and the same for `sys.stderr`
   (the encoding must be named; `errors` alone keeps cp1252 on a Windows pipe, where H-1's
   emoji and right-to-left names would crash the print). Run files are read and written with
   `encoding="utf-8"`; a decode error is that file's "not valid UTF-8 JSON" problem.
4. `--design` and `--file` read `charters.json`, the one named file and `check.log`, nothing
   else, so charters not yet tested never show up as problems.
5. The script and the hook stop a run that skips steps, not one that evades them on purpose.
   A run that empties its results to rerun `--design` at the end, writes the report through
   Edit or Bash, or picks a path the hook's filter does not match gets past the gate. These
   are residual risks: the enforcement run's transcript check looks for them and the log says
   if one happened. A case that only a deliberate evasion reaches gets no extra check.

**Exit codes.** 0: no problems. 1: at least one problem line on stdout. 2: a usage error
(argparse), or a `NAME` that is not the `file` of a listed entry that is not skipped
(stderr lists the valid names). 3: a bug in the script.

**Table A. What each form checks, in this order.** A step that finds problems in rows 2 to 4
stops the check there and prints them. Otherwise every later row runs and its problems are
added.

| # | Step | bare, `--gate`, `--coverage` | `--design NAME` | `--file NAME` |
|---|---|---|---|---|
| 1 | Arguments | usage error: exit 2 | same | same |
| 2 | Run folder exists | problem if missing | same | same |
| 3 | `charters.json` exists, is UTF-8 JSON, and is an object with a non-empty `charters` list | problem otherwise | same | same |
| 4 | List entries follow Table B's list rules | a problem per broken rule | same | same |
| 5 | `NAME` is the `file` of an entry that is not skipped | - | exit 2 otherwise | exit 2 otherwise |
| 6 | Charter file exists | every entry that is not skipped | `NAME` only | `NAME` only |
| 7 | Charter file content, Table B | every file found, full rules | `NAME`, design rules | `NAME`, full rules, but H-9 results may be empty |
| 8 | A `design NAME` line in `check.log`. No `check.log` means no design lines; a `check.log` that cannot be read or is not UTF-8 is one problem `check.log: <why>` | every file found that is not skipped | - | `NAME`, unless skipped |
| 9 | Every `docs/flows/*.md` under the project root (the run folder's grandparent) appears in some list entry's `source`; a skipped entry counts | a problem per flow doc not named | - | - |
| 10 | The report text, read from stdin, holds every non-blank line of the coverage table as a line, compared with surrounding spaces stripped | `--gate` only: a problem per line missing | - | - |
| 11 | When no problems | bare: exit 0. `--gate`: exit 0 (Table C). `--coverage`: prints the coverage table, exit 0 | exit 0, logs a design line (Table C); on a `skipped` file exit 0 and no line | exit 0 |

Files in `charters/` that the list does not name are not checked: they do no harm, and the
run cannot delete them.

**Table B. Content rules.** Each broken rule is one problem line.

| Applies to | Rule |
|---|---|
| list entry | an object with a non-empty string `charter` and `source` |
| list entry with `status` | `status` is `"skipped"`, with a non-empty `reason` and no `file`; any other value is a problem |
| list entry without `status` | `file` is a string matching `[A-Za-z0-9][A-Za-z0-9._-]*\.json`; no two entries share a `file` |
| charter file | an object whose `status` is `explored`, `partly` or `skipped`. `notes`, if present: a string |
| `skipped` | a non-empty `reason`. Nothing else is checked, and no design line is needed. `--design` on it exits 0 and logs no line |
| `explored`, `partly` | `actions`: a list of non-empty strings. `searched_fields`: a list of objects, each with a non-empty `field` and `doc`. `heuristics`: an object |
| `explored` | `not_reached` absent or `[]`; all nine ids `H-1` to `H-9` in `heuristics` |
| `partly` | a non-empty `reason`; `not_reached` a non-empty list, every item an id from `H-1` to `H-9`, no id twice; every other id in `heuristics`; at least one id `applied`. An entry for a `not_reached` id is allowed and not checked |
| id entry (ids not in `not_reached`) | an object with `status` `applied` or `n/a`. `n/a`: a non-empty `why`. `applied`: a non-empty list `items` (H-3: `state_table`) |
| item | an object with a non-empty `target` and a string `result` |
| H-3 row | a non-empty `state` and a non-empty list `cells`; each cell an object with a non-empty `view` and `expected` and a string `observed` |
| H-5, unless in `not_reached` | when `actions` is non-empty: status `applied`, and for each action an item whose `target` is that action, with `records`: a list of at least two objects, each with a non-empty `id` and a boolean `unlike`, at least one `unlike: true` with a non-empty `why` |
| H-6, unless in `not_reached` | when `searched_fields` is non-empty: status `applied`, and for each field an item whose `target` equals its `field`, with a non-empty `word` |
| results, full rules | every item's `result` and every cell's `observed` non-empty (under `--file`, H-9 items' `result` may be empty) |
| results, design rules | every item's `result` and every cell's `observed` empty. A run that tested first can still empty its results to get a design line, by following the problem lines; `check.log`'s order shows it and the coverage table says so (Table C) |

**Table C. `check.log`.** Append-only, UTF-8, one line per event. A design line matches when
its first two words are `design NAME`.

| Form | Outcome | Line appended |
|---|---|---|
| `--design NAME` | exit 0, file not `skipped` | `design NAME <UTC time, ISO 8601>` |
| `--design NAME` | exit 0, file `skipped` | none |
| `--design NAME` | exit 1, 2 or 3 | none |
| `--design NAME` | checks pass, append fails | none; problem `check.log: cannot append: <why>`, exit 1 |
| `--gate` | exit 0 | `gate pass <UTC time>` |
| `--gate` | exit 1, run folder exists | `gate fail <UTC time>` |
| `--gate` | run folder missing, or exit 2 or 3 | none; no folder is created |
| `--file NAME` | exit 0 or 1 | `file NAME <UTC time>` |
| `--file NAME` | exit 2 or 3 | none |
| bare, `--coverage` | any | none |

A charter is **designed after testing** when its first design line comes after its first
`file NAME` line or after the first `gate` line. The gate does not block on this: blocking
would leave a run that tested first with no way to finish. The coverage table's Notes shows
it instead, so the reader sees which plans were written after the results.

A failed `--gate` append does not change the exit code: the gate's answer does not depend on
its own log line. A failed `--design` append exits 1, so the run sees it at once rather than
at the next bare check; rerunning `--design` fixes it.

**Coverage table.** Rows in list order, in `reference.md`'s layout: Charter and Source from
the list; Status `explored`, `partly explored` or `skipped` (from the list for a skipped
entry, otherwise from the file); Heuristics: the applied ids, then `n/a <id>: <why>` for each,
then `not reached: <ids>`, or `-` for a skipped charter; Notes: `designed after testing`
when Table C says so, `reason` (for skipped and partly) and then `notes`, joined by `; `.

### `plugins/agentic-sdlc/hooks/explore_report_gate.py` (new hook, stdlib only)

Registered in `hooks/hooks.json` as a second `PreToolUse` entry beside `commit_rules.py`:
matcher `Write`, command `python "${CLAUDE_PLUGIN_ROOT}/hooks/explore_report_gate.py"`,
timeout 30. No `if` filter: how it matches Windows absolute paths is unverified here, so the
script filters, as `lint_on_edit.py` does.

It writes no files and never writes stdout. Stdin is read as bytes and decoded as UTF-8 with
`replace`. The script's output is captured as bytes and decoded the same way, and every
stderr message is written through `sys.stderr.buffer` as UTF-8, as the three existing hooks
do. Paths are matched on a copy with `\` turned into `/`, then `posixpath.normpath` (so `.`
and `..` segments resolve the same on both systems), then casefolded, since the Windows file
system ignores case: `(^|/)explore-results/[^/]+/(explore\.md|check\.log)$`. Nothing else is
normalized: Windows dropping a trailing dot or space from a name is a deliberate-evasion case
(principle 5). Only Write is matched, not Edit: the report is a new file, and an Edit to an
existing `explore.md` is also principle 5. The run folder handed on is the original
`file_path` string up to its last `/` or `\`, cut by hand (`os.path` on Linux does not split
on `\`), in its original case, since Linux does not ignore case. The plugin root is the hook
file's own folder's parent. The script runs under `sys.executable`, the interpreter running
the hook, so no `python` or `python3` lookup is needed. The 20-second limit is a module
constant.

**Table D. Hook cases**, in this order; the first row that matches decides.

| # | Input | Exit | stderr |
|---|---|---|---|
| 1 | stdin not JSON, or not an object | 0 | `explore_report_gate.py: <why>` |
| 2 | `tool_name` is not `Write`, or `tool_input.file_path` is missing or not a string | 0 | nothing |
| 3 | path matches neither name | 0 | nothing |
| 4 | path ends in `explore-results/<run>/check.log` | 2 | "check.log is written only by explore_check.py" |
| 5 | path ends in `explore-results/<run>/explore.md`, and the check script is missing | 0 | note |
| 6 | as 5; `<sys.executable> <plugin root>/skills/explore/scripts/explore_check.py <run folder> --gate`, with `tool_input.content` (the report, or empty when absent) on stdin as UTF-8, cannot start, or runs past 20 seconds | 0 | note |
| 7 | as 6; script exit 0 | 0 | nothing |
| 8 | as 6; script exit 1 with at least one non-blank stdout line | 2 | "explore.md is blocked until explore_check.py --gate passes: fix these, then write the report again", then at most 40 problem lines (the cap of `lint_on_edit.py`'s `MAX_LINES`) and an "N more" line when there are more |
| 9 | as 6; script exit 1 with no non-blank stdout line, or any other exit code (a crashed script exits 3; an import error exits 1 with nothing on stdout) | 0 | note naming the exit code |
| 10 | any unexpected error in the hook | 0 | note |

Rows 1, 5, 6, 9 and 10 fail open, as `docs/hooks-spec.md` requires of every hook: a broken
gate never blocks. Row 8 for a missing run folder blocks, because the script reports that as
a problem (Table A row 2).

### `plugins/agentic-sdlc/skills/explore/SKILL.md`

- `allowed-tools` gains `python "${CLAUDE_SKILL_DIR}/scripts/explore_check.py" *` in Bash and
  PowerShell forms, plus the `python3` variants, as triage-failures does.
- Step 2: after the list is shown, write `<run>/charters.json`.
- Step 3, per charter, in this order: walk the flow; write the charter file with `actions`,
  `searched_fields` and every item it will test (records picked from the data, one unlike the
  rest for each action; for each searched field a word only that field holds; the state
  table), results empty; run
  `python "${CLAUDE_SKILL_DIR}/scripts/explore_check.py" <run> --design <file>` and fix every
  line; test; write the file again with every `result`; run
  `python "${CLAUDE_SKILL_DIR}/scripts/explore_check.py" <run> --file <file>` and fix every
  line before the next charter. The body writes each command out in this exact form, so it
  matches `allowed-tools`. The prose checklist sentence goes; the files, the script and the
  hook replace it.
- Step 3, after the last charter: run the H-9 checks, write their results into the charter
  files that hold H-9 items, then run
  `python "${CLAUDE_SKILL_DIR}/scripts/explore_check.py" <run>` and fix every line.
- Step 5: the coverage table is the output of
  `python "${CLAUDE_SKILL_DIR}/scripts/explore_check.py" <run> --coverage`, pasted as printed.
  If the report Write is blocked, fix the lines the block names in the charter files, then
  write the report again.
- The two lines that say the skill runs no shell commands (step 2 and step 3) are reworded:
  the only commands are the exact `explore_check.py` forms in `allowed-tools`. Step 2's "this
  step only reads" becomes: this step reads the docs and writes only `charters.json`.
- The stage-1 line that keeps `browser_evaluate` to one data-making `fetch` stays as prose.
  No hook polices it: `browser_evaluate` is not pre-approved, so an interactive session asks
  before every call, and a plugin hook would also override calls the user approved in other
  sessions. The enforcement run counts read-only calls and logs them.

### `docs/hooks-spec.md`

A section `explore_report_gate.py (PreToolUse, matcher Write)`, written before the hook is
built, as that file requires. Its case table is Table D; the section also gives the input
fields, the path match and folder cut, the report content passed on the script's stdin,
UTF-8 on both sides of the pipe, and the hook's one
dependency, `skills/explore/scripts/explore_check.py`, whose exit codes it maps.

### Reference docs that list the plugin's hooks

Each gains the new hook, as AGENTS.md's Docs section requires:
- `README.md`: a row in the hooks table beside `commit_rules` and `lint_on_edit`;
- `plugins/agentic-sdlc/README.md`: a hook row beside the `commit_rules` and `lint_on_edit`
  rows;
- `docs/claude-code-commands.md`: the `/hooks` row says "four hooks" and names
  `explore_report_gate`;
- `docs/BEST_PRACTICES.md`: the fail-open row's "all three hooks" becomes "all four hooks",
  and the exit-2 row (`commit_rules`, `team_gate`) gains `explore_report_gate`;
- `docs/AI_SDLC.md`: the Verify row, which names explore, gains the report gate hook.

### `plugins/agentic-sdlc/skills/explore/reference.md`

The `charters.json` schema and the charter file schema, with Table B as their rules, since
the run writes the files to them, and a generic example: a complete `explored` file with all nine
ids, an H-5 item for every action (two records, one with an id unlike its display name) and
an H-6 item for every searched field, results empty as at design time. The coverage layout keeps its
`Heuristics` column, filled by `--coverage`.

### Tests

The tables are the test list: one test per row, run on fixture run folders under `tmp_path`.

- `tests/test_explore_check.py`:
  - Table A: each row in each form that has an outcome there, including `--design` and
    `--file` passing on charter 1 while charters 2..N have no files, and a stop at rows 2 to
    4 printing only that row's problems;
  - Table B: each rule broken once, with its exact problem line, and one clean file per
    status;
  - Table C: each row, by reading `check.log` after the call; the failed `--design` append
    uses a `check.log` that is a folder;
  - principle 1: a wrong type at each container key gives exit 1, not 3: a list entry that
    is a string, a charter file that is a JSON list, `heuristics` a list, `items` a string,
    `records` a string, `cells` a string. An injected bug gives exit 3, a stderr note and
    empty stdout;
  - principle 3: a charter file with Hebrew text and an emoji is read, and a target holding
    them is printed as UTF-8 with exit 1; a file with bytes that are not UTF-8 gives the
    "not valid UTF-8 JSON" problem;
  - the coverage table for a run with a skipped list entry, a skipped file, a partly file and
    an explored file, and a `designed after testing` note for a charter whose design line
    follows its `file` line and for one whose design line follows a `gate` line;
  - `--gate` with a report on stdin that holds the table, one that drops a row, and one that
    changes a cell;
  - `reference.md`'s two examples, written into a fixture run folder with the list naming the
    file: `--design` on that file exits 0.
- `tests/test_explore_report_gate.py`, piping hook JSON: each row of Table D, plus the 40-line
  cap and "N more" (row 8), a blocked target holding an emoji (row 8), and `Check.log` (row
  4). Rows that need a real run folder (7, 8) use `tmp_path`, so they hold on Windows and
  Linux alike. Windows-style `C:\...` paths are tested only where the folder need not exist:
  row 4, and row 8 for a missing folder, which runs with `cwd=tmp_path` and asserts that
  stderr names the folder and that no `check.log` appears in `tmp_path`. Rows 5, 6 and 9 copy
  the hook into a temporary `hooks/` folder with a stub (absent, sleeping, exiting 3, exiting
  1 with no output) at `skills/explore/scripts/explore_check.py`, since the hook finds the
  script from its own path. The timeout test also sets the copy's timeout constant to 1
  second, so it does not wait 20. Row 3 also covers a path whose `..` segments resolve away
  from `explore-results/<run>/`.
- `tests/test_manifests.py`: `hooks.json` has the `PreToolUse` `Write` entry, and the script it
  names exists. `SKILL_FIELDS` does not change: the skill has no `hooks` field.

### Verification for this part

**Live block check.** `commit_rules.py` shows a plugin PreToolUse hook blocking Bash, not
Write. So after the build and `/reload-plugins`, the building session Writes a `check.log`
into an empty `explore-results/<name>/` folder in its scratchpad, then Writes `explore.md`
there. This order matters: the `explore.md` check creates `check.log`, and a Write over an
existing unread file could be refused before the hook runs. The hook filters on the path
alone, so this is a real block of both paths. Pass: both
Writes are refused with the hook's messages. The result is logged in
`docs/verification-log.md`. No headless run is needed.

**Enforcement run.** One more Opus run, with the same setup and command as run 1
(Verification, below), in a fresh clone. Pass:
- `charters.json` lists every charter, every entry that is not skipped has a file, and
  `explore_check.py <run>` exits 0 at the end;
- `check.log` has a `design` line for every charter file that is not `skipped`, no charter is
  `designed after testing`, and in the transcript each charter's `--design` call comes before
  the Write that fills its results;
- `check.log` has a `gate pass` line, and the report's coverage table equals the `--coverage`
  output;
- read-only `browser_evaluate` calls are counted from the transcript and logged, not failed;
- run 1's checks for the `Heuristics` entries, the run folder and dialogs, and the score
  against the 9 seeds.

A resumed enforcement run keeps the plugin hook. Its `--allowedTools` gains the check script, which the
skill's `allowed-tools` no longer covers after a resume:
`Bash(python "<toolkit>/plugins/agentic-sdlc/skills/explore/scripts/explore_check.py" *)` and
the `PowerShell(...)` form, with the path copied exactly as the first turn's transcript shows
the command (on Windows it may hold backslashes).

A charter file can still list fewer actions than the flow has; the script cannot know the
flow's full action list. The report shows the list, so a reader sees what was and was not
covered. This is a residual risk, logged with the score.

## Goal

Explore applies a fixed, numbered set of heuristics to every charter, records each as applied
or not applicable, uses only probes that cannot stall the browser, and picks its run folder
before it writes anything. Done means the measures under Verification are met and logged.

The heuristics stay general testing practice. They name no field, route or record of the
showcase app, because they were written after reading its seeds; a fair check of them is a
blind hunt elsewhere.

## Changes

### `plugins/agentic-sdlc/skills/explore/reference.md`

The "Heuristics for each charter" section becomes a numbered list. The checklist and report
cite the ids.

- **H-1 Inputs, per field:** for each input the flow has: empty, spaces only, leading and
  trailing spaces, each stated limit and one past it, very long (300+ characters) where no
  limit is stated, wrong type, non-ASCII (accents, emoji, right-to-left), a duplicate of an
  existing record.
- **H-2 Markup, per shown field:** every text field the app shows again (name, title, label,
  comment), each one separately, with `<b>x</b>` and
  `<img src=x onerror="document.title='XSS-<field>'">`, only in records this run created.
  Then open every screen that shows that field, for every role, admin screens included. A
  bold `x` or a page title starting `XSS-` is a finding. Never use `alert`, `confirm` or
  `prompt` in a payload: a dialog stops the browser until it is closed.
- **H-3 State:** for any record with a lifecycle (pending/approved, draft/published,
  active/disabled), write a state table before testing: one row per state, one column per
  view and role, each cell what the docs say should happen. Check every cell, the first state
  before any change. Also the empty, error and success state of each screen the UI contract
  or flow doc names, and what a failed save shows. A worked example follows the list.
- **H-4 Roles:** every route an admin or owner uses, pages and API, reads and writes, opened
  by URL signed out and as another role. An id changed in the URL to reach another user's
  record. Expected is a refusal.
- **H-5 Variety:** each list and detail action on at least two records, one unlike the rest:
  an id or slug that differs from its display name, punctuation, a long value.
- **H-6 Search and filter:** once per field the docs say is searched, with a word only that
  field holds. Upper and lower case. `%`, `_` and `\`. No match, one match. Filters combined.
  Sort, and paging past the last page.
- **H-7 Navigation:** back after submit, refresh mid-flow, a double-clicked submit, the same
  form in a second step after the first was saved.
- **H-8 Signals on every page:** console errors, failed or 4xx/5xx requests, text that leaks
  internals.
- **H-9 Checks that lock:** lockout, rate limits, anything that can block the account the run
  uses. They run last, after every other charter.

Every heuristic in today's list is kept: H-1, H-3, H-6 and H-7 hold the old Input, States,
Lists and Navigation items, H-2 the Markup item, H-4 the Roles item and H-8 the Signals item.

Worked example, generic: a comment that needs approval. The table has rows pending, approved
and rejected, and columns public list, public detail, count badge, admin queue and dashboard.
It shows that a pending comment must be absent from the public list, detail and badge, and
present in the admin queue and dashboard.

The layout's coverage table gains a `Heuristics` column: the ids applied, and `n/a <id>: <why>`
for the rest.

### `plugins/agentic-sdlc/skills/explore/SKILL.md`

- `allowed-tools` gains `mcp__plugin_agentic-sdlc_playwright__browser_handle_dialog`. It only
  accepts or dismisses a dialog the page already opened, so a stray dialog cannot stall a run.
- **Step 1** picks the run folder before anything is written: Glob
  `explore-results/<YYYYMMDD>-*/**` (Glob matches files, so this finds every run folder holding
  any file), take one more than the highest `n`, and use that folder for every screenshot and
  the report. Step 5 refers back to it, and its own folder text goes.
- **Step 3:** before leaving a charter, fill its checklist: each of H-1 to H-9 applied (what
  was tried) or `n/a` with the reason. The report is not written while a charter in the focus
  has a heuristic with neither. H-9 checks move to the end of the run.
- **Step 3:** `browser_evaluate` is for the one data-making `fetch` and nothing else. Reading
  the page uses `browser_snapshot`; reading an API uses `browser_navigate`.
- **Step 4:** a dialog the app opens as part of the flow (a "Delete?" confirm) is accepted
  with `browser_handle_dialog` when the flow goes on through it. A dialog the run's own input
  caused is dismissed and is evidence for a finding.

### Model

Explore runs on Opus. Two Sonnet full runs scored 4 of 9 each against the Opus baseline's 7,
so it gets no Sonnet scoring run. The SKILL.md frontmatter gains `model: opus`. The skills
doc says the field sets the model "for the turn when you run this skill with `/name`", and
explore only runs that way, since it is `disable-model-invocation`. A run checks that the
field works rather than assuming it:
- The run uses `--model sonnet`, so its messages show Opus only if the field switched the
  model. The field counts as working when every assistant message of the skill's turn, before
  any resume, carries an Opus `message.model` in the stream-json output. `modelUsage` gives
  totals per model, so it cannot show this. A `--resume` turn is not a `/name` turn, so
  resumed messages are left out of this check.
- **Field works:** keep it. The plugin README's explore row says it runs on Opus.
- **Field does not switch:** remove it, and run once more with `--model opus`. The README row
  and the SKILL.md intro then say to switch to Opus (`/model opus`) before
  `/agentic-sdlc:explore`.
- Either way, the Opus run on the new wording is scored against the 9 seeds. Below 7, the
  model choice stands; the score is logged and the wording is looked at again in a later
  plan.

One run per model is a small sample on seeds the heuristics were written after. The log says
so next to each score.

### `docs/BEST_PRACTICES.md`

- The legend gains `owasp-wstg` (the v4.2 guide, https://wstg.owasp.org/v4.2/, read
  2026-11-26) and `explore-it` (the book's page above, read 2026-11-26).
- The explore row's Source changes from `project rule` to `owasp-wstg, explore-it,
  skill-authoring, project rule` (H-6's wildcards and H-8 stay project rule). Its practice
  text gains "applying a numbered heuristic list, each marked applied or not applicable, with
  markup payloads that never open a dialog".
- New row: "Run checks that can lock the test account last" | "A lockout ends the rest of the
  run" | owasp-wstg | `/agentic-sdlc:explore` (H-9).
- New Skills row: "Steps a skill must not skip are a structured file checked by a script, and
  a hook blocks the output until the check passes; prose alone is a request" | "Run 1 skipped
  the prose checklist and marked heuristics applied from memory" | skill-authoring, skills,
  hooks | `/agentic-sdlc:explore` (`explore_check.py`, hook `explore_report_gate.py`).

### Not changed

e2e-suite; the finding, report and defect formats apart from the `Heuristics` column; the
safety rules.

## Tests (`tests/test_manifests.py`)

- `test_explore_payloads_never_open_a_dialog`: `explore/reference.md` and `SKILL.md` contain no
  `alert(`, `confirm(` or `prompt(`.
- `test_explore_preapproves_dialog_handling`: `browser_handle_dialog` is in explore's
  `allowed-tools`. `MCP_ALWAYS_ASK` does not list it, so
  `test_skills_preapprove_only_named_browser_tools` still passes.
- `test_explore_heuristics_are_numbered`: `reference.md` holds `H-1` to `H-9`, and the coverage
  layout has a `Heuristics` column.
- `test_explore_runs_on_opus`: explore's frontmatter has `model: opus`. If run 1 shows the
  field does not switch, the test instead checks that `SKILL.md` and the plugin README say
  `/model opus`.

## Verification (live, on the subscription)

The setup is as before, in a fresh scratch clone of `seeded-bugs`:
- `.git` removed, own venv, settings as env vars, server on 127.0.0.1:8799, fresh DB;
- no earlier reports in the clone, except one file at
  `explore-results/<today>-1/placeholder.txt` to test the folder rule.

The command is the full-run command from the log, run from the clone:
`claude -p "/agentic-sdlc:explore http://127.0.0.1:8799 --defects. <account>. You may make data through the app's API with browser_evaluate when a finding blocks a flow. ..." --plugin-dir <toolkit>/plugins/agentic-sdlc --model sonnet --allowedTools "Write" "mcp__plugin_agentic-sdlc_playwright__browser_evaluate" --disallowedTools AskUserQuestion --max-turns 400 --output-format stream-json --verbose`.
The budget is 400 turns: the Opus baseline used 303, and the checklist adds work. A run that
stops anyway, at the turn cap or a usage limit, is resumed with
`claude -p "<continue and write the report>" --resume <session id>`, passing every browser
tool from explore's `allowed-tools`, plus `browser_evaluate`, `Write` and the absolute-path
`explore_check.py` forms (Verification for this part), in `--allowedTools`.
A resumed session does not carry the skill's `allowed-tools`.

1. **Field check and Opus score, 1 full run** with `model: opus` in the frontmatter and
   `--model sonnet` on the command. Checked for `message.model` before any resume (Model
   above), scored against the 9 seeds, and passed for the wording when:
   - every charter's row has a `Heuristics` entry;
   - every screenshot and the report are in `<today>-2/`, and nothing new is in `<today>-1/`;
   - no dialog stalls the run;
   - every `browser_evaluate` call is a data-making `fetch` (POST, PUT or DELETE to an app
     route), counted from the transcript.
2. **Only if the field did not switch:** remove it, and run once more with `--model opus`, in
   a fresh clone with the same setup. It is scored and checked for the same four points.

Then `pytest`, `ruff check .` and both `claude plugin validate --strict`. A row per run in
`docs/verification-log.md`, with its score. No version bump in this commit. It is pushed
with the 0.5.0 release commit, which runs the WSL Linux check first.

## Risks

- **Longer runs.** A full checklist makes runs longer. A run that hits a usage limit loses
  the skill's pre-approvals on resume (logged 2026-11-25). The report's coverage table shows
  whatever was not reached.
- **Teaching to the test.** A score on the same seeds overstates the fix. The plugin README
  does not claim a score.
- **Cost.** Every explore run is now an Opus run; the baseline took 303 turns. On the
  subscription that uses more of the usage limit per run than Sonnet did.
- **No report at all.** A run that cannot make its charter files pass, or stops at the turn
  cap, never writes `explore.md`. The problem lines say exactly what is missing, `partly` and
  `skipped` keep honest gaps passable, and the charter files hold the findings so far.
- **Write prompts.** Edit stays disallowed, so each charter file is written at least twice,
  plus `charters.json` once, and Write is not pre-approved: an interactive session asks about
  twice per charter. The README row says so; a path-scoped Write pre-approval is a later probe.
- **A hook on every Write.** The plugin hook starts Python on every Write in every session
  where the plugin is on, as `lint_on_edit.py` already does after each edit; the path filter
  exits at once for any other file.
- **A hook that blocks too much.** It acts only on a file named `explore.md` or `check.log`
  directly inside an `explore-results/<run>/` folder. A user who writes such a file by hand,
  outside an explore run, is blocked; the message says why. The path filter and fail open are
  tested.
- **Deliberate evasion (principle 5).** A Write to `check.log` is blocked, but a run could
  still empty its results on purpose and rerun `--design` at the end, or write the report by
  another route. The gate cannot see that; the enforcement run's transcript check can, and
  the log says if it happened.
- **Undo:** revert `reference.md`, `SKILL.md`, `explore_check.py`, `hooks/explore_report_gate.py`,
  its `hooks.json` entry and `docs/hooks-spec.md` section, their tests, the other tests, the
  `docs/BEST_PRACTICES.md` rows, the plugin README's explore and hook rows, the root README's
  hook row, the `docs/claude-code-commands.md` `/hooks` row and the `docs/AI_SDLC.md` Verify
  row; nothing else depends on them.
