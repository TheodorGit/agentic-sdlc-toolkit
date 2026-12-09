"""Gate 1 hook: records the person's plan approval and holds repo writes until it exists."""

import hashlib
import json
import os
import posixpath
import re
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

NAME = "plan_approval.py"
TOOLS = ("Write", "Edit", "NotebookEdit")
COMMANDS = ("agentic-sdlc:build-change", "build-change")
PLAN_CHECK = (Path(__file__).resolve().parent.parent / "skills" / "plan-change" / "scripts"
              / "plan_check.py")
PLANS = "docs/plans/"
STORE = "agentic-sdlc-plan-approvals"
SESSION = re.compile(r"^[A-Za-z0-9_-]+$")
ABSOLUTE = re.compile(r"^(/|[A-Za-z]:/)")
TIMEOUT = 20
MAX_LINES = 40
TYPE_IT = "type /agentic-sdlc:build-change <plan path> as its own message"
USAGE = f"not approved: {TYPE_IT}, with exactly one plan path"
NOT_A_PLAN = "not approved: {} is not a file under docs/plans/ of this repo"
CHECK_FAILED = "not approved: plan_check.py found problems in {}; fix the plan, then " + TYPE_IT
APPROVED = (NAME + ": approved {} for this session; files outside docs/plans/ may be written "
            "until the plan changes")
NO_APPROVAL = ("no plan approved in this session: finish the plan (/agentic-sdlc:plan-change or "
               "/agentic-sdlc:small-change) and ask the person to " + TYPE_IT
               + ". Do not work around this")
GONE = "the approved plan {} is gone: ask the person to " + TYPE_IT + " for the plan to build"
CHANGED = ("{0} changed after it was approved: show the change at Gate 1 and ask the person to "
           "type /agentic-sdlc:build-change {0} again, as its own message")
OWN_FOLDER = "the plan approvals folder is written only by plan_approval.py; {} is in it"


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


def resolve(path: str, root: str) -> str:
    target = norm(path)
    return target if ABSOLUTE.match(target) else norm(norm(root) + "/" + target)


def store() -> Path:
    return Path(tempfile.gettempdir()) / STORE


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def context(event: dict) -> tuple[str | None, str | None, str]:
    """Return the repo root and the session id, or a note on why the event is not checked."""
    root = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd")
    if not isinstance(root, str) or not root:
        return None, None, note("no CLAUDE_PROJECT_DIR or cwd, not checked")
    session = event.get("session_id")
    if not isinstance(session, str) or not SESSION.match(session):
        return None, None, note("no usable session_id, not checked")
    return root, session, ""


def plan_check(root: str, rel: str) -> tuple[int, str]:
    try:
        proc = subprocess.run([sys.executable, str(PLAN_CHECK), rel], cwd=root,
                              capture_output=True, timeout=TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return 2, f"not approved: plan_check.py timed out after {TIMEOUT}s; {TYPE_IT} again"
    except OSError as exc:
        return 2, f"not approved: could not run plan_check.py ({exc})"
    if proc.returncode == 0:
        return 0, ""
    out = proc.stdout.decode("utf-8", errors="replace") + proc.stderr.decode(
        "utf-8", errors="replace")
    lines = [line for line in out.splitlines() if line.strip()]
    message = [CHECK_FAILED.format(rel), *lines[:MAX_LINES]]
    if len(lines) > MAX_LINES:
        message.append(f"... {len(lines) - MAX_LINES} more")
    return 2, "\n".join(message)


def approve(event: dict) -> tuple[int, str, str]:
    """UserPromptExpansion: return the exit code, stdout and stderr."""
    if event.get("command_name") not in COMMANDS:
        return 0, "", ""
    root, session, why = context(event)
    if root is None:
        return 0, "", why
    args = event.get("command_args")
    words = [w.strip("`'\"") for w in (args if isinstance(args, str) else "").split()]
    words = [w for w in words if w]
    if len(words) != 1:
        return 2, "", USAGE
    rel = under(resolve(words[0], root), forms(root))
    if rel is None or not rel.casefold().startswith(PLANS) or not (Path(root) / rel).is_file():
        return 2, "", NOT_A_PLAN.format(words[0])
    code, message = plan_check(root, rel)
    if code:
        return code, "", message
    record = {"plan": rel, "sha256": digest(Path(root) / rel),
              "approved_at": datetime.now(UTC).isoformat(timespec="seconds")}
    folder = store()
    folder.mkdir(parents=True, exist_ok=True)
    partial = folder / f"{session}.json.tmp"
    partial.write_text(json.dumps(record), encoding="utf-8")
    os.replace(partial, folder / f"{session}.json")
    return 0, APPROVED.format(rel), ""


def gate(event: dict) -> tuple[int, str]:
    """PreToolUse: return the exit code and the stderr message."""
    if event.get("tool_name") not in TOOLS:
        return 0, ""
    tool_input = event.get("tool_input")
    if not isinstance(tool_input, dict):
        return 0, note("tool_input is not an object, not checked")
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(path, str) or not path:
        return 0, note("no file path in tool_input, not checked")
    root, session, why = context(event)
    if root is None:
        return 0, why
    target = resolve(path, root)
    rel = under(target, forms(root))
    if rel is None:
        inside = under(target, forms(str(store())))
        return (2, OWN_FOLDER.format(path)) if inside is not None else (0, "")
    if rel.casefold().startswith(PLANS):
        return 0, ""
    try:
        record = json.loads((store() / f"{session}.json").read_text(encoding="utf-8"))
        plan = record["plan"]
        approved = record["sha256"]
    except (OSError, ValueError, KeyError, TypeError):
        return 2, NO_APPROVAL
    file = Path(root) / plan
    if not file.is_file():
        return 2, GONE.format(plan)
    if digest(file) != approved:
        return 2, CHANGED.format(plan)
    return 0, ""


def decide(event: dict) -> tuple[int, str, str]:
    """Return the exit code, stdout and stderr."""
    if event.get("hook_event_name") == "UserPromptExpansion":
        return approve(event)
    code, message = gate(event)
    return code, "", message


def main() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
        if not isinstance(event, dict):
            raise ValueError("hook input is not a JSON object")
        code, out, err = decide(event)
    except Exception as exc:  # a broken hook must never block work
        code, out, err = 0, "", note(f"skipped, {exc}")
    for stream, text in ((sys.stdout, out), (sys.stderr, err)):
        if text:
            stream.buffer.write((text + "\n").encode("utf-8", errors="replace"))
            stream.flush()
    return code


if __name__ == "__main__":
    sys.exit(main())
