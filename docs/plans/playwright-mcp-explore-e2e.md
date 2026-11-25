# Plan: Playwright MCP, the explore skill and the e2e-suite skill

Feature change: the plugin ships the Playwright MCP server and two skills that use it. The
version goes to 0.5.0 in the release commit, not in the build.

## Goal

The plugin can drive a real browser. Two skills use it for end-to-end work:

- `explore` drives a running web app to map its flows and find bugs, and writes a report
  with reproduction steps, evidence and defect drafts. This is the planned bug-hunt skill.
  It runs headless, which the Docker hunt environment needs. Docker itself is not verified
  here: on Linux the default Chrome channel needs a root install and has no arm64 build, so
  the owner's hunt run settles it.
- `e2e-suite` writes Playwright end-to-end tests to Playwright's best practices, or reviews
  an existing suite against them. It checks each locator against the live page through the
  MCP server before writing it, and a bundled stdlib script lints the test files.

Decided with the owner: two skills; the server ships in the plugin's `.mcp.json`. Plugin
subagents ignore `mcpServers` frontmatter ("For security reasons, plugin subagents don't
support the `hooks`, `mcpServers`, or `permissionMode` frontmatter fields", sub-agents
docs), so a plugin cannot limit the server to one agent.

## Changes

### 1. `plugins/agentic-sdlc/.mcp.json` (new)

```json
{"mcpServers": {"playwright": {"command": "npx",
  "args": ["-y", "@playwright/mcp@0.0.86", "--headless", "--isolated"]}}}
```

- Pinned to an exact version (0.0.86 is the current release, checked with `npm view`). A
  version update is a deliberate change with its own review, as MAN-3 asks for any MCP server.
- `--headless`: it runs in a container and on CI-like machines with no display, and it
  doesn't open windows over the user's work. `--isolated`: the browser profile stays in
  memory, so no cookies or logins carry over between sessions or onto disk.
- The browser is the Playwright default (Chrome channel). If no browser is installed, the
  skills call the server's `browser_install` tool once and say so.
- Tool names follow `mcp__plugin_agentic-sdlc_playwright__<tool>`.
- **Probe before the rest is built (step 0 of the build):** load the plugin with
  `--plugin-dir` on Windows and check `/mcp`. The MCP docs say native Windows needs a
  `cmd /c` wrapper for `npx`. If the server fails to start, replace `command`/`args` with a
  stdlib launcher `plugins/agentic-sdlc/mcp/playwright_mcp.py` that finds `npx` with
  `shutil.which` (which finds `npx.cmd` on Windows) and runs it with the same args. The
  launcher gets tests in `tests/` and runs as `python`, like the hooks. The probe also
  records: where the server writes auto-named files (`--output-dir` default; if in the
  repo, add that folder to `templates/gitignore.template` and this repo's `.gitignore`);
  whether a screenshot `filename` with a subfolder lands at that path under the workspace
  root; the full list of tools 0.0.86 exposes, and whether a code-execution tool is on by
  default; and whether a per-tool `allowed-tools` entry in a skill matches a plugin MCP tool.

### 2. `plugins/agentic-sdlc/skills/explore/SKILL.md` (new) and `reference.md`

Frontmatter: `disable-model-invocation: true` (it drives a browser against a live target,
so only a human starts it, like `ship`); `argument-hint: "[app URL] [focus]"`;
`allowed-tools`: `Read`, `Glob`, `Grep` and the exact browser tools the steps need, each by
its full name (`browser_snapshot`, `browser_navigate`, `browser_navigate_back`,
`browser_click`, `browser_type`, `browser_fill_form`, `browser_console_messages`,
`browser_network_requests`, `browser_take_screenshot`, adjusted to the probe's tool list).
Never the whole server: file upload, evaluate, code execution and install keep prompting,
because the explored page is untrusted input. `Write` is not pre-approved (the report write
prompts, as in triage-failures). `disallowed-tools: Edit, NotebookEdit`. Description in
the third person, starting with "Explores".

Steps:
1. **Target.** Use the URL in `$ARGUMENTS`. Otherwise read README/AGENTS for the run
   command and URL, give the command, and run it only if the user says to. A target that
   isn't `localhost`, `127.0.0.1` or a container host the user named needs the user's yes
   before the first action, because exploring submits forms and creates data.
2. **Charters.** One charter per flow, from `docs/flows/*.md`, the spec's acceptance criteria
   and UI contract, and `docs/design-brief.md` when present. With no docs, take them from
   the app's navigation. A `focus` argument narrows the list. Show the list and go on
   (no approval gate: this step only reads).
3. **Explore each charter** with the browser tools (snapshot, navigate, click, type, fill
   form, console messages, network requests, screenshot). `reference.md` holds the
   heuristics: boundaries and empty, long and non-ASCII input; role boundaries (open each
   admin route signed out and as a normal user); back, refresh and double submit; error
   states; console errors and failed requests on every page; injected markup in fields
   the app later shows (only in data this run created). Accounts come from the user or the
   app's documented seed data. Never read `.env` or other secret files for them.
4. **Confirm.** A suspected bug counts only after a second clean reproduction from a fresh
   page. Each finding records steps, expected (quoting the flow doc, spec or UI contract
   line, with its path, or "no doc: expected by convention"), actual, a screenshot and any
   console or network evidence.
5. **Report.** Write `explore-results/<YYYYMMDD-HHMM>/explore.md` (not under
   `test-results/`, which Playwright Test empties at the start of every run; the folder is
   added to `templates/gitignore.template`): one section per
   finding, using the triage-failures severity scale; a coverage table of charters
   explored, partly explored and skipped, each with a reason; and screenshots in the same
   folder. Screenshots go inside the repo because the server limits file access to the
   workspace root. With `--defects` in the arguments, also write one `DEF-NN.md` per
   finding, in the same shape as triage-failures drafts.
6. **Reply.** The report path, one line per finding (title, severity), the coverage counts,
   and a pointer to `/agentic-sdlc:e2e-suite` to turn a finding into a test that fails
   before the fix.

Never edits app code, never commits, never pushes.

### 3. `plugins/agentic-sdlc/skills/e2e-suite/SKILL.md` (new), `reference.md`, `scripts/e2e_lint.py`

Frontmatter: model-invocable; `argument-hint: "[write|review] [flow, spec item, finding or test path]"`;
`allowed-tools`: `Read`, `Glob`, `Grep`, the read-only browser tools by full name
(`browser_snapshot`, `browser_navigate`, `browser_navigate_back`, `browser_click`,
`browser_type`, `browser_fill_form`), and `e2e_lint.py` in both shells, with the same
`python`/`python3` x Bash/PowerShell pattern as triage-failures. `Edit` and `Write` are not
pre-approved but not disallowed: write mode writes tests and review mode edits when asked.
Description starts with "Writes or reviews".

`reference.md` is the checklist, each item with an id (`E2E-1` ...), taken from Playwright's
best-practices page (playwright.dev/docs/best-practices, read during the build, with the date
recorded in BEST_PRACTICES.md):
- user-facing locators first (role and name, label, text, test id); no CSS or XPath tied
  to layout;
- web-first assertions that retry; no fixed sleeps (`waitForTimeout`, `wait_for_timeout`,
  `time.sleep`) and no `networkidle` waits;
- each test isolated: its own data and context, no dependence on order, parallel-safe
  unique names;
- state set up through API, fixtures or saved storage state when the UI for it isn't
  under test;
- one behaviour per test, named for that behaviour;
- UI contract text asserted word for word;
- no `force: true` and no secrets in code (environment variables instead);
- trace and screenshot kept on failure;
- no tests of third-party sites;
- a page object only when the same steps repeat in three or more tests.

`scripts/e2e_lint.py <path>...` (stdlib only): scans `.spec.ts`/`.test.ts`/`.spec.js` and
`test_*.py` files for the items a pattern can catch (sleeps, `networkidle`, `force`,
XPath and nth-child selectors, literal passwords). A CSS `locator(...)` is printed as a
`hint`, not a finding, since a pattern cannot tell whether a role locator exists. It prints
`file:line E2E-n message`. Exit 0 means clean, 1 means findings,
2 means bad input.

Steps:
1. **Stack.** Playwright Test (`playwright.config.*`) or pytest-playwright
   (`pytest-playwright` in requirements, or a `page` fixture in use). If neither is set up,
   ask which to set up, defaulting to the repo's main language, and give the install
   commands. Follow the existing suite's folders, fixtures, markers and naming.
2. **Write mode.** Read the spec's UI contract, the flow doc and any e2e coverage doc. For
   each test, walk the flow on the running app with `browser_snapshot` and take locators
   from the accessibility tree it returns, so every locator exists. Write the tests, run
   `e2e_lint.py` on them and fix what it reports, then run the new tests with the repo's
   documented command, twice. For a test written for an explore finding, it must fail on
   the current code; show that failure. Otherwise it must pass both runs.
3. **Review mode.** Run `e2e_lint.py` on the suite, then read the tests for the items no
   pattern catches. Report each finding with `file:line`, the item id and a one-line fix.
   No edits unless the user asks.
4. **Reply.** The files written or reviewed, the lint result, the test runs with their
   exact output lines, and each checklist item left unmet, with the reason.

### 4. Tests (`tests/`)

- `test_manifests.py`: `.mcp.json` parses, has exactly the `playwright` server, pins
  `@playwright/mcp@<exact semver>` (no `latest`, no range) and passes `--headless` and
  `--isolated`; `explore` is human-triggered only and disallows `Edit`; neither skill has
  `Edit` or `Write` in `allowed-tools`; no skill's `allowed-tools` names the whole
  `mcp__plugin_agentic-sdlc_playwright` server or a `__*` wildcard, and neither names
  upload, evaluate, code-execution or install tools; no reviewer agent's `tools` lists an
  `mcp__` tool. The existing `test_skill_script_commands_are_allowed_in_both_shells` loops
  over every skill, so it covers `e2e_lint.py`.
- `test_e2e_lint.py` (new): fixtures under `tests/fixtures/e2e/`, a clean and a dirty file
  for TS and for Python. Each pattern caught with its id and line, clean files exit 0,
  a missing path exits 2. The Python fixtures are named `test_*.py`, so `tests/conftest.py`
  gains `collect_ignore_glob = ["fixtures/*"]` to keep pytest from collecting them; the
  fixtures stay ASCII and ruff-clean (`test_ascii.py` and `ruff check .` scan them).
- `test_stdlib_only.py` scans the whole plugin with `rglob`, so it covers `e2e_lint.py`.

### 5. Docs

- `plugins/agentic-sdlc/README.md`: rows for both skills and for the `playwright` MCP
  server (what it is, pinned version, headless and isolated, off in `/mcp`). The
  requirements line gains Node 18+ for the MCP server and a browser that Playwright can
  install.
- `README.md` component table: the two skills and the MCP server.
- `plugin.json`: description names browser-driven exploration and e2e suites; keywords
  gain `e2e`, `playwright`.
- `docs/AI_SDLC.md`: Verify gains `explore`; Build gains `e2e-suite` (write); Review gains
  `e2e-suite` (review).
- `docs/BEST_PRACTICES.md` (it covers Claude Code practices, so the E2E checklist stays in
  `e2e-suite/reference.md`): one row "Write browser tests to Playwright's best practices"
  pointing to that checklist, enforced by `e2e-suite` and `e2e_lint.py`; and in the
  security section "Pin a plugin-shipped MCP server to an exact version and pre-approve
  only the tools a skill needs", enforced by `tests/test_manifests.py`.
- `templates/gitignore.template`: `explore-results/` under Test output.
- `docs/claude-code-commands.md` `/mcp` row: this plugin's `playwright` server as the example.
- `docs/verification-log.md`: rows from the live checks below.

## Live checks (logged in `docs/verification-log.md`)

All run on Sonnet. Headless runs use the subscription; the count is stated before running
them. Neither skill pre-approves starting the app or running tests, so each headless run
passes `--allowedTools` with the exact commands it needs (the app's start command and its
`pytest -m e2e` command, plus the browser tools and `Write`), and the log row records them.
1. MCP server: `claude --plugin-dir plugins/agentic-sdlc`, `/mcp` shows
   `plugin:agentic-sdlc:playwright` connected; one `browser_navigate` to a local page works.
   Interactive, Windows.
2. explore: run against the showcase app on `main`, served locally (never the
   `seeded-bugs` branch from this machine). Pass: report written, every finding has two
   reproductions and evidence, coverage table lists every flow doc.
3. e2e-suite write: one flow of the showcase app, in a worktree. Pass: lint clean, the new
   tests pass twice, every locator taken from a snapshot.
4. e2e-suite review: the showcase app's `tests/e2e/`. Pass: findings carry ids and lines;
   no file edited (`git status` clean).
5. Linux: `wsl -d Ubuntu -- bash scripts/linux_check.sh` before the push. Docker use is
   the owner's later bug-hunt run and stays marked unverified until then.

## Verification

`ruff check .`, `pytest`, `claude plugin validate --strict .` and
`claude plugin validate --strict plugins/agentic-sdlc`, audit of this repo still at its full
score, then the live checks above.

## Open questions

- Skill names: `explore` and `e2e-suite` here. The showcase app's catalogue calls the
  planned skill `bug-hunt`; renaming the app's entry is the app's change.
- If the Windows probe needs the launcher, the server runs as `python` and does not start
  where only `python3` is on `PATH` (the same limit the hooks have).

## Probe results (build step 0, 2026-11-23)

- `claude --plugin-dir plugins/agentic-sdlc mcp list` on Windows:
  `plugin:agentic-sdlc:playwright: npx -y @playwright/mcp@0.0.86 --headless --isolated -
  Connected`. Plain `npx` works, so the launcher is not built.
- 0.0.86 exposes 25 tools. `browser_run_code_unsafe` is on by default; there is no
  `browser_install` tool. So a missing browser is handled by showing the server's error
  and its install command, run only on the user's yes.
- Auto-named snapshots and screenshots go to `.playwright-mcp/` under the workspace root;
  it is git-ignored here and in the template. A screenshot `filename` of
  `explore-results/probe/shot.png` landed at that path under the workspace root.
- The run folder is `explore-results/<YYYYMMDD>-<n>/`, not `<YYYYMMDD-HHMM>`: Claude knows
  the date but not reliably the time.
- Whether a per-tool `allowed-tools` entry matches a plugin MCP tool is checked in live
  check 2.
