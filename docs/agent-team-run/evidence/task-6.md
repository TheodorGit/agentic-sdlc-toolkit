Task: Review hooks and tests against repo rules
Command: agentic-sdlc:rules-reviewer on plugins/agentic-sdlc/hooks/commit_rules.py, plugins/agentic-sdlc/hooks/lint_on_edit.py, tests/test_hooks.py
Exit code: 0
Output:
T5 verdict: COMPLIANT WITH NOTES. I found 2 Minor findings and no Blocker or Major ones.
Rules checked: 14 (from: AGENTS.md, CLAUDE.md, docs/hooks-spec.md; there are no .claude/rules files)
1. [Minor] plugins/agentic-sdlc/hooks/commit_rules.py:254-257 - one-line-subject check is skipped when a subject line contains `$(` or a backtick; the spec rule (hooks-spec.md:99) has no exception. Fix: write the exception into the spec with a test, or limit it to truly dynamic text.
2. [Minor] plugins/agentic-sdlc/hooks/commit_rules.py:14,29-30,184,211,225,237,306 - extras not in the spec ($(cat <<EOF) resolved to the heredoc body; value-taking flags skip their value; `--` stops flag parsing; backtick escape for PowerShell). No conflict with the spec's intent; fix by adding them to hooks-spec.md. Related gap: `--trailer "Co-authored-by: Claude ..."` passes; consider adding trailers to the spec's message rules.
Not checkable from the diff: verification-log entry after a live trigger (AGENTS.md); plugin.json version bump (CLAUDE.md); test/ruff results (taken from the lead's verification).
Lead hash re-check after T5: commit_rules.py OK, lint_on_edit.py OK, tests/test_hooks.py OK, hooks.json OK (sha256sum -c, exit 0).
