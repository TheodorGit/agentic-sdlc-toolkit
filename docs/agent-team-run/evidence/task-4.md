Task: Run test_hooks.py and fix hook bugs
Command: .venv/Scripts/python.exe -m pytest -q tests/test_hooks.py
Exit code: 0
Output:
................................................                         [100%]
exit 0

Cross-check: `.venv/Scripts/python.exe -m pytest -q tests/test_hooks.py -rA` lists 48 PASSED lines and 0 FAILED/SKIPPED/ERROR lines
(both lint tests that need ruff ran, ruff found at .venv/Scripts/ruff.exe). All 48 tests passed on the first run, so no hook
changes were needed. The full `.venv/Scripts/python.exe -m pytest -q` run also exits 0.
