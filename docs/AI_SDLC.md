# The AI-driven lifecycle and which component serves each phase

Claude does the work in every phase; a person approves at three gates. Components are in
`plugins/agentic-sdlc/` unless marked as Claude Code built-ins.

| Phase | Component | Human gate |
|---|---|---|
| Set up the repo | `/agentic-sdlc:audit` scores the Claude Code setup and lists the gaps, each pointing to the template in `templates/` that fixes it | - |
| Specify | `/agentic-sdlc:spec` asks the framing questions, drafts the details for review, then writes a spec with checkable acceptance criteria, labelled assumptions and open questions | - |
| Plan | plan mode (built-in), then the `plan-reviewer` agent | **Gate 1:** approve the plan after the review |
| Build | Claude in acceptEdits or auto mode; `lint_on_edit` hook; `team_gate` hook for agent teams | - |
| Verify | `verifier` agent runs the repo's documented checks | - |
| Triage failures | `/agentic-sdlc:triage-failures` groups a run's failures by root cause into a short report, with optional defect drafts | - |
| Review | `rules-reviewer` agent checks the change against `CLAUDE.md`, `AGENTS.md`, `.claude/rules/` | - |
| Commit | `/agentic-sdlc:ship` (verifier, rules-reviewer, summary); `commit_rules` hook; `ask` rule on `git commit` | **Gate 2:** approve the files and message before the commit |
| Push / merge | `/agentic-sdlc:ship` stops and prints the command; `ask` rule on `git push` | **Gate 3:** approve the push |

```mermaid
flowchart LR
    A[Audit setup] --> S[Spec]
    S --> P[Plan]
    P --> PR[plan-reviewer]
    PR --> G1{Gate 1: plan approved?}
    G1 -- no --> P
    G1 -- yes --> B[Build]
    B --> V[verifier]
    V -- fail --> T[triage-failures]
    T --> B
    V -- pass --> R[rules-reviewer]
    R -- violations --> B
    R -- compliant --> G2{Gate 2: commit approved?}
    G2 -- no --> B
    G2 -- yes --> C[Commit]
    C --> G3{Gate 3: push approved?}
    G3 -- yes --> U[Push]
```

Gate 2 and Gate 3 are each held twice: by the `ship` skill, which never commits in the same
turn as its summary and never pushes, and by `ask` permission rules in
`.claude/settings.json`, which make Claude Code ask before any `git commit` or `git push`
whatever started it.
