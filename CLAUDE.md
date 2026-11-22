@AGENTS.md

## Claude Code specifics
- Start sessions here with `claude --plugin-dir plugins/agentic-sdlc` so the plugin you are editing is live.
  If the plugin is also installed for the user, disable that copy first
  (`claude plugin disable agentic-sdlc@agentic-sdlc-marketplace`) or hooks fire twice.
- A change that has a plan sends it to the `plan-reviewer` agent before the build starts.
- Bump `version` in `plugins/agentic-sdlc/.claude-plugin/plugin.json` once per release, before the
  push that should reach installed copies; installs are cached snapshots of the pushed repo.
  Local commits that are not pushed do not bump it.
- Local runs are Windows and CI is Linux, so a green local `pytest` does not prove CI passes.
  Before every push, run `wsl -d Ubuntu -- bash scripts/linux_check.sh` (ruff and pytest on
  Linux); if WSL fails to start with ERROR_NO_SYSTEM_RESOURCES, run `wsl --shutdown` and retry.
  After the push, check the CI run (`gh run list --limit 1`, then `gh run view <id> --log-failed`
  if it failed); a push is not done until its run is green.
- Agent teams are experimental and NOT enabled in `.claude/settings.json`: while the flag is
  on, every subagent call launches as a teammate instead, which changes how the reviewers
  run. Start a team session from a new terminal with
  `claude --plugin-dir plugins/agentic-sdlc --settings <file>`, where the file's `env` sets
  `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, `CLAUDE_CODE_ENABLE_TODO_TOOLS=1` (Task tools are
  off by default on newer models) and `AGENTIC_SDLC_TEAM_GATE=1` (turns on `team_gate`).
  Use `--settings` env, not shell exports: teammates do not inherit the shell's env.
  `teammateMode` is set to in-process in settings.
- Use acceptEdits, not auto mode, for writes under `plugins/agentic-sdlc/` while the session
  loads it with `--plugin-dir`: auto mode has refused such writes with "no verdict", even with
  an exact-path allow rule, while the same write passed with the plugin not loaded (probe in
  `docs/verification-log.md`).
