"""PreToolUse hook of the QA skills: file writes reach test files and QA output only."""

import importlib.util
import json
import os
import posixpath
import sys
import tempfile
from pathlib import Path

NAME = "qa_write_scope.py"
TOOLS = ("Write", "Edit", "NotebookEdit")
PLUGIN = Path(__file__).resolve().parent.parent
SIZE_CHECK = PLUGIN / "skills" / "small-change" / "scripts" / "size_check.py"
OWN_FOLDERS = ("qa-results/", "explore-results/")
BLOCKED = ("the qa session writes only test files, qa-results/ and explore-results/; {} is "
           "none of these. Do not work around this: report what should change as a finding "
           "for the Dev session")
OUTSIDE = ("the qa session does not write outside the repo, except the temp folder and the "
           "session scratchpad; {} is outside")
DOT = ("the qa session does not write in a folder that starts with '.' (CI workflows, Claude "
       "settings); {} is in one")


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


def load_kind():
    spec = importlib.util.spec_from_file_location("agentic_sdlc_size_check", SIZE_CHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.kind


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
    target = norm(path)
    rel = under(target, forms(root))
    if rel is None:
        folders = forms(tempfile.gettempdir())
        scratch = event.get("scratchpad_dir")
        if isinstance(scratch, str) and scratch:
            folders |= forms(scratch)
        return (0, "") if under(target, folders) is not None else (2, OUTSIDE.format(path))
    if any(part.startswith(".") for part in rel.split("/")[:-1]):
        return 2, DOT.format(rel)
    if rel.casefold().startswith(OWN_FOLDERS) or any(
            part.casefold() in ("tests", "test") for part in rel.split("/")[:-1]):
        return 0, ""
    if not SIZE_CHECK.is_file():
        return 0, note(f"{SIZE_CHECK} not found, path not checked")
    return (0, "") if load_kind()(rel) == "test" else (2, BLOCKED.format(rel))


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
