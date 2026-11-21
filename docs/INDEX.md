# Docs index

| Doc | What it answers |
|---|---|
| [AI_SDLC.md](AI_SDLC.md) | The lifecycle as a table and diagram: which component serves each phase and where the three human gates are |
| [BEST_PRACTICES.md](BEST_PRACTICES.md) | Which Claude Code best practices this toolkit follows, the source for each, and how each is enforced (audit check id, hook, or manual) |
| [claude-code-commands.md](claude-code-commands.md) | The Claude Code commands, grouped by SDLC phase, with when to use each and hands-on exercises in this repo |
| [verification-log.md](verification-log.md) | Every component triggered in a real session: command, outcome, pass or fail |
| [hooks-spec.md](hooks-spec.md) | The contract for each hook script: inputs, exit codes, the cases tests must cover, known limits |
| [plans/](plans/) | The plan behind each change: what was decided and why, kept as written when it was built |

Plugin components live in [`../plugins/agentic-sdlc/`](../plugins/agentic-sdlc). Working
rules for this repo are in [`../AGENTS.md`](../AGENTS.md).
