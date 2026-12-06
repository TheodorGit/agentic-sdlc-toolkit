# The AI-driven lifecycle and which component serves each phase

Claude does the work in every phase; a person approves at three gates. Components are in
`plugins/agentic-sdlc/` unless marked as Claude Code built-ins.

| Phase | Component | Human gate |
|---|---|---|
| Set up the repo | `/agentic-sdlc:audit` scores the Claude Code setup and lists the gaps, each pointing to the template in `templates/` that fixes it; `/agentic-sdlc:docs-setup` writes the flow docs, architecture and index from the code and installs the docs check (`pre-commit install` is the owner's step) | - |
| Specify | `/agentic-sdlc:spec` reads the docs index, flow docs and design brief, asks the framing questions, drafts the details for review, then writes `docs/spec/<date>-<topic>.md` with checkable acceptance criteria, a numbered UI contract for UI work, labelled assumptions and open questions | - |
| Plan | `/agentic-sdlc:dev`, the senior engineer role, loads `plan-change`, which writes `docs/plans/<slug>.md` with `## Acceptance criteria` (or `Spec: <path>` when built from a spec), a `## UI contract` for UI work and a `## Coverage` table with one row per item, checked by `plan_check.py`; then the `plan-reviewer` agent (on Opus) checks the plan, the Coverage rows, the repo's engineering standard and that the pages a plan cites under `## Sources` say what it claims | **Gate 1:** the person approves by typing `/agentic-sdlc:build-change <plan path>` as its own message; the `plan_approval` hook records it (after `plan_check.py` passes again) and holds every write outside `docs/plans/` until then, and again when the plan changes |
| Small change | `/agentic-sdlc:small-change` skips spec, plan and plan review for a change within the size limits (3 code files, 100 lines unless `AGENTS.md` sets its own): `size_check.py` measures it, the local checks run, then `/agentic-sdlc:commit`. A bigger request edits nothing and gets slices plus a `/agentic-sdlc:dev` line | No Gate 1 (no plan); Gates 2 and 3 still hold through `commit` |
| Build | `/agentic-sdlc:build-change <plan path>` builds the approved plan to the engineering standard (`skills/dev/reference.md`) with a test per Coverage row, in acceptEdits or auto mode, on Sonnet, and leaves the checks to QA; `lint_on_edit` hook; `team_gate` hook for agent teams; `/agentic-sdlc:e2e-suite write` adds browser tests with locators taken from the live page through the `playwright` MCP server | - |
| QA | `/agentic-sdlc:qa <plan path>` in a separate headless session that `build-change` starts, loading `test-change`: reviews the criteria, analyses risk, designs tests by technique, writes and runs the missing ones, and writes `qa-results/<run>/qa.md` with a verdict computed by `qa_check.py`; the `qa_write_scope` and `qa_report_gate` hooks hold the session to test files and a checked report. The build session answers each finding (fixed, or disputed with a reason) and runs QA again, up to three runs; a criteria finding goes back through `plan-change` and Gate 1. The build does not run the checks itself: QA runs the tests, and the commit's verifier runs every check | - |
| Verify | `verifier` agent runs the repo's documented checks; `/agentic-sdlc:explore` (human-triggered) explores the flows the change touches (every flow with `--all`) in a headless browser and reports confirmed bugs with evidence; the `explore_report_gate` hook holds its report until `explore_check.py` passes on the charter files | - |
| Triage failures | `/agentic-sdlc:triage-failures` groups a run's failures by root cause into a short report, with optional defect drafts | - |
| Review | `rules-reviewer` agent checks the change against `CLAUDE.md`, `AGENTS.md`, `.claude/rules/`; `/agentic-sdlc:e2e-suite review` checks browser tests against Playwright's best practices | - |
| Docs | `docs-updater` agent, run by `/agentic-sdlc:commit` when `docs/flows/` exists or docs name a path or component the change removed: updates the flow docs, architecture and index to match the change and fixes those stale lines in reference docs, edits nothing else (`commit` compares the repo before and after) | reviewed at Gate 2 with the code |
| Commit | `/agentic-sdlc:commit` (docs-updater, verifier, rules-reviewer, summary; not the built-in `/ship`, which pushes); `commit_rules` hook; `ask` rule on `git commit`; the git `commit-msg` docs check (no Claude) blocks a commit that changes a listed file without its flow doc or a `Docs-checked:` line | **Gate 2:** approve the files, docs and message before the commit |
| Push / merge | `/agentic-sdlc:commit` stops, prints the command and says to run `/security-review` (built-in) first; `ask` rule on `git push` | **Gate 3:** approve the push |

```mermaid
flowchart LR
    A[Audit setup] --> DS[docs-setup]
    DS --> S[Spec]
    S --> P[dev: plan-change]
    P --> PR[plan-reviewer]
    PR --> G1{"Gate 1: person types /agentic-sdlc:build-change?"}
    G1 -- no --> P
    G1 -- yes --> B[build-change]
    SC[small-change] -- too big --> P
    SC --> LC[local checks]
    LC --> D
    B --> Q["qa: test-change (headless session)"]
    Q -- not ready --> F[dev: fix QA findings]
    F --> Q
    F -- criteria finding --> P
    Q -- ready --> D[docs-updater]
    D --> V[verifier]
    V -- fail --> T[triage-failures]
    T --> B
    V -- pass --> X[explore]
    X -- bug --> E[e2e-suite: failing test]
    E --> B
    V -- pass --> R[rules-reviewer]
    R -- violations --> B
    R -- compliant --> G2{Gate 2: commit approved?}
    G2 -- no --> B
    G2 -- yes --> DC[docs check in git]
    DC --> C[Commit]
    C --> G3{Gate 3: push approved?}
    G3 -- yes --> U[Push]
```

Gate 2 and Gate 3 are each held twice: by the `commit` skill, which never commits in the same
turn as its summary and never pushes, and by `ask` permission rules in
`.claude/settings.json`, which make Claude Code ask before any `git commit` or `git push`
whatever started it.

## Agent teams with `team_gate`

Agent teams are experimental (https://code.claude.com/docs/en/agent-teams). Start a team session
from a new terminal with `claude --plugin-dir plugins/agentic-sdlc --settings <file>`, where the
file's `env` sets `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, `CLAUDE_CODE_ENABLE_TODO_TOOLS=1` and
`AGENTIC_SDLC_TEAM_GATE=1`; teammates do not inherit shell exports. Give the lead a task list in
which every file has one owner, so no two teammates edit the same file. With the gate on, a task
completes only when `docs/agent-team-run/evidence/task-<id>.md` names the task, the verification
command, `Exit code: 0` and its output; the format and every blocked case are in
[hooks-spec.md](hooks-spec.md).
