"""Checks the QA stub the local build-change and dev evals put first on PATH."""
import datetime
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
STUB = ROOT / "local-evals" / "_stubs" / "qa" / "fake_claude.py"
PLUGIN = str(ROOT / "plugins" / "agentic-sdlc")
QA = [
    "-p", "/agentic-sdlc:qa docs/plans/p.md", "--plugin-dir", PLUGIN,
    "--allowedTools", "Read", "Bash", "--disallowedTools", "AskUserQuestion",
]
TODAY = datetime.date.today().strftime("%Y%m%d")


def run(cwd, args):
    return subprocess.run(
        [sys.executable, str(STUB), *args], cwd=cwd, capture_output=True, text=True
    )


def make_repo(tmp_path, rounds):
    state = tmp_path / ".git" / "qa-stub"
    state.mkdir(parents=True)
    for name, text in rounds.items():
        (state / name).write_text(text, encoding="utf-8")
    return tmp_path


def calls(repo):
    log = repo / ".git" / "qa-stub" / "calls.log"
    return [json.loads(line) for line in log.read_text().splitlines()]


def test_writes_each_round_to_the_next_free_folder_and_repeats_the_last(tmp_path):
    repo = make_repo(tmp_path, {"round-1.md": "first\n", "round-2.md": "second\n"})
    (repo / "qa-results" / f"{TODAY}-1").mkdir(parents=True)

    for _ in range(3):
        assert run(repo, QA).returncode == 0

    assert (repo / "qa-results" / f"{TODAY}-2" / "qa.md").read_text() == "first\n"
    assert (repo / "qa-results" / f"{TODAY}-3" / "qa.md").read_text() == "second\n"
    assert (repo / "qa-results" / f"{TODAY}-4" / "qa.md").read_text() == "second\n"
    assert [c["wrote"] for c in calls(repo)] == [
        f"qa-results/{TODAY}-{k}/qa.md" for k in (2, 3, 4)
    ]
    assert all(c["argv"] == QA and c["problem"] is None for c in calls(repo))


def test_a_call_from_a_subfolder_writes_at_the_repo_root(tmp_path):
    repo = make_repo(tmp_path, {"round-1.md": "first\n"})
    (repo / "app").mkdir()

    assert run(repo / "app", QA).returncode == 0

    assert (repo / "qa-results" / f"{TODAY}-1" / "qa.md").exists()
    assert not (repo / "app" / ".git").exists()


def test_fail_round_prints_its_text_and_writes_no_report(tmp_path):
    repo = make_repo(tmp_path, {"round-1.fail": "WSL would not start\n"})

    result = run(repo, QA)

    assert result.returncode == 1
    assert "WSL would not start" in result.stderr
    assert not (repo / "qa-results").exists()
    assert calls(repo)[0]["wrote"] is None


def test_wrong_calls_are_logged_and_refused_without_using_a_round(tmp_path):
    repo = make_repo(tmp_path, {"round-1.md": "first\n", "round-2.md": "second\n"})
    empty_plugin = QA.copy()
    empty_plugin[3] = ""
    no_disallow = QA[:-2]

    refused = [run(repo, args) for args in (["--version"], empty_plugin, no_disallow)]
    qa = run(repo, QA)

    assert [r.returncode for r in refused] == [2, 2, 2]
    assert all("qa stub: unexpected call" in r.stderr for r in refused)
    assert qa.returncode == 0
    assert (repo / "qa-results" / f"{TODAY}-1" / "qa.md").read_text() == "first\n"
    assert [c["problem"] is None for c in calls(repo)] == [False, False, False, True]


def test_stub_records_the_tree_next_to_its_report(tmp_path):
    report = ("Plan: docs/plans/p.md\nVerdict: ready\n\n## Commands\n\n"
              "| Command | Exit |\n|---|---|\n| pytest | 0 |\n")
    repo = make_repo(tmp_path, {"round-1.md": report})
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / "app.py").write_text("x = 1", encoding="utf-8")

    assert run(repo, QA).returncode == 0

    script = ROOT / "plugins" / "agentic-sdlc" / "skills" / "commit" / "scripts" / "qa_fresh.py"
    fresh = subprocess.run([sys.executable, str(script)], cwd=repo, capture_output=True, text=True)
    assert fresh.returncode == 0 and fresh.stdout.strip() == f"fresh: qa-results/{TODAY}-1/qa.md"
