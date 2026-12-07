"""Skills and agents name the heading they point to, never a step, item or section number."""

import re

import pytest
from conftest import PLUGIN_ROOT

BY_NUMBER = re.compile(r"\b(steps?|items?|sections?) \d", re.IGNORECASE)
FILES = sorted([*(PLUGIN_ROOT / "agents").glob("*.md"), *(PLUGIN_ROOT / "skills").rglob("*.md")])


@pytest.mark.parametrize("line", ["as step 3 of the skill", "from steps 2, 5 and 7",
                                  "start QA again (item 1)", "the standard's Section 4"])
def test_the_pattern_catches_a_reference_by_number(line):
    assert BY_NUMBER.search(line)


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.relative_to(PLUGIN_ROOT).as_posix())
def test_no_reference_by_number(path):
    hits = [f"{n}: {line.strip()}" for n, line in
            enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if BY_NUMBER.search(line)]
    assert hits == []
