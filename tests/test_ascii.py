"""AGENTS.md "Plain ASCII in code": every code and config file in the repo is pure ASCII."""

from conftest import ROOT

CODE_SUFFIXES = {".py", ".json", ".toml", ".yml", ".yaml", ".txt", ".cfg", ".ini"}
SKIP_DIRS = {".git", ".venv", ".idea", ".pytest_cache", ".ruff_cache", "__pycache__"}


def code_files():
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT)
        if path.is_file() and path.suffix in CODE_SUFFIXES and not SKIP_DIRS & set(rel.parts):
            yield rel


def test_code_files_are_found():
    found = {p.as_posix() for p in code_files()}
    assert {"tests/test_ascii.py", ".claude/settings.json", ".github/workflows/ci.yml"} <= found


def test_code_files_are_ascii():
    problems = []
    for rel in code_files():
        for number, line in enumerate((ROOT / rel).read_bytes().splitlines(), 1):
            if any(byte > 127 for byte in line):
                problems.append(f"{rel.as_posix()}:{number}")
    assert not problems, "non-ASCII bytes (write them as \\u escapes): " + ", ".join(problems)
