"""AGENTS.md "Skill and hook scripts use only the Python standard library"."""

import ast
import sys

from conftest import PLUGIN_ROOT


def imports(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.module.split(".")[0]


def test_plugin_scripts_are_found():
    names = {p.name for p in PLUGIN_ROOT.rglob("*.py")}
    assert {"audit.py", "triage.py", "formats.py", "commit_rules.py"} <= names


def test_plugin_scripts_import_only_stdlib_or_siblings():
    problems = []
    for path in sorted(PLUGIN_ROOT.rglob("*.py")):
        siblings = {p.stem for p in path.parent.glob("*.py")}
        allowed = set(sys.stdlib_module_names) | siblings | {"__future__"}
        problems += [f"{path.relative_to(PLUGIN_ROOT).as_posix()}: {name}"
                     for name in sorted(set(imports(path))) if name not in allowed]
    assert not problems, "non-stdlib imports: " + ", ".join(problems)
