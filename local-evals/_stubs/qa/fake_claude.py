"""Stands in for `claude -p "/agentic-sdlc:qa <plan>"` in local evals: writes a canned QA report."""
import datetime
import json
import pathlib
import subprocess
import sys


def repo_root():
    here = pathlib.Path.cwd()
    for folder in (here, *here.parents):
        if (folder / ".git").is_dir():
            return folder
    return None


def problem(argv):
    """Why this is not the QA call build-change makes, or None."""
    if "-p" not in argv:
        return "no -p"
    prompt = argv[argv.index("-p") + 1] if argv.index("-p") + 1 < len(argv) else ""
    if not prompt.startswith("/agentic-sdlc:qa "):
        return "the -p prompt is not /agentic-sdlc:qa <plan path>"
    if "--plugin-dir" not in argv or argv.index("--plugin-dir") + 1 >= len(argv):
        return "no --plugin-dir"
    plugin = pathlib.Path(argv[argv.index("--plugin-dir") + 1])
    if not (plugin / "skills" / "qa" / "SKILL.md").is_file():
        return f"--plugin-dir {plugin} holds no skills/qa/SKILL.md"
    if "--disallowedTools" not in argv or "AskUserQuestion" not in argv:
        return "AskUserQuestion is not disallowed"
    return None


def main(argv):
    root = repo_root()
    if root is None:
        print("qa stub: not inside a git repo", file=sys.stderr)
        return 2
    state = root / ".git" / "qa-stub"
    state.mkdir(exist_ok=True)
    log = state / "calls.log"
    entry = {"argv": argv, "cwd": str(pathlib.Path.cwd()), "problem": problem(argv), "wrote": None}

    def finish(code):
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        return code

    if entry["problem"]:
        print(f"qa stub: unexpected call: {entry['problem']}", file=sys.stderr)
        return finish(2)

    earlier = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    call = 1 + sum(json.loads(line)["problem"] is None for line in earlier)
    rounds = {
        int(p.stem.split("-")[1]): p
        for p in state.glob("round-*")
        if p.suffix in (".md", ".fail")
    }
    if not rounds:
        print("qa stub: no round files in .git/qa-stub", file=sys.stderr)
        return finish(2)
    source = rounds.get(call, rounds[max(rounds)])

    if source.suffix == ".fail":
        print(source.read_text(encoding="utf-8"), file=sys.stderr, end="")
        return finish(1)

    today = datetime.date.today().strftime("%Y%m%d")
    k = 1
    while (root / "qa-results" / f"{today}-{k}").exists():
        k += 1
    target = root / "qa-results" / f"{today}-{k}" / "qa.md"
    target.parent.mkdir(parents=True)
    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    plugin = pathlib.Path(argv[argv.index("--plugin-dir") + 1])
    # qa_report_gate.py saves the work tree next to a real report; commit's qa_fresh.py needs it.
    subprocess.run([sys.executable, str(plugin / "skills" / "commit" / "scripts" / "qa_fresh.py"),
                    "record", str(target.parent)], cwd=root, capture_output=True)
    entry["wrote"] = target.relative_to(root).as_posix()
    print(f"QA report written: {entry['wrote']}")
    return finish(0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
