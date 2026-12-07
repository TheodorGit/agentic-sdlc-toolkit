# Working rules

`CLAUDE.md` imports this file, so it loads into every Claude Code session; other coding
agents read it directly. Keep it short and checkable. Fix a wrong line here rather than
noting it elsewhere.

## What this repo is
A Claude Code plugin (`agentic-sdlc`) and its own marketplace (`agentic-sdlc-marketplace`).
The repo root is the marketplace (`.claude-plugin/marketplace.json`). The plugin lives in
`plugins/agentic-sdlc/` (`agents/`, `skills/`, `hooks/`, `.claude-plugin/plugin.json`), so
installs ship only that folder, never tests, docs or this file. `docs/INDEX.md` maps the docs.

## Commands
- Install dev tools: `python -m venv .venv` then `.venv/Scripts/pip install -r requirements-dev.txt`
- Lint: `ruff check .`
- Tests: `pytest`
- Lint and tests on Linux, as CI runs them: `bash scripts/linux_check.sh` (from Windows:
  `wsl -d Ubuntu -- bash scripts/linux_check.sh`; if WSL does not start, report it as skipped,
  not failed: CI runs the same checks)
- Plugin check: `claude plugin validate --strict .` and `... plugins/agentic-sdlc` (no login
  needed; CI runs both)
- Audit a repo: `python plugins/agentic-sdlc/skills/audit/scripts/audit.py <repo-path>`
- Skill evals (use Claude, local only): `local-evals/<skill>/`, run with skill-creator

## Rules
- A component (agent, skill, hook) is not done until it has been triggered in a real
  session and the result is written in `docs/verification-log.md`: command, outcome,
  pass or fail. Unit tests alone do not count.
- Every hook script has tests in `tests/` that pipe hook JSON into it. A hook reads stdin as
  UTF-8 bytes (`errors="replace"`); blocks with exit 2 and a short how-to-fix reason on stderr,
  or with decision JSON on exit 0, never both; and fails open: bad input or an unexpected error
  exits 0 with a one-line `<script name>:` note on stderr.
- A rule here that a script can check gets a test in `tests/`; don't leave it to review alone.
- Run each check once per state of the files and take pass or fail from that run's exit code
  and output. Run it again only after a file it covers changed, never to re-read a result. Run
  the commands as written above, adding no flags (`pyproject.toml` already passes `-q`; a
  second `-q` hides pytest's summary line).
- A plan that adds an agent, skill or hook, or a new practice to one, cites the official docs
  it follows under `## Sources`: Anthropic's docs for the feature, the vendor's docs for its
  domain, or an established practice where neither exists. A practice gets a row in
  `docs/BEST_PRACTICES.md` only when an audit check, hook, script, test or component enforces it.
  A fix cites none: its `## Sources` says `None: a fix`.
- Every skill, new or rebuilt, is built with Anthropic's skill-creator skill
  (`anthropic-skills:skill-creator`) and its eval loop. Iterations use cheap eval prompts; a full
  run of the skill's real task is the live run the first rule asks for.
- Skill and hook scripts use only the Python standard library, so they run wherever the
  plugin is installed.
- Reviewer agents never get write tools (Edit, Write, NotebookEdit, Bash).
- CI and `pytest` never call Claude and never need an API key. Runs that use Claude
  (reviewer fixtures, evals) are local only and say so in their name.
- A human reviews the change before every commit. Show the diff summary and the check results,
  then wait for approval; `.claude/settings.json` makes every `git commit` ask first.

## Docs
- Reference docs say what the project does now and change with the code: `README.md`,
  `plugins/agentic-sdlc/README.md`, `docs/INDEX.md`, `docs/AI_SDLC.md` and
  `docs/BEST_PRACTICES.md`.
- Rules say how work is done: `AGENTS.md` and `CLAUDE.md`.
- Intent docs say what was decided and why, before the code: `docs/plans/`. They describe a
  target and are not edited to match the code; once the change is pushed the plan is deleted
  (git keeps it).
- The log `docs/verification-log.md` holds each component's latest live run: a new run replaces
  the rows it supersedes (git keeps the older ones). A row may cover several components, or one
  mode of a component. A finding no run has closed goes under its Open findings heading until
  a run closes it.

## Style
- Plain ASCII in code. No em dashes in code or commit messages.
- A file may open with one line saying what it is. Comment only a reason the code
  cannot show.
- Don't narrate. Report outcomes, decisions needed and blockers; skip what the diff shows.
- Code, comments and reference docs state what is true now. By default, delete removed things without a
  "deprecated" note or change history. Write down why something was removed only when a reader
  would otherwise be confused or add it back.
- Commit messages: one subject line, imperative.
