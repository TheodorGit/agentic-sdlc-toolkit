---
name: audit
description: Scores a repository against Claude Code best practices (CLAUDE.md and AGENTS.md, shared settings and permissions, agents, skills, hooks, plugin manifests) and explains the gaps in priority order. Use when asked to audit, check, score or review a repo's Claude Code or AI-SDLC setup, or before and after improving it.
argument-hint: "[repo-path]"
allowed-tools: Bash(python "${CLAUDE_SKILL_DIR}/scripts/audit.py" *), Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/audit.py" *), PowerShell(python "${CLAUDE_SKILL_DIR}/scripts/audit.py" *), PowerShell(python3 "${CLAUDE_SKILL_DIR}/scripts/audit.py" *), Read, Glob, Grep
disallowed-tools: Edit, Write, NotebookEdit
---

# Audit a repo's Claude Code setup

1. Pick the target: the path in `$ARGUMENTS`, or the current working directory if none.
2. Run the deterministic checks. Do not judge items yourself that the script checks:

   ```
   python "${CLAUDE_SKILL_DIR}/scripts/audit.py" <target> --json
   ```

   Run it alone, exactly as written (only this command is pre-approved). If `python` is not
   found, use `python3`. The script uses only the standard library.
3. Report in this shape:
   - **Score** line exactly as the script computed it (passed/scored and percent). The
     score counts only checks a file can show; never fold manual items into it.
   - **Fix first**: the failing checks, most damaging first. Security and sharing gaps
     (secrets readable, settings or rules git-ignored) before hygiene. For each: the check
     id, what is wrong in this repo (quote the script's detail), and the concrete fix.
     Link the `source` URL. Where a template covers the fix, name it by its path under
     `${CLAUDE_SKILL_DIR}/../../templates/` and the real path it is copied to:

     | Failing check | Template | Copy to |
     |---|---|---|
     | MEM-1, MEM-2, MEM-4 | `CLAUDE.md.template` | `CLAUDE.md` |
     | MEM-4, MEM-5 | `AGENTS.md.template` | `AGENTS.md` |
     | MEM-6, SET-2 | `gitignore.template` (merge into an existing one) | `.gitignore` |
     | MEM-7 | `claude/rules/testing.md.template` | `.claude/rules/testing.md` |
     | SET-1, SET-3, SET-4 | `claude/settings.json.template` (merge into an existing one) | `.claude/settings.json` |
     | (no pre-commit config yet) | `pre-commit-config.yaml.template` | `.pre-commit-config.yaml` |

     `CLAUDE.local.md.example` is a starting point for personal notes (`CLAUDE.local.md`).
     DOC-1 (a flow doc lists a file that is gone) is fixed by editing that flow doc's
     `## Files` section. DOC-2 (the copied docs check is missing or out of date) is fixed by
     running `/agentic-sdlc:docs-setup` again, which only re-copies the script. A failing
     GIT-2 (the folder is not a git repository) comes first in the fixes: its fix is
     `git init`, with no template, and the checks of what git ignores run only after it.
   - **Manual checks**: the `manual` items, each with one line on how to check it by
     hand in this repo. GIT-1 already carries what the script found (hooks installed,
     missing, or blocked by `core.hooksPath`); quote it. You may look at the repo to give
     a view, but label it opinion.
4. Change nothing. This skill reports. If the user then asks for fixes, propose them as a
   plan first.

The checklist behind every check, with sources, is `docs/BEST_PRACTICES.md` in
https://github.com/TheodorGit/agentic-sdlc-toolkit (it is not installed with the plugin).
