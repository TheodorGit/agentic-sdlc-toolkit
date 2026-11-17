"""Git commit-msg check: a staged file that a flow doc lists needs that flow doc staged too."""

from __future__ import annotations

import fnmatch
import re
import subprocess
import sys
from pathlib import Path

NAME = "docs_check.py"
FLOWS = "docs/flows"
IN_PROGRESS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")
TRAILER = re.compile(r"^Docs-checked:[ \t]*\S", re.M)
BULLET = re.compile(r"^\s*[-*]\s+(.*)$")
ENTRY = re.compile(r"`([^`]+)`")


def parse_files(text: str) -> list[str]:
    """Return the backticked entries of a flow doc's '## Files' section, in order."""
    entries, inside = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower() == "files"
            continue
        if inside:
            bullet = BULLET.match(line)
            if bullet:
                entries += [e.strip().replace("\\", "/") for e in ENTRY.findall(bullet.group(1))]
    return [e for e in entries if e]


def covers(entry: str, path: str) -> bool:
    if entry.endswith("/"):
        return path.startswith(entry)
    if any(ch in entry for ch in "*?["):
        return fnmatch.fnmatchcase(path, entry)
    return path == entry


def _git(*args: str) -> str:
    done = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    if done.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {done.stderr.strip()[:200]}")
    return done.stdout


def staged_paths() -> list[str]:
    fields = _git("diff", "--cached", "--name-status", "-M", "-z").split("\0")
    paths, i = [], 0
    while i < len(fields) and fields[i]:
        status = fields[i]
        count = 2 if status[0] in "RC" else 1
        paths += fields[i + 1:i + 1 + count]
        i += 1 + count
    return paths


def load_flow_docs(root: Path) -> dict[str, list[str]]:
    docs = {}
    for path in sorted((root / FLOWS).glob("*.md")):
        rel = path.relative_to(root).as_posix()
        try:
            entries = parse_files(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as exc:
            print(f"{NAME}: skipped {rel}: {exc.__class__.__name__}", file=sys.stderr)
            continue
        if not entries:
            print(f"{NAME}: skipped {rel}: no entries in a '## Files' section", file=sys.stderr)
            continue
        docs[rel] = entries
    return docs


def check(message_file: str) -> int:
    root = Path(_git("rev-parse", "--show-toplevel").strip())
    if not (root / FLOWS).is_dir():
        return 0
    git_dir = Path(_git("rev-parse", "--git-dir").strip())
    if not git_dir.is_absolute():
        git_dir = Path.cwd() / git_dir
    if any((git_dir / name).exists() for name in IN_PROGRESS):
        return 0
    message = Path(message_file).read_text(encoding="utf-8", errors="replace")
    kept = "\n".join(line for line in message.splitlines() if not line.startswith("#"))
    if TRAILER.search(kept):
        return 0
    docs = load_flow_docs(root)
    staged = staged_paths()
    staged_set = set(staged)
    missing = []
    for path in staged:
        if path.startswith("docs/"):
            continue
        listing = [doc for doc, entries in docs.items() if any(covers(e, path) for e in entries)]
        if listing and not staged_set.intersection(listing):
            missing.append(f"  {path} -> {', '.join(listing)}")
    if not missing:
        return 0
    print("docs check: these staged files are listed in flow docs that are not staged:",
          *sorted(set(missing)),
          "Fix: update the flow doc and stage it, or add a line to the commit message:",
          "  Docs-checked: <why the flow docs need no change>", sep="\n", file=sys.stderr)
    return 1


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(f"{NAME}: no commit message file given; skipped", file=sys.stderr)
        return 0
    try:
        return check(argv[1])
    except Exception as exc:  # fail open: a broken check must never stop every commit
        print(f"{NAME}: {exc.__class__.__name__}: {str(exc)[:200]}; skipped", file=sys.stderr)
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
