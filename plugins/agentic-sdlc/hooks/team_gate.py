"""TaskCompleted hook: a task completes only once its verification evidence is named in a file."""

import json
import os
import re
import sys
from pathlib import Path

NAME = "team_gate.py"
OPT_IN = "AGENTIC_SDLC_TEAM_GATE"
EVIDENCE_DIR = Path("docs") / "agent-team-run" / "evidence"
SAFE_ID = re.compile(r"[A-Za-z0-9_-]+")
FORMAT = "Task: <task subject>\nCommand: <command>\nExit code: 0\nOutput:\n<output lines>"


def _field(lines: list[str], name: str) -> str | None:
    prefix = name.lower() + ":"
    for line in lines:
        if line.strip().lower().startswith(prefix):
            return line.strip()[len(prefix):].strip()
    return None


def problems(text: str, subject: str) -> list[str]:
    """Return what is missing from an evidence file; empty means it passes."""
    lines = text.splitlines()
    found = []
    task = _field(lines, "Task")
    if task is None:
        found.append(f"no 'Task: {subject}' line")
    elif task != subject.strip():
        found.append(f"'Task:' line is '{task}', it must be exactly '{subject.strip()}'")
    if not _field(lines, "Command"):
        found.append("no 'Command:' line naming the verification command")
    if not any(re.fullmatch(r"exit code:\s*0", ln.strip(), re.IGNORECASE) for ln in lines):
        found.append("no 'Exit code: 0' line")
    starts = [i for i, ln in enumerate(lines) if ln.strip().lower().startswith("output:")]
    if not starts:
        found.append("no 'Output:' block")
    else:
        first = starts[0]
        inline = lines[first].strip()[len("output:"):].strip()
        if not inline and not any(ln.strip() for ln in lines[first + 1:]):
            found.append("the 'Output:' block is empty")
    return found


def decide(event: dict, env: dict) -> tuple[int, str]:
    """Return (exit code, stderr message) for one TaskCompleted event."""
    if env.get(OPT_IN) != "1":
        return 0, ""
    task_id = str(event.get("task_id", ""))
    subject = str(event.get("task_subject", ""))
    if not SAFE_ID.fullmatch(task_id):
        return 2, (f"Task id {task_id!r} cannot be used in an evidence file name. Only letters, "
                   "digits, '-' and '_' are allowed. Ask the lead to recreate the task.")
    project = Path(env.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".")
    rel = EVIDENCE_DIR / f"task-{task_id}.md"
    path = project / rel
    if not path.is_file():
        return 2, (f"Task {task_id} ('{subject}') has no verification evidence. Run the check "
                   f"that proves it, then write {rel.as_posix()} as:\n{FORMAT}")
    found = problems(path.read_text(encoding="utf-8", errors="replace"), subject)
    if found:
        return 2, f"Evidence file {rel.as_posix()} is incomplete: " + "; ".join(found) + "."
    return 0, ""


def main() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
        if not isinstance(event, dict):
            raise ValueError("hook input is not a JSON object")
        code, message = decide(event, dict(os.environ))
    except Exception as exc:  # a broken gate must not wedge the session
        print(f"{NAME}: skipped, {exc}", file=sys.stderr)
        return 0
    if message:
        sys.stderr.buffer.write(message.encode("utf-8") + b"\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
