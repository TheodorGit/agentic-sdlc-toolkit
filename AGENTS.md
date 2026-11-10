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
- Plugin check: `claude plugin validate --strict .` and `... plugins/agentic-sdlc` (no login
  needed; CI runs both)
- Audit a repo: `python plugins/agentic-sdlc/skills/audit/scripts/audit.py <repo-path>`
- Work on the plugin live: `claude --plugin-dir plugins/agentic-sdlc`, then `/reload-plugins` after each edit

## Rules
- A component (agent, skill, hook) is not done until it has been triggered in a real
  session and the result is written in `docs/verification-log.md`: command, outcome,
  pass or fail. Unit tests alone do not count.
- Every hook script has tests in `tests/` that pipe hook JSON into it.
- Skill and hook scripts use only the Python standard library, so they run wherever the
  plugin is installed.
- Reviewer agents never get write tools (Edit, Write, NotebookEdit, Bash).
- CI and `pytest` never call Claude and never need an API key. Runs that use Claude
  (reviewer fixtures, evals) are local only and say so in their name.
- Nothing in this repo may name a client, employer or private system.

## Style
- Plain ASCII in code. No em dashes in code or commit messages.
- A file may open with one line saying what it is. Comment only a reason the code
  cannot show.
- Commit messages: one subject line, imperative, no AI attribution.
