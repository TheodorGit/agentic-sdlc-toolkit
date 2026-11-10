# agentic-sdlc

Claude Code best practices as working parts for an AI-driven software lifecycle.

| Component | What it does |
|---|---|
| `agentic-sdlc:plan-reviewer` (agent) | Reviews an implementation plan before code is written and verifies every file, function and command it names. Read-only. |
| `agentic-sdlc:rules-reviewer` (agent) | Reviews a change against the repo's own `CLAUDE.md`, `AGENTS.md` and `.claude/rules/`. Read-only. Pass it the diff. |
| `agentic-sdlc:verifier` (agent) | Runs the repo's documented checks and reports pass or fail with the command output as evidence. Never edits. |
| `/agentic-sdlc:audit [repo]` (skill) | Scores a repository against the Claude Code best-practice checklist and lists the gaps, most damaging first. |

Install:

```
claude plugin marketplace add TheodorGit/agentic-sdlc-toolkit
claude plugin install agentic-sdlc@agentic-sdlc-marketplace
```

The audit script needs Python 3.11+ and nothing else. Source, docs and the full checklist:
https://github.com/TheodorGit/agentic-sdlc-toolkit
