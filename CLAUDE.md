@AGENTS.md

## Claude Code specifics
- Start sessions here with `claude --plugin-dir plugins/agentic-sdlc` so the plugin you are editing is live.
  If the plugin is also installed for the user, disable that copy first
  (`claude plugin disable agentic-sdlc@agentic-sdlc-marketplace`) or hooks fire twice.
- Plans go through the `plan-reviewer` agent before any build step starts.
- Bump `version` in `plugins/agentic-sdlc/.claude-plugin/plugin.json` when a change should reach installed
  copies; installs are cached snapshots.
- Agent teams are experimental and NOT enabled in `.claude/settings.json`: while the flag is
  on, every subagent call launches as a teammate instead, which changes how the reviewers
  run. Start a team session explicitly: `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1 claude ...`
  (Git Bash) or `$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1; claude ...` (PowerShell).
  `teammateMode` is set to in-process in settings.
