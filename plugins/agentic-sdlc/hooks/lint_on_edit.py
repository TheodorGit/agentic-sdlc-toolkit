"""PostToolUse hook: runs ruff on an edited Python file and feeds its findings back to Claude."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

NAME = "lint_on_edit.py"
MAX_LINES = 40
TIMEOUT = 20


def note(text: str) -> None:
    sys.stderr.buffer.write(f"{NAME}: {text}\n".encode("utf-8", errors="replace"))
    sys.stderr.flush()


def find_ruff(project: Path) -> str | None:
    search = os.environ.get("PATH", "")
    # An empty PATH must mean "not on PATH"; never fall back to the current directory.
    if search:
        found = shutil.which("ruff", path=search)
        if found and Path(found).parent.resolve() != Path.cwd().resolve():
            return found
    for candidate in (project / ".venv" / "Scripts" / "ruff.exe",
                      project / ".venv" / "bin" / "ruff"):
        if candidate.is_file():
            return str(candidate)
    return None


def run(event: dict) -> str:
    """Return the decision JSON to print, or an empty string to stay quiet."""
    tool_input = event.get("tool_input")
    file_path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(file_path, str) or not file_path.lower().endswith(".py"):
        return ""
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".")
    target = Path(file_path)
    if not target.is_absolute():
        target = project / target
    if not target.is_file() or not target.resolve().is_relative_to(project.resolve()):
        return ""
    ruff = find_ruff(project)
    if ruff is None:
        return ""
    try:
        proc = subprocess.run(
            [ruff, "check", "--no-cache", "--output-format", "concise", str(target)],
            cwd=project, capture_output=True, timeout=TIMEOUT, check=False,
        )
    except subprocess.TimeoutExpired:
        note(f"ruff timed out after {TIMEOUT}s on {target}, not checked")
        return ""
    except OSError as exc:
        note(f"could not run ruff ({exc}), not checked")
        return ""
    if proc.returncode == 0:
        return ""
    if proc.returncode != 1:
        detail = proc.stderr.decode("utf-8", errors="replace").strip().splitlines()
        note(f"ruff exited {proc.returncode}, not checked"
             + (f" ({detail[0]})" if detail else ""))
        return ""
    output = proc.stdout.decode("utf-8", errors="replace").strip().splitlines()
    reason = f"ruff found problems in {file_path}:\n" + "\n".join(output[:MAX_LINES])
    return json.dumps({"decision": "block", "reason": reason})


def main() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
        if not isinstance(event, dict):
            raise ValueError("hook input is not a JSON object")
        decision = run(event)
    except Exception as exc:  # a broken hook must never block work
        note(f"skipped, {exc}")
        return 0
    if decision:
        sys.stdout.write(decision + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
