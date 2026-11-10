---
name: audit
description: Score a repository against Claude Code best practices (CLAUDE.md and AGENTS.md, shared settings and permissions, agents, skills, hooks, plugin manifests) and explain the gaps in priority order. Use when asked to audit, check, score or review a repo's Claude Code or AI-SDLC setup, or before and after improving it.
argument-hint: "[repo-path]"
allowed-tools: Bash(python *), Read, Glob, Grep
---

# Audit a repo's Claude Code setup

1. Pick the target: the path in `$ARGUMENTS`, or the current working directory if none.
2. Run the deterministic checks. Do not judge items yourself that the script checks:

   ```
   python "${CLAUDE_SKILL_DIR}/scripts/audit.py" <target> --json
   ```

   If `python` is not found, try `python3`. The script uses only the standard library.
3. Report in this shape:
   - **Score** line exactly as the script computed it (passed/scored and percent). The
     score counts only checks a file can show; never fold manual items into it.
   - **Fix first**: the failing checks, most damaging first. Security and sharing gaps
     (secrets readable, settings or rules git-ignored) before hygiene. For each: the check
     id, what is wrong in this repo (quote the script's detail), and the concrete fix.
     Link the `source` URL.
   - **Manual checks**: the `manual` items, each with one line on how to check it by
     hand in this repo. You may look at the repo to give a view, but label it opinion.
4. Change nothing. This skill reports. If the user then asks for fixes, propose them as a
   plan first.

The checklist behind every check, with sources, is in the plugin's
`docs/BEST_PRACTICES.md`.
