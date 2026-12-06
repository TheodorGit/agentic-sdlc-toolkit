"""Snapshot a repo's work tree before docs-updater runs, then name every path it changed.

The docs-updater may change the flow docs, the docs index and the stale-doc hit files that are
READMEs or root and docs/ markdown, never AGENTS.md or CLAUDE.md (review_scope.may_edit); any
other change is reported.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from review_scope import build_scope, may_edit, repo_root

ALLOWED_PREFIXES = ("docs/flows/",)
ALLOWED_FILES = ("docs/architecture.md", "docs/README.md", "docs/INDEX.md")
USAGE = "usage: snapshot.py save | compare   (run from the repo root)"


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


def allowed(rel: str, may_edit_paths: list[str]) -> bool:
    return rel.startswith(ALLOWED_PREFIXES) or rel in ALLOWED_FILES or rel in may_edit_paths


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in ("save", "compare"):
        print(USAGE, file=sys.stderr)
        return 2
    try:
        root = repo_root()
        saved = snapshot_file(root)
        now = state(root)
        if argv[1] == "save":
            hit_files = sorted({path for path, _, _ in build_scope(root).hits if may_edit(path)})
            saved.write_text(json.dumps({"files": now, "may_edit": hit_files}), encoding="utf-8")
            print(f"saved: {len(now)} paths")
            return 0
        if not saved.is_file():
            print("no snapshot saved for this repo; run: snapshot.py save", file=sys.stderr)
            return 2
        stored = json.loads(saved.read_text(encoding="utf-8"))
        before, may_edit_paths = stored["files"], stored["may_edit"]
        saved.unlink()
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"snapshot.py: {exc}", file=sys.stderr)
        return 2
    changed = sorted(p for p in set(before) | set(now)
                     if before.get(p, "absent") != now.get(p, "absent"))
    outside = [p for p in changed if not allowed(p, may_edit_paths)]
    print("changed docs: " + (", ".join(p for p in changed if allowed(p, may_edit_paths))
                              or "none"))
    if outside:
        print("changed OUTSIDE the docs the docs-updater may edit: " + ", ".join(outside))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
