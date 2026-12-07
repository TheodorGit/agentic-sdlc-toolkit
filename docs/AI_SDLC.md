# The AI-driven lifecycle and which component serves each phase

Claude does the work in every phase; a person approves at three gates. What each component
does is in [the plugin README](../plugins/agentic-sdlc/README.md).

| Phase | Components | Human gate |
|---|---|---|
| Set up the repo | `/agentic-sdlc:audit`, `templates/`, `/agentic-sdlc:docs-setup` | - |
| Specify | `/agentic-sdlc:spec` | - |
| Plan | `/agentic-sdlc:dev` loads `plan-change`; `plan-reviewer` | **Gate 1:** the person types `/agentic-sdlc:build-change <plan path>`; `plan_approval` holds every write outside `docs/plans/` until then, and again when the plan changes |
| Small change | `/agentic-sdlc:small-change` (no spec or plan), then `/agentic-sdlc:commit` | No Gate 1; Gates 2 and 3 hold through `commit` |
| Build | `/agentic-sdlc:build-change` (unit tests only); `lint_on_edit` | - |
| QA | `/agentic-sdlc:qa` loads `test-change` in a headless session the build starts; it writes the integration, API and e2e tests (`/agentic-sdlc:e2e-suite write` for browser tests), judges the unit tests and runs every check; `qa_write_scope`, `qa_report_gate`. The build answers each finding and runs QA again, up to three runs | - |
| Verify | `verifier`, skipped by `commit` when the newest QA report is `ready` and no file changed since it (`qa_fresh.py`) | - |
| Review | `rules-reviewer`; `/agentic-sdlc:e2e-suite review` | - |
| Docs | `docs-updater`, run by `commit` | reviewed at Gate 2 with the code |
| Commit | `/agentic-sdlc:commit`; `commit_rules`; `ask` rule on `git commit`; the git `commit-msg` docs check | **Gate 2:** approve the files, docs and message |
| Push | `commit` stops and prints the command; `/security-review` (built-in) first; `ask` rule on `git push` | **Gate 3:** approve the push |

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
    D --> QF{"qa_fresh.py: ready QA run, nothing changed since?"}
    QF -- no --> V[verifier]
    QF -- yes --> R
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
