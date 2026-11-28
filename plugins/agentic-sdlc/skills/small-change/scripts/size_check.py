"""Measures the work tree's change against small-change's size limits."""

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

NAME = "size_check.py"
DEFAULT_FILES, DEFAULT_LINES = 3, 100
PATTERN = re.compile(r"Small change limit:\s*(\d+) code files?,\s*(\d+) lines")
BASELINE = "agentic-sdlc-small-change.json"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
DEPENDENCY = ("requirements*.txt", "pyproject.toml", "setup.py", "setup.cfg", "package.json",
              "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Pipfile",
              "Pipfile.lock", "uv.lock", "Cargo.toml", "Cargo.lock", "go.mod", "go.sum",
              "Gemfile", "Gemfile.lock")
BUILD = (".gitlab-ci.yml", "Jenkinsfile", "Dockerfile", "azure-pipelines.yml")


class Failure(Exception):
    pass


def git(top, *args) -> bytes:
    proc = subprocess.run(["git", *(["-C", str(top)] if top else []), *args],
                          capture_output=True, check=False)
    if proc.returncode:
        detail = proc.stderr.decode("utf-8", errors="replace").strip().splitlines()
        raise Failure(f"git {args[0]} failed" + (f": {detail[0]}" if detail else ""))
    return proc.stdout


def work_tree() -> Path:
    try:
        proc = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True,
                              check=False)
    except OSError as exc:
        raise Failure(f"git not found ({exc})") from exc
    if proc.returncode:
        raise Failure(f"not a git work tree: {Path.cwd()}")
    return Path(proc.stdout.decode("utf-8").strip())


def count_lines(path: Path) -> int:
    data = path.read_bytes()
    if b"\0" in data:
        return 0  # a binary file has no lines to review, so it adds only to the file count
    return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)


def changes(top: Path) -> tuple[dict, set]:
    """Return {path: [added, removed, new]} and the set of deleted paths."""
    has_head = subprocess.run(["git", "-C", str(top), "rev-parse", "--verify", "-q", "HEAD"],
                              capture_output=True, check=False).returncode == 0
    base = "HEAD" if has_head else EMPTY_TREE
    found = {}
    for entry in git(top, "diff", base, "--numstat", "--no-renames", "-z").split(b"\0"):
        if entry.strip():
            added, removed, path = entry.decode("utf-8", errors="replace").split("\t", 2)
            found[path] = [int(added) if added.isdigit() else 0,
                           int(removed) if removed.isdigit() else 0, False]
    status = git(top, "diff", base, "--name-status", "--no-renames", "-z").split(b"\0")
    deleted = {status[i + 1].decode("utf-8", errors="replace")
               for i in range(0, len(status) - 1, 2) if status[i] == b"D"}
    for raw in git(top, "ls-files", "-z", "--others", "--exclude-standard").split(b"\0"):
        if raw:
            path = raw.decode("utf-8", errors="replace")
            found[path] = [count_lines(top / path), 0, True]
    return found, deleted


def kind(path: str) -> str:
    p = PurePosixPath(path)
    if p.name.lower().endswith(".md") or path.startswith("docs/"):
        return "doc"
    if (any(part in ("tests", "test") for part in p.parts[:-1]) or p.name.startswith("test_")
            or any(fnmatch.fnmatch(p.name, g) for g in ("*_test.*", "*.test.*", "*.spec.*"))):
        return "test"
    return "code"


def too_big(path: str, deleted: set) -> str:
    p = PurePosixPath(path)
    if path in deleted:
        return f"deleted: {path}"
    if any(fnmatch.fnmatch(p.name, g) for g in DEPENDENCY):
        return f"dependency file: {path}"
    if path.startswith(".github/workflows/") or p.name in BUILD:
        return f"CI or build config: {path}"
    if "migrations" in p.parts[:-1]:
        return f"migration: {path}"
    return ""


def limits(top: Path, out: list) -> tuple[int, int, str]:
    agents = top / "AGENTS.md"
    if agents.is_file():
        for line in agents.read_text(encoding="utf-8", errors="replace").splitlines():
            if "Small change limit:" not in line:
                continue
            match = PATTERN.search(line)
            if match:
                return int(match.group(1)), int(match.group(2)), "AGENTS.md"
            out.append(f"AGENTS.md: the 'Small change limit:' line does not match "
                       f"{PATTERN.pattern}; using the defaults")
            break
    return DEFAULT_FILES, DEFAULT_LINES, "default"


def baseline_path(top: Path) -> Path:
    return Path(git(top, "rev-parse", "--absolute-git-dir").decode("utf-8").strip()) / BASELINE


def subtract(found: dict, deleted: set, saved: dict) -> None:
    for path, (old_added, old_removed) in saved.items():
        if path not in found:
            continue
        added = max(0, found[path][0] - old_added)
        removed = max(0, found[path][1] - old_removed)
        if added or removed:
            found[path][:2] = [added, removed]
        else:
            del found[path]
            deleted.discard(path)


def report(top: Path) -> int:
    out = []
    max_files, max_lines, source = limits(top, out)
    out.insert(0, f"Limits: {max_files} code files, {max_lines} lines ({source})")
    found, deleted = changes(top)
    saved_at = baseline_path(top)
    if saved_at.is_file():
        try:
            saved = json.loads(saved_at.read_text(encoding="utf-8"))["files"]
            subtract(found, deleted, saved)
            out.append(f"Baseline: subtracted (.git/{BASELINE}, {len(saved)} files)")
        except (OSError, ValueError, KeyError, TypeError):
            out.append(f"Baseline: .git/{BASELINE} unreadable, ignored")
    code = sorted(p for p in found if kind(p) == "code")
    other = sorted(p for p in found if kind(p) != "code")
    total = sum(found[p][0] + found[p][1] for p in found if kind(p) != "doc")
    out.append(f"Code files: {len(code)} of {max_files}")
    out += [f"  {p} +{found[p][0]} -{found[p][1]}" + (" (new)" if found[p][2] else "")
            for p in code]
    if other:
        out.append("Other files:")
        for p in other:
            if kind(p) == "doc":
                out.append(f"  {p} (doc, not counted)")
            else:
                out.append(f"  {p} +{found[p][0]} -{found[p][1]} (test"
                           + (", new)" if found[p][2] else ")"))
    out.append(f"Lines: {total} of {max_lines}")
    reasons = []
    if len(code) > max_files:
        reasons.append(f"{len(code)} code files (limit {max_files})")
    if total > max_lines:
        reasons.append(f"{total} lines (limit {max_lines})")
    for path in sorted(set(found) | deleted):
        why = too_big(path, deleted)
        if why:
            out.append(f"Always too big: {why}")
            reasons.append(why)
    out.append("Verdict: " + ("over: " + "; ".join(reasons) if reasons else "within the limits"))
    print("\n".join(out))
    return 1 if reasons else 0


def save_baseline(top: Path) -> int:
    found, _ = changes(top)
    data = {"files": {path: values[:2] for path, values in found.items()}}
    baseline_path(top).write_text(json.dumps(data), encoding="utf-8")
    print(f"Baseline saved: {len(found)} file{'' if len(found) == 1 else 's'} already changed "
          "will not count")
    return 0


def clear_baseline(top: Path) -> int:
    path = baseline_path(top)
    if path.is_file():
        path.unlink()
        print("Baseline cleared")
    else:
        print("No baseline to clear")
    return 0


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
    parser = argparse.ArgumentParser(prog=NAME, description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--save-baseline", action="store_true",
                       help="record the changes already in the tree so they do not count")
    group.add_argument("--clear-baseline", action="store_true", help="forget that record")
    args = parser.parse_args(argv)
    try:
        top = work_tree()
        if args.save_baseline:
            return save_baseline(top)
        if args.clear_baseline:
            return clear_baseline(top)
        return report(top)
    except Exception as exc:  # 1 means "over the limits", so every failure is 2
        sys.stderr.write(f"{NAME}: {exc}\n")
        return 2


if __name__ == "__main__":
    sys.exit(main())
