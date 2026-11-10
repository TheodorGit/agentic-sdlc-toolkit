# Claude Code best practices, and how this toolkit enforces them

Source: the official Claude Code docs at `https://code.claude.com/docs/en/<page>`, read
2026-11-10. **Enforced by** names the `/agentic-sdlc:audit` check id, a component, or
"manual" (a person has to judge it).

## Memory and context

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Commit a project `CLAUDE.md` (root or `.claude/CLAUDE.md`) | Shared context for every session and teammate | memory | MEM-1, MEM-3 |
| Keep each `CLAUDE.md` under 200 lines | Longer files lose adherence | memory | MEM-2 |
| Put only what Claude cannot infer in it: commands, gotchas, decisions | Everything else wastes context | best-practices | manual (MAN-1) |
| With an `AGENTS.md`, import it from `CLAUDE.md` (`@AGENTS.md`) | Claude reads AGENTS.md on its own only when no CLAUDE.md exists | memory | MEM-4, MEM-5 |
| Keep `CLAUDE.local.md` personal and git-ignored | Personal notes must not reach the repo | memory | MEM-6 |
| Path-specific rules in `.claude/rules/*.md` with `paths:` frontmatter | Load only when matching files are touched | memory | MEM-7 |
| Must-always and must-never rules go in hooks or `permissions.deny`, not prose | CLAUDE.md is context, not enforcement | best-practices | SET-3, hooks |

## Settings and permissions

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Commit `.claude/settings.json` | Team permissions, hooks and env are shared | settings | SET-1 |
| Keep `.claude/settings.local.json` git-ignored | Personal overrides stay local | settings | SET-2 |
| Read-deny secrets: `Read(./.env)`, `Read(./.env.*)` | A Read deny also blocks Edit and Write on the path | permissions | SET-3 |
| Set `attribution.commit` / `attribution.pr` deliberately (`includeCoAuthoredBy` is deprecated) | Commit trailers are a team decision | settings | SET-4 |

## Subagents

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Every agent has `name` and a specific `description` | Delegation matches on the description | sub-agents | AGT-1 |
| Restrict tools (`tools` or `disallowedTools`) | Enforced by Claude Code, not by the prompt | sub-agents | AGT-2 |
| Choose `model` per job (`haiku` for mechanical work; `inherit` is a deliberate choice) | Cost and quality | sub-agents | AGT-3 |
| Reviewers get no write tools | A reviewer that can edit stops being a reviewer | best-practices | AGT-4 |
| Restate rules in the delegation prompt | Subagents do not inherit the conversation | sub-agents | agent prompts |

## Skills

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| `skills/<name>/SKILL.md` with a `description` that leads with the use case | Only name and description sit in context until use | skills | SKL-1 |
| `description` + `when_to_use` within 1,536 characters | The listing truncates beyond it | skills | SKL-2 |
| `SKILL.md` under 500 lines; detail in reference files | Progressive disclosure | skills | SKL-3 |
| Scripts in `scripts/`, referenced from `SKILL.md` | Scripts run without loading into context | skills | SKL-4 |
| `disable-model-invocation: true` for side-effect workflows | Only a person should trigger them | skills | planned skills (`ship`, `bug-hunt`) |

## Hooks

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Reference scripts via `"$CLAUDE_PROJECT_DIR"` or `${CLAUDE_PLUGIN_ROOT}` | Hooks run from varying working directories | hooks | HK-1 |
| Test every hook script | A broken hook can block every session | hooks-guide | HK-2 |
| Stop hooks check `stop_hook_active` | Prevents an endless stop loop | hooks | HK-3 |
| Block with exit 2 + stderr, or JSON `permissionDecision`, never both | Defined behaviour | hooks | planned hooks |
| Hooks are best-effort; hard limits go in permissions | A timeout lets the call proceed | hooks | SET-3 |

## Plugins and marketplaces

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Kebab-case plugin `name`, not starting with `claude-` or `anthropic-` | Reserved names are refused | plugins-reference | PLG-1 |
| Set `version` and bump it to ship updates | Installs are pinned snapshots | plugins-reference | PLG-1 |
| Marketplace has `name`, `owner`; entries match plugin names; relative sources start with `./` | Install fails otherwise | plugin-marketplaces | PLG-2 |
| `claude plugin validate --strict` passes (works without login) | Catches manifest problems before users do | plugins-reference | PLG-3, CI |
| Keep the plugin in its own folder, separate from dev files | Installs copy the whole plugin folder; a root `CLAUDE.md` in a plugin is not loaded | validator, plugins-reference | layout (`plugins/agentic-sdlc/`) |
| Only manifests in `.claude-plugin/` | Components at the plugin root are what get loaded | plugins-reference | tests |

## Workflow

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Plan first (plan mode), review the plan, then build | Cheaper to fix a plan than code | best-practices | `plan-reviewer`, MAN-2 |
| Give Claude a pass/fail check and ask for the output as evidence | Proof instead of claims | best-practices | `verifier` |
| Check changes against the written rules before committing | Rules only matter if checked | best-practices | `rules-reviewer` |
| `/clear` between unrelated tasks; `/compact <focus>` when long | Context quality | best-practices | manual |
| Headless runs (`claude -p`) set `--max-turns` / `--max-budget-usd` and limit tools | Bounded unattended work | best-practices | manual |

## Agent teams (experimental)

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Enable with `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` only for team sessions | While on, every subagent call launches as a teammate instead | agent-teams | `CLAUDE.md` (not in shared settings) |
| `teammateMode: "in-process"` where split panes are unavailable (Windows) | Works in any terminal | agent-teams | `.claude/settings.json` |
| 3-5 teammates; never two on the same file | Avoids conflicting edits | agent-teams | planned team run |
| Gate `TaskCompleted` / `TeammateIdle` with hooks | Quality gates for teammates | agent-teams | planned `team_gate.py` |

## Security

| Practice | Why | Source | Enforced by |
|---|---|---|---|
| Review plugins and MCP servers before install | They run with your privileges | security | manual (MAN-3) |
| Run untrusted code in the sandbox, a devcontainer or a VM | Bash rules alone do not stop network access | security | manual (MAN-4) |
| Secrets never in tracked files | Public repos are scanned and indexed | security | gitleaks (pre-commit, CI) |
