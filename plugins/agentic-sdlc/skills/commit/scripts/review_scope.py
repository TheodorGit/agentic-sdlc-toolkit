"""Build what the commit reviewers read: authored files in full, copies listed, stale-doc hits."""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

LOCKFILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Pipfile.lock",
             "uv.lock", "Cargo.lock", "go.sum", "composer.lock", "Gemfile.lock"}
DOC_SUFFIXES = (".md", ".mdx", ".rst")
INTENT_DOCS = ("docs/plans/", "docs/spec/", "docs/design-brief.md")
RULES_FILES = {"AGENTS.md", "CLAUDE.md"}
BINARY_PROBE_BYTES = 8000
LIST_ONLY_ATTRIBUTE = "review-scope"
NOT_WORD = r"(?![A-Za-z0-9_-])"
COMPONENT_PATHS = {
    "skill": re.compile(r"(?:^|/)skills/([^/]+)/SKILL\.md$"),
    "agent": re.compile(r"(?:^|/)agents/([^/]+)\.md$"),
    "command": re.compile(r"(?:^|/)commands/([^/]+)\.md$"),
    "hook": re.compile(r"(?:^|/)hooks/([^/]+)\.[^/.]+$"),
}


class Change(NamedTuple):
    status: str
    old: str | None
    path: str


@dataclass
class Scope:
    read_in_full: list[str] = field(default_factory=list)
    list_only: dict[str, str] = field(default_factory=dict)
    hits: list[tuple[str, int, str]] = field(default_factory=list)
    diff_sections: list[str] = field(default_factory=list)


def git(root: Path, *args: str) -> bytes:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if done.returncode != 0:
        reason = done.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"git {args[0]} failed: {reason}")
    return done.stdout


def split_z(data: bytes) -> list[str]:
    return [p for p in data.decode("utf-8", "replace").split("\0") if p]


def repo_root() -> Path:
    done = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError("not inside a git work tree")
    return Path(done.stdout.strip())


def has_commit(root: Path) -> bool:
    done = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "-q", "HEAD"],
                          capture_output=True)
    return done.returncode == 0


def name_status(root: Path) -> list[Change]:
    tokens = split_z(git(root, "diff", "HEAD", "-M", "--name-status", "-z"))
    out, i = [], 0
    while i < len(tokens):
        status = tokens[i]
        if status[0] in "RC":
            out.append(Change(status, tokens[i + 1], tokens[i + 2]))
            i += 3
        else:
            out.append(Change(status, None, tokens[i + 1]))
            i += 2
    return out


def stdin_path(path: str) -> str:
    """A path as one line for --stdin-paths, which C-unquotes any line that starts with a quote."""
    if not path.startswith('"') and "\n" not in path:
        return path
    return '"' + path.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def blob_ids(root: Path, paths: list[str]) -> dict[str, str]:
    """Object id of each work-tree file, as git would store it."""
    if not paths:
        return {}
    done = subprocess.run(["git", "-C", str(root), "hash-object", "--stdin-paths"],
                          input="\n".join(map(stdin_path, paths)).encode("utf-8"),
                          capture_output=True)
    if done.returncode != 0:
        raise RuntimeError("git hash-object failed: " + done.stderr.decode("utf-8", "replace"))
    return dict(zip(paths, done.stdout.decode("ascii").split(), strict=True))


def head_blobs(root: Path) -> dict[str, str]:
    """Object id -> first path (sorted) of every file at HEAD."""
    out: dict[str, str] = {}
    for entry in sorted(git(root, "ls-tree", "-r", "-z", "HEAD").decode("utf-8", "replace")
                        .split("\0"), key=lambda e: e.partition("\t")[2]):
        meta, _, path = entry.partition("\t")
        if path:
            out.setdefault(meta.split()[2], path)
    return out


def marked_list_only(root: Path, paths: list[str]) -> set[str]:
    """Paths the repo's .gitattributes mark review-scope=list-only."""
    if not paths:
        return set()
    done = subprocess.run(["git", "-C", str(root), "check-attr", "-z", "--stdin",
                           LIST_ONLY_ATTRIBUTE],
                          input="\0".join(paths).encode("utf-8"), capture_output=True)
    if done.returncode != 0:
        raise RuntimeError("git check-attr failed: " + done.stderr.decode("utf-8", "replace"))
    fields = split_z(done.stdout)
    return {fields[i] for i in range(0, len(fields), 3) if fields[i + 2] == "list-only"}


def own_reason(root: Path, path: str) -> str | None:
    if Path(path).name in LOCKFILES:
        return "lockfile"
    with open(root / path, "rb") as handle:
        if b"\0" in handle.read(BINARY_PROBE_BYTES):
            return "binary"
    return None


def suffixes(path: str) -> list[str]:
    parts = path.split("/")
    return ["/".join(parts[i:]) for i in range(len(parts) - 1, -1, -1)]


def component_name(kind: str, path: str) -> str | None:
    """The component's name when the path is one of that kind (a README and hooks.json are not)."""
    if re.search(r"(?:^|/)(?:README\.md|hooks/hooks\.json)$", path):
        return None
    match = COMPONENT_PATHS[kind].search(path)
    return match.group(1) if match else None


def stale_patterns(removed: list[str], existing: list[str]) -> list[re.Pattern]:
    """Regexes for the removed paths and components that nothing at the same name replaces."""
    existing_suffixes = {s for path in existing for s in suffixes(path)}
    existing_components = {kind: {n for p in existing if (n := component_name(kind, p))}
                           for kind in COMPONENT_PATHS}
    patterns = []
    for path in removed:
        unshared = next((s for s in suffixes(path) if s not in existing_suffixes), None)
        if unshared:
            patterns.append(re.compile(rf"(?<![A-Za-z0-9_-]){re.escape(unshared)}{NOT_WORD}"))
        for kind in COMPONENT_PATHS:
            found = component_name(kind, path)
            if found and found not in existing_components[kind]:
                name = re.escape(found)
                patterns.append(re.compile(rf"[/:]{name}{NOT_WORD}|`{name}`"))
    return patterns


def stale_doc_hits(root: Path, removed: list[str], existing: list[str],
                   list_only: dict[str, str]) -> list[tuple[str, int, str]]:
    patterns = stale_patterns(removed, existing)
    if not patterns:
        return []
    hits = []
    for path in existing:
        if (not path.lower().endswith(DOC_SUFFIXES) or path in list_only
                or path.startswith(INTENT_DOCS)):
            continue
        text = (root / path).read_text(encoding="utf-8", errors="replace")
        # split on \n only: splitlines() also breaks on U+2028 and others, shifting line numbers
        for number, line in enumerate(text.split("\n"), 1):
            if any(rx.search(line) for rx in patterns):
                hits.append((path, number, line.rstrip()))
    return hits


def may_edit(path: str) -> bool:
    """Hit files the docs-updater may fix: a README anywhere, or a .md at the root or in docs/,
    never an AGENTS.md or CLAUDE.md (rules files)."""
    if Path(path).name in RULES_FILES:
        return False
    if Path(path).name == "README.md":
        return True
    return path.endswith(".md") and ("/" not in path or path.startswith("docs/"))


def build_scope(root: Path) -> Scope:
    committed = has_commit(root)
    changes = name_status(root) if committed else []
    existing = sorted(p for p in split_z(git(root, "ls-files", "-z", "--cached", "--others",
                                             "--exclude-standard")) if (root / p).is_file())
    if committed:
        untracked = set(split_z(git(root, "ls-files", "-z", "--others", "--exclude-standard")))
        added = {c.path for c in changes if c.status == "A"}
        new = sorted(p for p in untracked | added if (root / p).is_file())
    else:
        new = existing
    scope = Scope()
    modified = [c.path for c in changes if c.status[0] not in "AD" and (root / c.path).is_file()]
    marked = marked_list_only(root, new + modified)
    for path in new + modified:
        reason = "marked review-scope=list-only" if path in marked else own_reason(root, path)
        if reason:
            scope.list_only[path] = reason
    candidates = [p for p in new if p not in scope.list_only]
    ids = blob_ids(root, candidates)
    at_head = head_blobs(root) if committed else {}
    first_seen: dict[str, str] = {}
    for path in candidates:
        if ids[path] in at_head:
            scope.list_only[path] = f"copy of {at_head[ids[path]]} at HEAD"
        elif ids[path] in first_seen:
            scope.list_only[path] = f"copy of {first_seen[ids[path]]}"
        else:
            first_seen[ids[path]] = path
            scope.read_in_full.append(path)
    if changes:
        patch = git(root, "diff", "HEAD", "-M", "--irreversible-delete", "--no-color",
                    "--no-ext-diff", "--submodule=short").decode("utf-8", "replace")
        sections = [s for s in re.split(r"(?m)^(?=diff --git )", patch) if s]
        # git prints a type change (file to symlink or back) as a deletion plus an addition
        counts = [2 if c.status == "T" else 1 for c in changes]
        if len(sections) != sum(counts):
            raise RuntimeError(f"git diff gave {len(sections)} file sections for "
                               f"{len(changes)} changed paths; cannot match them")
        start = 0
        for change, count in zip(changes, counts, strict=True):
            if change.status != "A" and change.path not in scope.list_only:
                scope.diff_sections.append("".join(sections[start:start + count]))
            start += count
    removed = [c.path for c in changes if c.status == "D"] + \
              [c.old for c in changes if c.status[0] == "R"]
    scope.hits = stale_doc_hits(root, removed, existing, scope.list_only)
    return scope


def render(scope: Scope) -> str:
    listed = [f"{path} - {reason}" for path, reason in sorted(scope.list_only.items())]
    hits = [f"{path}:{number}: {text}" for path, number, text in scope.hits]
    return "\n".join([
        f"review scope: {len(scope.read_in_full)} read in full, {len(listed)} list only, "
        f"{len(scope.diff_sections)} in diff, {len(hits)} stale-doc hits",
        "", "## Read in full", *(scope.read_in_full or ["none"]),
        "", "## List only (do not open)", *(listed or ["none"]),
        "", "## Stale-doc hits", *(hits or ["none"]),
        "", "## Diff", "".join(scope.diff_sections).rstrip("\n") or "none", ""])


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
    try:
        print(render(build_scope(repo_root())), end="")
    except (RuntimeError, OSError) as exc:
        print(f"review_scope.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
