"""explore_check.py, run the way the explore skill and the report gate run it."""

import copy
import importlib.util
import json
import os
import re
import subprocess
import sys

import pytest
from conftest import PLUGIN_ROOT

SCRIPT = PLUGIN_ROOT / "skills/explore/scripts/explore_check.py"
REFERENCE = PLUGIN_ROOT / "skills/explore/reference.md"
IDS = [f"H-{n}" for n in range(1, 10)]
TIME = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"
A, B = "charters/01-a.json", "charters/02-b.json"
FILE_RULE = r"[A-Za-z0-9][A-Za-z0-9._-]*\.json"
LIST = {"charters": [
    {"file": "01-a.json", "charter": "Sign in", "source": "docs/flows/sign-in.md"},
    {"file": "02-b.json", "charter": "Browse", "source": "docs/flows/browse.md"},
    {"charter": "Export", "source": "docs/flows/export.md", "status": "skipped",
     "reason": "outside the focus"}]}


def charter(result="", **over):
    """A complete explored charter file; result="" is how it looks at design time."""
    heur = {i: {"status": "applied", "items": [
        {"target": f"{i} target", "tried": "x", "result": result}]} for i in IDS}
    heur["H-3"] = {"status": "applied", "state_table": [{"state": "pending", "cells": [
        {"view": "public list", "expected": "absent", "observed": result}]}]}
    heur["H-5"] = {"status": "applied", "items": [{"target": "open detail", "records": [
        {"id": "alpha", "unlike": False},
        {"id": "b-two", "unlike": True, "why": "slug differs from name B two"}],
        "result": result}]}
    heur["H-6"] = {"status": "applied", "items": [
        {"target": "name", "word": "zebra", "result": result}]}
    data = {"status": "explored", "reason": "", "notes": "", "actions": ["open detail"],
            "searched_fields": [{"field": "name", "doc": "matches q in name"}],
            "heuristics": heur}
    data.update(over)
    return data


def filled(**over):
    return charter(result="seen", **over)


def partly(**over):
    data = filled(status="partly", reason="blocked by finding 1", not_reached=["H-4", "H-7"])
    del data["heuristics"]["H-4"], data["heuristics"]["H-7"]
    data.update(over)
    return data


class Run:
    def __init__(self, root):
        self.root = root
        self.path = root / "explore-results" / "20261127-1"
        (self.path / "charters").mkdir(parents=True)

    def list(self, data=None):
        self.write("charters.json", LIST if data is None else data)
        return self

    def write(self, rel, data):
        text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
        (self.path / rel).write_bytes(text.encode("utf-8"))
        return self

    def log(self, *lines):
        with open(self.path / "check.log", "a", encoding="utf-8") as fh:
            fh.writelines(f"{line} 2026-11-27T10:00:00Z\n" for line in lines)
        return self

    def log_lines(self):
        path = self.path / "check.log"
        return path.read_text(encoding="utf-8").splitlines() if path.exists() else []

    def done(self):
        """A run that passes the bare check."""
        return self.list().write(A, filled()).write(B, filled()).log(
            "design 01-a.json", "design 02-b.json")


@pytest.fixture
def run(tmp_path):
    return Run(tmp_path)


def check(run_path, *args, stdin="", cwd=None):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
    proc = subprocess.run([sys.executable, str(SCRIPT), str(run_path), *args],
                          input=stdin.encode("utf-8"), capture_output=True, env=env, cwd=cwd,
                          timeout=60)
    return proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8", "replace")


def problems(run, *args, stdin=""):
    code, out, err = check(run.path, *args, stdin=stdin)
    assert err == "", err
    assert (code == 1) == bool(out.strip()), (code, out)
    return out.splitlines()


@pytest.mark.parametrize("args", [[], ["--design", "a.json", "--file", "b.json"],
                                  ["--coverage", "--gate"]])
def test_a1_usage_errors_exit_2(run, args):
    proc = subprocess.run([sys.executable, str(SCRIPT), *([str(run.path)] if args else []),
                           *args], capture_output=True, timeout=60)
    assert proc.returncode == 2


FORMS = [[], ["--gate"], ["--coverage"], ["--design", "01-a.json"], ["--file", "01-a.json"]]


@pytest.mark.parametrize("args", FORMS)
def test_a2_missing_run_folder(tmp_path, args):
    missing = tmp_path / "explore-results" / "nope"
    code, out, _ = check(missing, *args)
    assert (code, out) == (1, f"{missing}: run folder not found\n")
    assert not missing.exists()


@pytest.mark.parametrize("content, line", [
    (None, "charters.json: not found"),
    ("{not json", "charters.json: not valid UTF-8 JSON"),
    ([], 'charters.json: must be an object with a "charters" list'),
    ({"charters": "x"}, 'charters.json: must be an object with a "charters" list'),
    ({"charters": []}, "charters.json: charters: empty; list every charter"),
])
@pytest.mark.parametrize("args", FORMS)
def test_a3_list_file_problems_stop_the_check(run, content, line, args):
    if content is not None:
        run.write("charters.json", content)
    [only] = problems(run, *args)
    assert only.startswith(line)


def test_a4_list_rule_problems_stop_the_check(run):
    data = copy.deepcopy(LIST)
    data["charters"][1]["file"] = "01-a.json"
    run.list(data)  # no charter files either, but only the list problem is printed
    assert problems(run) == [
        'charters.json: charters[1]: "file" 01-a.json is already used by charters[0]']


@pytest.mark.parametrize("form", ["--design", "--file"])
@pytest.mark.parametrize("name", ["03-c.json", "../01-a.json", "Export"])
def test_a5_unknown_name_is_a_usage_error(run, form, name):
    run.done()
    code, out, err = check(run.path, form, name)
    assert code == 2 and out == ""
    assert "01-a.json, 02-b.json" in err


def test_a6_bare_names_every_missing_charter_file(run):
    run.list().write(A, filled()).log("design 01-a.json")
    for args in ([], ["--gate"], ["--coverage"]):
        assert problems(run, *args) == [
            f"{B}: not found; write it, or mark the charter skipped in charters.json"]


def test_a6_design_and_file_ignore_charters_not_yet_written(run):
    run.list().write(A, charter())
    assert problems(run, "--design", "01-a.json") == []
    run.write(A, filled())
    assert problems(run, "--file", "01-a.json") == []


def test_a6_design_on_a_missing_file(run):
    run.list()
    assert problems(run, "--design", "01-a.json") == [
        f"{A}: not found; write it, or mark the charter skipped in charters.json"]


@pytest.mark.parametrize("args", [[], ["--file", "01-a.json"]])
def test_a8_missing_design_line(run, args):
    run.list().write(A, filled()).write(B, filled()).log("design 02-b.json")
    assert problems(run, *args) == [
        f"{A}: no design line in check.log; run --design on this file before testing it"]


def test_a8_a_skipped_file_needs_no_design_line(run):
    run.list().write(A, {"status": "skipped", "reason": "finding 1 blocked it"})
    run.write(B, filled()).log("design 02-b.json")
    assert problems(run) == []
    assert problems(run, "--file", "01-a.json") == []


def test_a8_unreadable_check_log(run):
    run.done()
    (run.path / "check.log").write_bytes(b"design 01-a.json \xff\xfe\n")
    [only] = problems(run)
    assert only.startswith("check.log: cannot be read:")


def test_a9_every_flow_doc_is_a_charter_source(run):
    run.done()
    flows = run.root / "docs" / "flows"
    flows.mkdir(parents=True)
    for name in ("sign-in", "browse", "export", "extra"):
        (flows / f"{name}.md").write_text("# flow\n", encoding="utf-8")
    expected = ["charters.json: docs/flows/extra.md is not the source of any charter; "
                "add it, or list it as skipped with a reason"]
    assert problems(run) == expected
    assert problems(run, "--design", "01-a.json")[0].startswith(A)  # not checked there


def coverage(run):
    code, out, err = check(run.path, "--coverage")
    assert (code, err) == (0, ""), out
    return out


def row(table, name):
    return next(line for line in table.splitlines() if line.startswith(f"| {name} |"))


def test_a10_gate_needs_the_coverage_table_in_the_report(run):
    run.done()
    table = coverage(run)
    report = f"# Explore\n\n## Coverage\n\n{table}\n## Not reproduced\n"
    assert problems(run, "--gate", stdin=report) == []
    browse = row(table, "Browse")
    dropped = report.replace(browse + "\n", "")
    assert problems(run, "--gate", stdin=dropped) == [
        f"explore.md: coverage table line missing or changed: {browse}"]
    sign_in = row(table, "Sign in")
    changed = report.replace("| Sign in |", "| Sign-in |")
    assert problems(run, "--gate", stdin=changed) == [
        f"explore.md: coverage table line missing or changed: {sign_in}"]
    assert problems(run, "--gate", stdin="  " + report.replace("\n", "  \r\n")) == []


def test_a11_clean_run(run):
    run.done()
    assert check(run.path) == (0, "", "")
    assert check(run.path, "--file", "01-a.json")[:2] == (0, "")


def entry(i, **over):
    def mutate(data):
        data["charters"][i].update(over)
        for key, value in over.items():
            if value is None:
                del data["charters"][i][key]
    return mutate


@pytest.mark.parametrize("mutate, line", [
    (lambda d: d["charters"].__setitem__(0, "Sign in"), "charters[0]: must be an object"),
    (entry(0, charter=""), 'charters[0]: "charter" must be a non-empty string'),
    (entry(0, source=None), 'charters[0]: "source" must be a non-empty string'),
    (entry(2, status="later"), 'charters[2]: "status" must be "skipped"'),
    (entry(2, reason=""), 'charters[2]: a skipped entry needs a non-empty "reason"'),
    (entry(2, file="03-c.json"), 'charters[2]: a skipped entry has no "file"'),
    (entry(0, file="../a.json"), f'charters[0]: "file" must match {FILE_RULE}'),
    (entry(0, file=None), f'charters[0]: "file" must match {FILE_RULE}'),
    (entry(0, file="a.txt"), f'charters[0]: "file" must match {FILE_RULE}'),
])
def test_b_list_rules(run, mutate, line):
    data = copy.deepcopy(LIST)
    mutate(data)
    run.list(data)
    assert problems(run) == [f"charters.json: {line}"]


def heur(hid, value):
    return lambda d: d["heuristics"].__setitem__(hid, value)


def item0(hid, **over):
    return lambda d: d["heuristics"][hid]["items"][0].update(over)


def cell0(**over):
    return lambda d: d["heuristics"]["H-3"]["state_table"][0]["cells"][0].update(over)


def records(value):
    return lambda d: d["heuristics"]["H-5"]["items"][0].__setitem__("records", value)


def top(**over):
    return lambda d: d.update(over)


NA = {"status": "n/a", "why": "no such thing here"}
H5 = 'heuristics.H-5.items[0] "open detail"'
RULES = [
    (top(status="done"), 'status: must be "explored", "partly" or "skipped"'),
    (top(notes=5), "notes: must be a string"),
    (top(actions="open detail"), "actions: must be a list of non-empty strings"),
    (top(actions=["open detail", ""]), "actions: must be a list of non-empty strings"),
    (top(searched_fields="name"), "searched_fields: must be a list"),
    (top(searched_fields=[{"field": "name"}]),
     'searched_fields[0]: needs a non-empty "field" and "doc"'),
    (top(heuristics=[]), "heuristics: must be an object"),
    (top(not_reached=["H-4"]), 'not_reached: must be absent or [] when status is "explored"'),
    (lambda d: d["heuristics"].pop("H-4"),
     'heuristics.H-4: missing; mark it "applied" with items or "n/a" with a why'),
    (heur("H-1", "applied"), "heuristics.H-1: must be an object"),
    (heur("H-1", {"status": "done"}), 'heuristics.H-1: status: must be "applied" or "n/a"'),
    (heur("H-1", {"status": "n/a", "why": ""}), 'heuristics.H-1: "n/a" needs a non-empty "why"'),
    (heur("H-1", {"status": "applied", "items": []}),
     'heuristics.H-1: "applied" needs a non-empty list "items"'),
    (heur("H-1", {"status": "applied", "items": "x"}),
     'heuristics.H-1: "applied" needs a non-empty list "items"'),
    (heur("H-3", {"status": "applied", "items": [{"target": "t", "result": "r"}]}),
     'heuristics.H-3: "applied" needs a non-empty list "state_table"'),
    (lambda d: d["heuristics"]["H-1"]["items"].__setitem__(0, "x"),
     "heuristics.H-1.items[0]: must be an object"),
    (item0("H-1", target=""), 'heuristics.H-1.items[0]: needs a non-empty "target"'),
    (item0("H-1", result=5), 'heuristics.H-1.items[0] "H-1 target": "result" must be a string'),
    (lambda d: d["heuristics"]["H-3"]["state_table"][0].update(state=""),
     'heuristics.H-3.state_table[0]: needs a non-empty "state"'),
    (lambda d: d["heuristics"]["H-3"]["state_table"][0].update(cells="x"),
     'heuristics.H-3.state_table[0]: needs a non-empty list "cells"'),
    (cell0(view=""), 'heuristics.H-3.state_table[0].cells[0]: needs a non-empty "view" and '
                     '"expected" and a string "observed"'),
    (heur("H-5", NA), 'heuristics.H-5: must be "applied" while actions is not empty'),
    (top(actions=["open detail", "open list"]), 'heuristics.H-5: no item for action "open list"'),
    (records("alpha"), f"{H5}: records: needs a list of at least two records"),
    (records([{"id": "alpha", "unlike": True, "why": "w"}]),
     f"{H5}: records: needs a list of at least two records"),
    (records([{"id": "alpha", "unlike": False}, {"id": "b-two", "unlike": "yes"}]),
     f'{H5}: records[1]: needs a non-empty "id" and a boolean "unlike"'),
    (records([{"id": "alpha", "unlike": False}, {"id": "b-two", "unlike": False}]),
     f"{H5}: no record marked unlike (records: alpha, b-two)"),
    (records([{"id": "alpha", "unlike": False}, {"id": "b-two", "unlike": True}]),
     f'{H5}: the record marked unlike needs a non-empty "why"'),
    (heur("H-6", NA), 'heuristics.H-6: must be "applied" while searched_fields is not empty'),
    (top(searched_fields=[{"field": "name", "doc": "d"}, {"field": "summary", "doc": "d"}]),
     'heuristics.H-6: no item for searched field "summary"'),
    (item0("H-6", word=""), 'heuristics.H-6.items[0] "name": needs a non-empty "word"'),
    (item0("H-1", result=""),
     'heuristics.H-1.items[0] "H-1 target": result is empty; write what happened'),
    (cell0(observed=""),
     'heuristics.H-3.state_table[0].cells[0] "public list": observed is empty; '
     "write what happened"),
]


@pytest.mark.parametrize("mutate, line", RULES)
def test_b_charter_rules(run, mutate, line):
    data = filled()
    mutate(data)
    run.done().write(A, data)
    assert problems(run) == [f"{A}: {line}"]


@pytest.mark.parametrize("data, line", [
    ([1, 2], "must be a JSON object"),
    ({"status": "skipped", "reason": ""}, "reason: a skipped charter needs a non-empty reason"),
    ({"status": "skipped", "reason": "r", "notes": 5}, "notes: must be a string"),
    (partly(reason=""), "reason: a partly charter needs a non-empty reason"),
    (partly(not_reached=[]), "not_reached: a partly charter needs a non-empty list of ids"),
    (partly(not_reached="H-4"), "not_reached: a partly charter needs a non-empty list of ids"),
    (partly(not_reached=["H-4", "H-7", "H-10"]),
     'not_reached[2]: "H-10" is not an id from H-1 to H-9'),
    (partly(not_reached=["H-4", "H-7", "H-4"]), 'not_reached[2]: "H-4" is listed twice'),
    (partly(heuristics={i: NA for i in IDS if i not in ("H-4", "H-7")},
            actions=[], searched_fields=[]),
     'heuristics: a partly charter needs at least one id "applied"'),
])
def test_b_status_rules(run, data, line):
    run.done().write(A, data)
    assert problems(run) == [f"{A}: {line}"]


@pytest.mark.parametrize("data", [
    filled(),
    {"status": "skipped", "reason": "finding 1 blocked it", "notes": "n"},
    partly(),
    partly(not_reached=["H-5", "H-6"], heuristics={
        i: v for i, v in filled()["heuristics"].items() if i not in ("H-5", "H-6")}),
    filled(actions=[], searched_fields=[], heuristics={**filled()["heuristics"],
                                                       "H-5": NA, "H-6": NA}),
])
def test_b_clean_file_per_status(run, data):
    run.done().write(A, data)
    assert problems(run) == []


def test_b_design_rules_need_empty_results(run):
    data = charter()
    data["heuristics"]["H-1"]["items"][0]["result"] = "seen"
    data["heuristics"]["H-3"]["state_table"][0]["cells"][0]["observed"] = "seen"
    run.list().write(A, data)
    assert problems(run, "--design", "01-a.json") == [
        f'{A}: heuristics.H-1.items[0] "H-1 target": result must be empty at design time',
        f'{A}: heuristics.H-3.state_table[0].cells[0] "public list": observed must be empty '
        "at design time"]


def test_b_file_lets_h9_results_wait(run):
    data = filled()
    data["heuristics"]["H-9"]["items"][0]["result"] = ""
    run.done().write(A, data)
    assert problems(run, "--file", "01-a.json") == []
    assert problems(run) == [
        f'{A}: heuristics.H-9.items[0] "H-9 target": result is empty; write what happened']


def test_c_design_pass_logs_a_line(run):
    run.list().write(A, charter())
    assert problems(run, "--design", "01-a.json") == []
    [line] = run.log_lines()
    assert re.fullmatch(rf"design 01-a\.json {TIME}", line)


def test_c_design_fail_or_usage_error_logs_nothing(run):
    run.list().write(A, filled())
    assert check(run.path, "--design", "01-a.json")[0] == 1
    assert check(run.path, "--design", "09-z.json")[0] == 2
    assert run.log_lines() == []


def test_c_design_on_a_skipped_file_logs_nothing(run):
    run.list().write(A, {"status": "skipped", "reason": "finding 1 blocked it"})
    assert problems(run, "--design", "01-a.json") == []
    assert run.log_lines() == []


def test_c_design_append_failure_exits_1(run):
    run.list().write(A, charter())
    (run.path / "check.log").mkdir()
    [only] = problems(run, "--design", "01-a.json")
    assert only.startswith("check.log: cannot append:")


def test_c_gate_logs_pass_and_fail(run):
    run.done()
    report = coverage(run)
    assert problems(run, "--gate", stdin=report) == []
    assert re.fullmatch(rf"gate pass {TIME}", run.log_lines()[-1])
    run.write(B, charter())
    assert problems(run, "--gate", stdin=report)
    assert re.fullmatch(rf"gate fail {TIME}", run.log_lines()[-1])


def test_c_file_logs_on_pass_and_fail_only(run):
    run.done()
    assert check(run.path, "--file", "01-a.json")[0] == 0
    run.write(A, charter())
    assert check(run.path, "--file", "01-a.json")[0] == 1
    assert check(run.path, "--file", "09-z.json")[0] == 2
    assert [line.rsplit(" ", 1)[0] for line in run.log_lines()[2:]] == [
        "file 01-a.json", "file 01-a.json"]


def test_c_bare_and_coverage_log_nothing(run):
    run.done()
    before = run.log_lines()
    check(run.path)
    check(run.path, "--coverage")
    assert run.log_lines() == before


def test_c_designed_after_testing_shows_in_notes(run):
    run.list().write(A, filled()).write(B, filled())
    run.log("file 01-a.json", "design 01-a.json", "design 02-b.json")
    table = coverage(run)
    assert row(table, "Sign in").endswith("| designed after testing |")
    assert row(table, "Browse").endswith("|  |")
    (run.path / "check.log").unlink()
    run.log("design 01-a.json", "gate fail", "design 02-b.json")
    table = coverage(run)
    assert row(table, "Sign in").endswith("|  |")
    assert row(table, "Browse").endswith("| designed after testing |")


def test_coverage_table(run):
    explored = filled()
    explored["heuristics"]["H-9"] = {"status": "n/a", "why": "nothing locks"}
    run.list().write(A, explored)
    run.write(B, partly(notes="data made through the API: POST /api/x"))
    data = copy.deepcopy(LIST)
    data["charters"].insert(2, {"file": "03-c.json", "charter": "Admin | queue",
                                "source": "docs/flows/admin.md"})
    run.list(data).write("charters/03-c.json", {"status": "skipped",
                                                "reason": "finding 2 blocked it"})
    run.log("design 01-a.json", "design 02-b.json")
    assert coverage(run).splitlines() == [
        "| Charter | Source | Status | Heuristics | Notes |",
        "|---|---|---|---|---|",
        "| Sign in | `docs/flows/sign-in.md` | explored | "
        "H-1 H-2 H-3 H-4 H-5 H-6 H-7 H-8; n/a H-9: nothing locks |  |",
        "| Browse | `docs/flows/browse.md` | partly explored | "
        "H-1 H-2 H-3 H-5 H-6 H-8 H-9; not reached: H-4 H-7 | "
        "blocked by finding 1; data made through the API: POST /api/x |",
        "| Admin \\| queue | `docs/flows/admin.md` | skipped | - | finding 2 blocked it |",
        "| Export | `docs/flows/export.md` | skipped | - | outside the focus |",
    ]


def load_module():
    spec = importlib.util.spec_from_file_location("explore_check", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_bug_in_the_script_exits_3(run, monkeypatch, capsys):
    module = load_module()
    run.done()

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(module, "check_charter", boom)
    assert module.main([str(run.path)]) == 3
    out, err = capsys.readouterr()
    assert (out, err) == ("", "explore_check.py: boom\n")


def test_non_ascii_text_is_read_and_printed_as_utf8(run):
    target = "\u05e9\u05dd \U0001F600"
    data = filled()
    data["heuristics"]["H-1"]["items"][0].update(target=target, result="")
    run.done().write(A, data)
    assert problems(run) == [
        f'{A}: heuristics.H-1.items[0] "{target}": result is empty; write what happened']


def test_bytes_that_are_not_utf8(run):
    run.done()
    (run.path / A).write_bytes(b'{"status": "explored \xff"}')
    [only] = problems(run)
    assert only.startswith(f"{A}: not valid UTF-8 JSON")


def test_reference_examples_pass_design(run):
    blocks = re.findall(r"```json\n(.*?)```", REFERENCE.read_text(encoding="utf-8"), re.S)
    assert len(blocks) == 2, "reference.md needs the charters.json and charter file examples"
    listing, example = (json.loads(b) for b in blocks)
    name = next(e["file"] for e in listing["charters"] if "file" in e)
    run.write("charters.json", listing).write(f"charters/{name}", example)
    assert problems(run, "--design", name) == []
    assert example["status"] == "explored" and set(IDS) <= set(example["heuristics"])


FLOW_DOCS = {
    "sign-in": ["app/auth.py"],
    "browse": ["app/catalogue.py", "static/*.js"],
    "export": ["export/"],
}


def flow_doc(files):
    bullets = "".join(f"- `{f}`\n" for f in files)
    return f"# Flow\n\n## Steps\n\n1. go\n\n## Files\n{bullets}\n## API calls\n\n- none\n"


@pytest.fixture
def app(repo):
    for name, files in FLOW_DOCS.items():
        repo.write(f"docs/flows/{name}.md", flow_doc(files))
    for path in ("app/auth.py", "app/catalogue.py", "static/list.js", "export/csv.py"):
        repo.write(path, "x = 1\n")
    return repo.stage().commit("Baseline")


def scope(root, *args):
    return check(root / "explore-results" / "20261129-1", "--scope", *args)


def touched_lines(out):
    return [line for line in out.splitlines() if line.startswith("touched:")]


def scope_json(root):
    path = root / "explore-results" / "20261129-1" / "scope.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_scope_one_changed_file_touches_its_flow(app):
    app.write("app/auth.py", "x = 2\n")
    assert scope(app.root) == (0, "base: HEAD\nchanged: 1 files\n"
                               "touched: docs/flows/sign-in.md (app/auth.py)\n"
                               "untouched: docs/flows/browse.md\n"
                               "untouched: docs/flows/export.md\n", "")
    assert scope_json(app.root) == {
        "base": "HEAD", "changed": ["app/auth.py"],
        "touched": [{"flow": "docs/flows/sign-in.md", "because": ["app/auth.py"]}],
        "untouched": ["docs/flows/browse.md", "docs/flows/export.md"]}


def test_scope_glob_folder_and_untracked_entries(app):
    app.write("static/list.js", "y = 1\n").write("export/xlsx.py", "new\n")
    code, _, err = scope(app.root)
    assert (code, err) == (0, "")
    data = scope_json(app.root)
    assert data["changed"] == ["export/xlsx.py", "static/list.js"]
    assert data["touched"] == [
        {"flow": "docs/flows/browse.md", "because": ["static/list.js"]},
        {"flow": "docs/flows/export.md", "because": ["export/xlsx.py"]}]
    assert data["untouched"] == ["docs/flows/sign-in.md"]


def test_scope_ignores_earlier_run_folders(app):
    app.write("explore-results/20261128-1/explore.md", "old report\n")
    code, out, _ = scope(app.root)
    assert code == 0 and "changed: 0 files" in out and not touched_lines(out)


def test_scope_a_changed_flow_doc_touches_its_flow(app):
    app.write("docs/flows/export.md", flow_doc(["export/"]) + "\nMore.\n")
    assert scope(app.root)[0] == 0
    assert scope_json(app.root)["touched"] == [
        {"flow": "docs/flows/export.md", "because": ["docs/flows/export.md"]}]


def test_scope_a_renamed_file_matches_by_its_old_path(app):
    app.git("mv", "app/auth.py", "app/login.py")
    assert scope(app.root)[0] == 0
    assert scope_json(app.root)["touched"] == [
        {"flow": "docs/flows/sign-in.md", "because": ["app/auth.py"]}]


def test_scope_a_flow_doc_with_no_files_entries_is_touched(app):
    app.write("docs/flows/about.md", "# About\n\nNo files section.\n").stage().commit("About")
    assert scope(app.root)[0] == 0
    assert scope_json(app.root)["touched"] == [
        {"flow": "docs/flows/about.md", "because": ["no ## Files entries"]}]


def test_scope_base_counts_commits_after_it(app):
    base = app.git("rev-parse", "HEAD").stdout.strip()
    app.write("app/catalogue.py", "x = 3\n").stage().commit("Change")
    assert not touched_lines(scope(app.root)[1])
    code, out, _ = scope(app.root, "--base", base)
    assert code == 0 and f"base: {base}\n" in out
    assert "touched: docs/flows/browse.md (app/catalogue.py)" in out


@pytest.mark.parametrize("args, words", [
    (["--base", "nope"], "nope is not a commit"),
    (["--base=-p"], "a ref cannot start with '-'"),
])
def test_scope_bad_base_exits_2(app, args, words):
    code, out, err = scope(app.root, *args)
    assert (code, out) == (2, "") and words in err
    assert not (app.root / "explore-results").exists()


def test_scope_needs_a_commit(repo):
    repo.write("docs/flows/a.md", flow_doc(["a.py"]))
    code, _, err = scope(repo.root)
    assert code == 2 and "no commit to compare with" in err


def test_scope_needs_flow_docs(repo):
    repo.write("a.py", "x\n").stage().commit()
    code, _, err = scope(repo.root)
    assert code == 2 and "no docs/flows/*.md" in err


def test_scope_needs_a_git_repo_root(tmp_path, repo):
    plain = tmp_path / "plain"
    plain.mkdir()
    code, _, err = scope(plain)
    assert code == 2 and "not the root of a git work tree" in err


def test_base_needs_scope(run):
    code, out, err = check(run.path, "--base", "HEAD")
    assert (code, out) == (2, "") and "--base needs --scope" in err


def scoped_run(run, touched, untouched):
    run.done().write("scope.json", {
        "base": "HEAD", "changed": ["x"],
        "touched": [{"flow": f, "because": ["x"]} for f in touched], "untouched": untouched})
    return run


def skip_export(run, reason):
    data = copy.deepcopy(LIST)
    data["charters"][2]["reason"] = reason
    return run.list(data)


def test_scope_rule_untouched_flow_skipped_as_untouched_passes(run):
    scoped_run(run, ["docs/flows/sign-in.md"], ["docs/flows/export.md"])
    assert problems(skip_export(run, "not touched by the change")) == []


def test_scope_rule_untouched_reason_needs_scope_json(run):
    run.done()
    assert problems(skip_export(run, "not touched by the change")) == [
        'charters.json: charters[2]: "not touched by the change" needs scope.json; '
        "run --scope first"]


@pytest.mark.parametrize("reason", ["not touched by the change", "Not touched by the change.",
                                    "no time"])
def test_scope_rule_touched_flow_skipped_without_the_focus_reason_fails(run, reason):
    scoped_run(run, ["docs/flows/export.md"], [])
    assert problems(skip_export(run, reason)) == [
        "charters.json: charters[2]: docs/flows/export.md is touched by the change "
        '(scope.json); explore it, or skip it only as "outside the focus"']


def test_scope_rule_touched_flow_outside_the_focus_passes(run):
    scoped_run(run, ["docs/flows/export.md"], [])
    assert problems(run) == []


def test_scope_rule_skipped_charter_file_of_a_touched_flow_fails(run):
    scoped_run(run, ["docs/flows/browse.md"], []).write(
        B, {"status": "skipped", "reason": "not touched by the change"})
    assert problems(run) == [
        "charters.json: charters[1]: docs/flows/browse.md is touched by the change "
        '(scope.json); explore it, or skip it only as "outside the focus"']


@pytest.mark.parametrize("content", ["{broken", {"touched": "x", "untouched": []},
                                     {"touched": [{"flow": ""}], "untouched": []}])
def test_scope_rule_malformed_scope_json(run, content):
    run.done().write("scope.json", content)
    [only] = problems(run)
    assert only.startswith("scope.json: ")
