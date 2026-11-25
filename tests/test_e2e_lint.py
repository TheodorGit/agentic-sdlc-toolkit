"""The e2e-suite skill's e2e_lint.py: each pattern, clean files, bad input."""

import re
import subprocess
import sys

from conftest import PLUGIN_ROOT, ROOT

SCRIPT = PLUGIN_ROOT / "skills/e2e-suite/scripts/e2e_lint.py"
FIXTURES = ROOT / "tests/fixtures/e2e"


def run(*paths):
    proc = subprocess.run([sys.executable, str(SCRIPT), *map(str, paths)],
                          capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def hits(out):
    """{(line, id)} for findings and {(line, 'hint')} for hints."""
    found = set()
    for line in out.splitlines():
        m = re.search(r":(\d+): (hint )?(E2E-\d+)", line)
        if m:
            found.add((int(m.group(1)), "hint" if m.group(2) else m.group(3)))
    return found


def test_clean_files_pass():
    for name in ("clean.spec.ts", "test_clean.py"):
        code, out, _ = run(FIXTURES / name)
        assert code == 0, out
        assert out.strip().endswith("0 finding(s), 0 hint(s) in 1 file(s)")


def test_typescript_patterns():
    code, out, _ = run(FIXTURES / "dirty.spec.ts")
    assert code == 1
    assert hits(out) == {(4, "E2E-3"), (5, "E2E-1"), (6, "E2E-1"), (7, "E2E-3"), (8, "E2E-8"),
                         (9, "E2E-2"), (10, "E2E-10"), (11, "E2E-9"), (12, "hint")}


def test_python_patterns():
    code, out, _ = run(FIXTURES / "test_dirty.py")
    assert code == 1
    assert hits(out) == {(7, "E2E-3"), (8, "E2E-1"), (9, "E2E-3"), (10, "E2E-3"),
                         (11, "E2E-8"), (12, "E2E-2"), (13, "E2E-9"), (15, "hint")}


def test_folder_finds_only_test_files(tmp_path):
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules/x.spec.ts").write_text("await page.waitForTimeout(1)\n")
    (tmp_path / "helpers.py").write_text("import time\ntime.sleep(1)\n")
    (tmp_path / "test_ok.py").write_text("def test_ok(page):\n    page.goto('/')\n")
    code, out, _ = run(tmp_path)
    assert code == 0 and "in 1 file(s)" in out


def test_hints_alone_exit_zero(tmp_path):
    (tmp_path / "a.spec.ts").write_text("await page.locator('.card').click();\n")
    code, out, _ = run(tmp_path / "a.spec.ts")
    assert code == 0 and hits(out) == {(1, "hint")}


def test_bad_input_exits_2(tmp_path):
    assert run(tmp_path / "missing.spec.ts")[0] == 2
    assert run(tmp_path)[0] == 2  # a folder with no test files
