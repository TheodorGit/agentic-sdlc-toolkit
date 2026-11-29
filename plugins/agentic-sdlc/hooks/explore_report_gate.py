"""PreToolUse hook: holds explore.md until explore_check.py --gate passes; guards its files."""

import json
import posixpath
import re
import subprocess
import sys
from pathlib import Path

NAME = "explore_report_gate.py"
TIMEOUT = 20
MAX_LINES = 40
TARGET = re.compile(r"(^|/)explore-results/[^/]+/(explore\.md|check\.log|scope\.json)$")
SCRIPT_ONLY = {
    "check.log": "check.log is written only by explore_check.py; run the script instead",
    "scope.json": "scope.json is written only by explore_check.py --scope; run the script instead",
}
CHECK = (Path(__file__).resolve().parent.parent / "skills" / "explore" / "scripts"
         / "explore_check.py")
BLOCKED = ("explore.md is blocked until explore_check.py --gate passes: "
           "fix these, then write the report again")


def note(text: str) -> str:
    return f"{NAME}: {text}"


def decide(event: dict) -> tuple[int, str]:
    """Return the exit code and the stderr message."""
    tool_input = event.get("tool_input")
    path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if event.get("tool_name") != "Write" or not isinstance(path, str):
        return 0, ""
    match = TARGET.search(posixpath.normpath(path.replace("\\", "/")).casefold())
    if not match:
        return 0, ""
    if match.group(2) in SCRIPT_ONLY:
        return 2, SCRIPT_ONLY[match.group(2)]
    if not CHECK.is_file():
        return 0, note(f"{CHECK} not found, report not checked")
    # Cut by hand: os.path on Linux does not split on a backslash.
    run = path[:max(path.rfind("/"), path.rfind("\\"))]
    content = tool_input.get("content")
    report = content if isinstance(content, str) else ""
    try:
        proc = subprocess.run([sys.executable, str(CHECK), run, "--gate"],
                              input=report.encode("utf-8"), capture_output=True,
                              timeout=TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return 0, note(f"explore_check.py timed out after {TIMEOUT}s, report not checked")
    except OSError as exc:
        return 0, note(f"could not run explore_check.py ({exc}), report not checked")
    lines = [line for line in proc.stdout.decode("utf-8", errors="replace").splitlines()
             if line.strip()]
    if proc.returncode == 0:
        return 0, ""
    if proc.returncode == 1 and lines:
        message = [BLOCKED, *lines[:MAX_LINES]]
        if len(lines) > MAX_LINES:
            message.append(f"... {len(lines) - MAX_LINES} more")
        return 2, "\n".join(message)
    detail = proc.stderr.decode("utf-8", errors="replace").strip().splitlines()
    return 0, note(f"explore_check.py exit {proc.returncode}, report not checked"
                   + (f" ({detail[0]})" if detail else ""))


def main() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
        if not isinstance(event, dict):
            raise ValueError("hook input is not a JSON object")
        code, message = decide(event)
    except Exception as exc:  # a broken hook must never block work
        code, message = 0, note(f"skipped, {exc}")
    if message:
        sys.stderr.buffer.write((message + "\n").encode("utf-8", errors="replace"))
        sys.stderr.flush()
    return code


if __name__ == "__main__":
    sys.exit(main())
