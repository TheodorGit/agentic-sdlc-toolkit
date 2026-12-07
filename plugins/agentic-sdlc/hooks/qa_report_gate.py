"""PreToolUse hook of test-change: holds qa-results/<run>/qa.md until qa_check.py passes."""

import json
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path

NAME = "qa_report_gate.py"
TIMEOUT = 20
MAX_LINES = 40
TOOLS = ("Write", "Edit", "NotebookEdit")
QA_CHECK = (Path(__file__).resolve().parent.parent / "skills" / "test-change" / "scripts"
            / "qa_check.py")
FRESH = (Path(__file__).resolve().parent.parent / "skills" / "commit" / "scripts"
         / "qa_fresh.py")
REPORT = re.compile(r"^qa-results/[^/]+/qa\.md$")
REPORT_EDIT = "write the whole qa.md with Write, so qa_check.py can check it"
REPORT_BLOCKED = "qa.md is blocked until qa_check.py passes: fix these, then write it again"


def note(text: str) -> str:
    return f"{NAME}: {text}"


def norm(path: str) -> str:
    # By hand: on Linux os.path does not split on a backslash.
    return posixpath.normpath(path.replace("\\", "/"))


def forms(folder: str) -> set:
    """The folder as given and as resolved, so a short or linked name still matches."""
    out = {norm(folder)}
    try:
        out.add(norm(os.path.realpath(folder)))
    except (OSError, ValueError):
        pass
    return {f.rstrip("/").casefold() for f in out}


def under(path: str, folders: set) -> str | None:
    """Return the path relative to the first folder it is under, else None."""
    low = path.casefold()
    for folder in folders:
        if low.startswith(folder + "/"):
            return path[len(folder) + 1:]
    return None


def record_tree(root: str, run: str) -> str:
    """Save the work tree beside the report so commit can tell later whether it changed.

    Returns a note on failure; the Write is allowed either way, and commit then runs the verifier.
    """
    if not FRESH.is_file():
        return note(f"{FRESH} not found, work tree not recorded")
    try:
        proc = subprocess.run([sys.executable, str(FRESH), "record", run], cwd=root,
                              capture_output=True, timeout=TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return note(f"qa_fresh.py timed out after {TIMEOUT}s, work tree not recorded")
    except OSError as exc:
        return note(f"could not run qa_fresh.py ({exc}), work tree not recorded")
    if proc.returncode == 0:
        return ""
    detail = proc.stderr.decode("utf-8", errors="replace").strip().splitlines()
    return note(f"qa_fresh.py exit {proc.returncode}, work tree not recorded"
                + (f" ({detail[0]})" if detail else ""))


def check_report(root: str, run: str, content) -> tuple[int, str]:
    report = content if isinstance(content, str) else ""
    if not QA_CHECK.is_file():
        return 0, note(f"{QA_CHECK} not found, report not checked")
    try:
        proc = subprocess.run([sys.executable, str(QA_CHECK), "-"], cwd=root,
                              input=report.encode("utf-8"), capture_output=True,
                              timeout=TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return 0, note(f"qa_check.py timed out after {TIMEOUT}s, report not checked")
    except OSError as exc:
        return 0, note(f"could not run qa_check.py ({exc}), report not checked")
    lines = [line for line in proc.stdout.decode("utf-8", errors="replace").splitlines()
             if line.strip()]
    if proc.returncode == 0:
        return 0, record_tree(root, run)
    if proc.returncode == 1 and lines:
        message = [REPORT_BLOCKED, *lines[:MAX_LINES]]
        if len(lines) > MAX_LINES:
            message.append(f"... {len(lines) - MAX_LINES} more")
        return 2, "\n".join(message)
    detail = proc.stderr.decode("utf-8", errors="replace").strip().splitlines()
    return 0, note(f"qa_check.py exit {proc.returncode}, report not checked"
                   + (f" ({detail[0]})" if detail else ""))


def decide(event: dict) -> tuple[int, str]:
    """Return the exit code and the stderr message."""
    if event.get("tool_name") not in TOOLS:
        return 0, ""
    tool_input = event.get("tool_input")
    if not isinstance(tool_input, dict):
        return 0, note("tool_input is not an object, not checked")
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(path, str) or not path:
        return 0, note("no file path in tool_input, not checked")
    root = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd")
    if not isinstance(root, str) or not root:
        return 0, note("no CLAUDE_PROJECT_DIR or cwd, not checked")
    rel = under(norm(path), forms(root))
    if rel is None or not REPORT.match(rel.casefold()):
        return 0, ""
    if event.get("tool_name") != "Write":
        return 2, REPORT_EDIT
    return check_report(root, posixpath.dirname(rel), tool_input.get("content"))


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
