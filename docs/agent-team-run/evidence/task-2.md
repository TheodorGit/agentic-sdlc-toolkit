Task: Write commit_rules.py and lint_on_edit.py
Command: .venv/Scripts/ruff.exe check . ; then pipe tests (Git Bash, repo root, S=<scratch dir> holding bad.py = "import os\n"):
  echo '{"tool_name":"Bash","cwd":".","tool_input":{"command":"git commit --no-verify -m \"Fix\""}}' | .venv/Scripts/python.exe plugins/agentic-sdlc/hooks/commit_rules.py
  echo '{"tool_name":"Bash","cwd":".","tool_input":{"command":"git commit -m \"Add commit rules hook\""}}' | .venv/Scripts/python.exe plugins/agentic-sdlc/hooks/commit_rules.py
  printf '{"tool_name":"Write","cwd":".","tool_input":{"file_path":"%s/bad.py"}}' "$S" | .venv/Scripts/python.exe plugins/agentic-sdlc/hooks/lint_on_edit.py
  printf '{"tool_name":"Write","cwd":".","tool_input":{"file_path":"%s"}}' "$(pwd -W)/plugins/agentic-sdlc/hooks/lint_on_edit.py" | .venv/Scripts/python.exe plugins/agentic-sdlc/hooks/lint_on_edit.py
Exit code: 0
Output:
All checks passed!
ruff exit 0
Commit blocked by the repo's commit rules: --no-verify skips the repo's hooks; drop it and fix what the hooks report.
commit_rules blocked-case exit 2
commit_rules clean-case exit 0
{"decision": "block", "reason": "ruff found problems in C:/Users/<user>/AppData/Local/Temp/claude/4ffb758f0b234e4d/3c7ba4f2-6c1a-4d0d-9aff-1debe8e1acc0/scratchpad/bad.py:\nC:\\Users\\<user>\\AppData\\Local\\Temp\\claude\\4ffb758f0b234e4d\\3c7ba4f2-6c1a-4d0d-9aff-1debe8e1acc0\\scratchpad\\bad.py:1:8: F401 [*] `os` imported but unused\nFound 1 error.\n[*] 1 fixable with the `--fix` option."}
lint_on_edit unused-import exit 0
lint_on_edit clean-file exit 0

(ruff exits 0; commit_rules exits 2 only on the blocked case, as the spec requires; lint_on_edit exits 0 and prints block JSON only for the F401 file.)
