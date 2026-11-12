Task: Fix test bugs found in T3
Command: .venv/Scripts/python.exe -m pytest -q tests/test_hooks.py
Exit code: 0
Output:
.................................................                        [100%]

(pyproject addopts already has -q, so -q -q hides the summary line. The same run
without the extra -q: `.venv/Scripts/python.exe -m pytest tests/test_hooks.py`)
.................................................                        [100%]
49 passed in 3.06s

.venv/Scripts/ruff.exe check .
All checks passed!
