"""Snapshot a repo's work tree before docs-updater runs, then name every path it changed."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ALLOWED_PREFIXES = ("docs/flows/",)
ALLOWED_FILES = ("docs/architecture.md", "docs/README.md", "docs/INDEX.md")
USAGE = "usage: snapshot.py save | compare   (run from the repo root)"


def repo_root() -> Path:
    done = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True,
                          text=True)
    if done.returncode != 0:
        raise RuntimeError("not inside a git work tree")
    return Path(done.stdout.strip())


def state(root: Path) -> dict[str, str]:
    """Map every tracked or untracked, non-ignored path to a hash of its bytes."""
    done = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others",
                           "--exclude-standard"], capture_output=True, check=True)
    paths = sorted({p for p in done.stdout.decode("utf-8", "replace").split("\0") if p})
    out = {}
    for rel in paths:
        path = root / rel
        out[rel] = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "absent"
    return out


def snapshot_file(root: Path) -> Path:
    key = hashlib.sha256(str(root.resolve()).encode("utf-8")).hexdigest()[:16]
    return Path(tempfile.gettempdir()) / f"agentic-sdlc-snapshot-{key}.json"


def allowed(rel: str) -> bool:
    return rel.startswith(ALLOWED_PREFIXES) or rel in ALLOWED_FILES


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in ("save", "compare"):
        print(USAGE, file=sys.stderr)
        return 2
    try:
        root = repo_root()
        saved = snapshot_file(root)
        now = state(root)
        if argv[1] == "save":
            saved.write_text(json.dumps(now), encoding="utf-8")
            print(f"saved: {len(now)} paths")
            return 0
        if not saved.is_file():
            print("no snapshot saved for this repo; run: snapshot.py save", file=sys.stderr)
            return 2
        before = json.loads(saved.read_text(encoding="utf-8"))
        saved.unlink()
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"snapshot.py: {exc}", file=sys.stderr)
        return 2
    changed = sorted(p for p in set(before) | set(now)
                     if before.get(p, "absent") != now.get(p, "absent"))
    outside = [p for p in changed if not allowed(p)]
    print("changed docs: " + (", ".join(p for p in changed if allowed(p)) or "none"))
    if outside:
        print("changed OUTSIDE the docs the docs-updater may edit: " + ", ".join(outside))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
