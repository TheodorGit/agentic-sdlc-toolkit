"""Shared fixtures: a throwaway git repo builder and the audit module."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = ROOT / "plugins" / "agentic-sdlc"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look the module up while it loads
    spec.loader.exec_module(module)
    return module


audit = _load("audit", PLUGIN_ROOT / "skills" / "audit" / "scripts" / "audit.py")


class RepoBuilder:
    def __init__(self, root: Path):
        self.root = root
        subprocess.run(["git", "init", "-q", str(root)], check=True)

    def write(self, rel: str, content: str) -> "RepoBuilder":
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return self

    def json(self, rel: str, data) -> "RepoBuilder":
        return self.write(rel, json.dumps(data))

    def results(self) -> dict:
        return {r.id: r for r in audit.audit(self.root, run_validate=False)}


@pytest.fixture
def repo(tmp_path) -> RepoBuilder:
    return RepoBuilder(tmp_path)
