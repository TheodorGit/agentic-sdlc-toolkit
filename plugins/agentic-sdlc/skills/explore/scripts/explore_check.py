"""Checks an explore run's charter list and charter files; the skill and its report gate run it."""

import argparse
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

NAME = "explore_check.py"
IDS = [f"H-{n}" for n in range(1, 10)]
FILE_RULE = r"[A-Za-z0-9][A-Za-z0-9._-]*\.json"
STATUSES = ("explored", "partly", "skipped")
HEADER = ["| Charter | Source | Status | Heuristics | Notes |", "|---|---|---|---|---|"]
INVALID = object()


class UsageError(Exception):
    pass


def filled(value) -> bool:
    return isinstance(value, str) and value.strip() != ""


def read_json(path: Path, where: str, out: list):
    try:
        return json.loads(path.read_bytes().decode("utf-8"))
    except (OSError, ValueError) as exc:  # ValueError covers decode and JSON errors
        out.append(f"{where}: not valid UTF-8 JSON: {exc}")
        return INVALID


def check_list(data, out: list) -> list:
    where = "charters.json"
    if not isinstance(data, dict) or not isinstance(data.get("charters"), list):
        out.append(f'{where}: must be an object with a "charters" list')
        return []
    entries = data["charters"]
    if not entries:
        out.append(f"{where}: charters: empty; list every charter")
    seen = {}
    for i, entry in enumerate(entries):
        at = f"{where}: charters[{i}]"
        if not isinstance(entry, dict):
            out.append(f"{at}: must be an object")
            continue
        for key in ("charter", "source"):
            if not filled(entry.get(key)):
                out.append(f'{at}: "{key}" must be a non-empty string')
        if "status" in entry:
            if entry["status"] != "skipped":
                out.append(f'{at}: "status" must be "skipped"')
                continue
            if not filled(entry.get("reason")):
                out.append(f'{at}: a skipped entry needs a non-empty "reason"')
            if "file" in entry:
                out.append(f'{at}: a skipped entry has no "file"')
            continue
        name = entry.get("file")
        if not isinstance(name, str) or not re.fullmatch(FILE_RULE, name):
            out.append(f'{at}: "file" must match {FILE_RULE}')
        elif name in seen:
            out.append(f'{at}: "file" {name} is already used by charters[{seen[name]}]')
        else:
            seen[name] = i
    return entries


def check_result(label: str, key: str, value: str, mode: str, hid: str, p) -> None:
    if mode == "design":
        if value.strip():
            p(f"{label}: {key} must be empty at design time")
    elif not value.strip() and not (mode == "file" and hid == "H-9"):
        p(f"{label}: {key} is empty; write what happened")


def check_items(at: str, entry: dict, mode: str, hid: str, p) -> dict:
    """Check an applied id's items; return the well-formed ones by target."""
    items = entry.get("items")
    if not isinstance(items, list) or not items:
        p(f'{at}: "applied" needs a non-empty list "items"')
        return {}
    by_target = {}
    for i, item in enumerate(items):
        where = f"{at}.items[{i}]"
        if not isinstance(item, dict):
            p(f"{where}: must be an object")
            continue
        if not filled(item.get("target")):
            p(f'{where}: needs a non-empty "target"')
            continue
        label = f'{where} "{item["target"]}"'
        if not isinstance(item.get("result"), str):
            p(f'{label}: "result" must be a string')
        else:
            check_result(label, "result", item["result"], mode, hid, p)
        by_target.setdefault(item["target"], (label, item))
    return by_target


def check_state_table(at: str, entry: dict, mode: str, p) -> None:
    rows = entry.get("state_table")
    if not isinstance(rows, list) or not rows:
        p(f'{at}: "applied" needs a non-empty list "state_table"')
        return
    for r, row in enumerate(rows):
        where = f"{at}.state_table[{r}]"
        if not isinstance(row, dict):
            p(f"{where}: must be an object")
            continue
        if not filled(row.get("state")):
            p(f'{where}: needs a non-empty "state"')
        cells = row.get("cells")
        if not isinstance(cells, list) or not cells:
            p(f'{where}: needs a non-empty list "cells"')
            continue
        for c, cell in enumerate(cells):
            spot = f"{where}.cells[{c}]"
            if not (isinstance(cell, dict) and filled(cell.get("view"))
                    and filled(cell.get("expected")) and isinstance(cell.get("observed"), str)):
                p(f'{spot}: needs a non-empty "view" and "expected" and a string "observed"')
                continue
            check_result(f'{spot} "{cell["view"]}"', "observed", cell["observed"], mode, "H-3", p)


def check_variety(at: str, by_target: dict, actions: list, p) -> None:
    for action in actions:
        if action not in by_target:
            p(f'{at}: no item for action "{action}"')
            continue
        label, item = by_target[action]
        records = item.get("records")
        if not isinstance(records, list) or len(records) < 2:
            p(f"{label}: records: needs a list of at least two records")
            continue
        broken = [r for r, rec in enumerate(records)
                  if not (isinstance(rec, dict) and filled(rec.get("id"))
                          and isinstance(rec.get("unlike"), bool))]
        for r in broken:
            p(f'{label}: records[{r}]: needs a non-empty "id" and a boolean "unlike"')
        if broken:
            continue
        unlike = [rec for rec in records if rec["unlike"]]
        if not unlike:
            p(f"{label}: no record marked unlike "
              f"(records: {', '.join(rec['id'] for rec in records)})")
        elif not any(filled(rec.get("why")) for rec in unlike):
            p(f'{label}: the record marked unlike needs a non-empty "why"')


def check_search(at: str, by_target: dict, fields: list, p) -> None:
    for field in fields:
        if field not in by_target:
            p(f'{at}: no item for searched field "{field}"')
        elif not filled(by_target[field][1].get("word")):
            p(f'{by_target[field][0]}: needs a non-empty "word"')


def not_reached_ids(data: dict, status: str, p):
    """Return the ids the charter did not reach, or None when that cannot be known."""
    value = data.get("not_reached")
    if status == "explored":
        if value not in (None, []):
            p('not_reached: must be absent or [] when status is "explored"')
        return set()
    if not filled(data.get("reason")):
        p("reason: a partly charter needs a non-empty reason")
    if not isinstance(value, list) or not value:
        p("not_reached: a partly charter needs a non-empty list of ids")
        return None
    ids = set()
    for i, hid in enumerate(value):
        if hid not in IDS:
            p(f"not_reached[{i}]: {json.dumps(hid, ensure_ascii=False)} is not an id from "
              "H-1 to H-9")
        elif hid in ids:
            p(f'not_reached[{i}]: "{hid}" is listed twice')
        else:
            ids.add(hid)
    return ids


def check_charter(name: str, data, mode: str, out: list) -> None:
    def p(text):
        out.append(f"charters/{name}: {text}")

    if not isinstance(data, dict):
        p("must be a JSON object")
        return
    status = data.get("status")
    if status not in STATUSES:
        p('status: must be "explored", "partly" or "skipped"')
        return
    if "notes" in data and not isinstance(data["notes"], str):
        p("notes: must be a string")
    if status == "skipped":
        if not filled(data.get("reason")):
            p("reason: a skipped charter needs a non-empty reason")
        return
    actions = data.get("actions")
    if not isinstance(actions, list) or not all(filled(a) for a in actions):
        p("actions: must be a list of non-empty strings")
        actions = []
    fields = data.get("searched_fields")
    if not isinstance(fields, list):
        p("searched_fields: must be a list")
        fields = []
    good_fields = []
    for i, field in enumerate(fields):
        if isinstance(field, dict) and filled(field.get("field")) and filled(field.get("doc")):
            good_fields.append(field["field"])
        else:
            p(f'searched_fields[{i}]: needs a non-empty "field" and "doc"')
    heuristics = data.get("heuristics")
    if not isinstance(heuristics, dict):
        p("heuristics: must be an object")
        return
    skipped_ids = not_reached_ids(data, status, p)
    if skipped_ids is None:
        return
    applied = 0
    for hid in IDS:
        if hid in skipped_ids:
            continue
        at = f"heuristics.{hid}"
        if hid not in heuristics:
            p(f'{at}: missing; mark it "applied" with items or "n/a" with a why')
            continue
        entry = heuristics[hid]
        if not isinstance(entry, dict):
            p(f"{at}: must be an object")
            continue
        if entry.get("status") == "n/a":
            if not filled(entry.get("why")):
                p(f'{at}: "n/a" needs a non-empty "why"')
            if hid == "H-5" and actions:
                p(f'{at}: must be "applied" while actions is not empty')
            if hid == "H-6" and good_fields:
                p(f'{at}: must be "applied" while searched_fields is not empty')
            continue
        if entry.get("status") != "applied":
            p(f'{at}: status: must be "applied" or "n/a"')
            continue
        applied += 1
        if hid == "H-3":
            check_state_table(at, entry, mode, p)
            continue
        by_target = check_items(at, entry, mode, hid, p)
        if hid == "H-5" and by_target:
            check_variety(at, by_target, actions, p)
        if hid == "H-6" and by_target:
            check_search(at, by_target, good_fields, p)
    if status == "partly" and applied == 0:
        p('heuristics: a partly charter needs at least one id "applied"')


def read_log(run: Path, out: list):
    path = run / "check.log"
    if not path.exists():
        return []
    try:
        return path.read_bytes().decode("utf-8").splitlines()
    except (OSError, ValueError) as exc:
        out.append(f"check.log: cannot be read: {exc}")
        return None


def first(lines: list, words: list):
    return next((i for i, line in enumerate(lines) if line.split()[:len(words)] == words), None)


def designed_after_testing(lines: list, name: str) -> bool:
    design = first(lines, ["design", name])
    if design is None:
        return False
    return any(i is not None and i < design
               for i in (first(lines, ["file", name]), first(lines, ["gate"])))


def cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def coverage_table(entries: list, files: dict, lines: list) -> list:
    rows = list(HEADER)
    for entry in entries:
        notes = []
        if entry.get("status") == "skipped":
            status, heur = "skipped", "-"
            notes.append(entry["reason"])
        else:
            data = files[entry["file"]]
            if data["status"] == "skipped":
                status, heur = "skipped", "-"
                notes.append(data["reason"])
            else:
                if designed_after_testing(lines, entry["file"]):
                    notes.append("designed after testing")
                status = "explored" if data["status"] == "explored" else "partly explored"
                missing = set(data.get("not_reached") or [])
                h = {i: data["heuristics"][i] for i in IDS if i not in missing}
                parts = [" ".join(i for i in h if h[i]["status"] == "applied")]
                parts += [f"n/a {i}: {h[i]['why']}" for i in h if h[i]["status"] == "n/a"]
                if missing:
                    parts.append("not reached: " + " ".join(i for i in IDS if i in missing))
                heur = "; ".join(part for part in parts if part)
                if data["status"] == "partly":
                    notes.append(data["reason"])
            notes.append(data.get("notes") or "")
        text = "; ".join(n for n in notes if n.strip())
        cells = [entry["charter"], f"`{entry['source']}`", status, heur, text]
        rows.append("| " + " | ".join(cell(c) for c in cells) + " |")
    return rows


def flow_docs_problems(run: Path, entries: list) -> list:
    flows = run.resolve().parent.parent / "docs" / "flows"
    if not flows.is_dir():
        return []
    sources = [e["source"].replace("\\", "/") for e in entries]
    return [f"charters.json: docs/flows/{doc.name} is not the source of any charter; "
            "add it, or list it as skipped with a reason"
            for doc in sorted(flows.glob("*.md"))
            if not any(f"docs/flows/{doc.name}" in s for s in sources)]


def append_log(run: Path, line: str) -> None:
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(run / "check.log", "a", encoding="utf-8", newline="\n") as fh:
        fh.write(f"{line} {stamp}\n")


def check(args, out: list):
    """Run the checks into out; return the coverage table when it was built."""
    run = Path(args.run)
    name = args.design or args.file
    mode = "design" if args.design else "file" if args.file else "full"
    path = run / "charters.json"
    if not path.is_file():
        out.append("charters.json: not found")
        return None
    data = read_json(path, "charters.json", out)
    if data is INVALID:
        return None
    entries = check_list(data, out)
    if out:
        return None
    valid = [e["file"] for e in entries if "status" not in e]
    if name is not None and name not in valid:
        raise UsageError(f"{name} is not a charter file in charters.json; "
                         f"valid names: {', '.join(valid)}")
    files = {}
    for target in [name] if name else valid:
        where = f"charters/{target}"
        if not (run / "charters" / target).is_file():
            out.append(f"{where}: not found; write it, or mark the charter skipped in "
                       "charters.json")
            continue
        content = read_json(run / "charters" / target, where, out)
        if content is not INVALID:
            files[target] = content
            check_charter(target, content, mode, out)
    if args.design:
        return None
    lines = read_log(run, out)
    for target, content in files.items():
        if lines is None or (isinstance(content, dict) and content.get("status") == "skipped"):
            continue
        if not any(line.split()[:2] == ["design", target] for line in lines):
            out.append(f"charters/{target}: no design line in check.log; run --design on this "
                       "file before testing it")
    if name:
        return None
    out.extend(flow_docs_problems(run, entries))
    if out:
        return None
    table = coverage_table(entries, files, lines)
    if args.gate:
        report = {line.strip() for line in
                  sys.stdin.buffer.read().decode("utf-8", errors="replace").splitlines()}
        out.extend(f"explore.md: coverage table line missing or changed: {line}"
                   for line in table if line.strip() and line.strip() not in report)
    return table


def run_check(args) -> int:
    run = Path(args.run)
    out = []
    if not run.is_dir():
        out.append(f"{args.run}: run folder not found")
        table = None
    else:
        table = check(args, out)
        if args.design and not out:
            data = json.loads((run / "charters" / args.design).read_bytes().decode("utf-8"))
            if data.get("status") != "skipped":
                try:
                    append_log(run, f"design {args.design}")
                except OSError as exc:
                    out.append(f"check.log: cannot append: {exc}")
        for flag, line in ((args.gate, f"gate {'fail' if out else 'pass'}"),
                           (args.file, f"file {args.file}")):
            if flag:
                try:
                    append_log(run, line)
                except OSError:
                    pass  # the answer does not depend on the log line
    for line in out:
        print(line)
    if args.coverage and not out:
        print("\n".join(table))
    return 1 if out else 0


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
    parser = argparse.ArgumentParser(prog=NAME, description=__doc__)
    parser.add_argument("run", help="the run folder, e.g. explore-results/20261127-1")
    form = parser.add_mutually_exclusive_group()
    form.add_argument("--design", metavar="NAME", help="check one charter file before testing")
    form.add_argument("--file", metavar="NAME", help="check one charter file after testing")
    form.add_argument("--coverage", action="store_true", help="print the coverage table")
    form.add_argument("--gate", action="store_true", help="check the report on stdin")
    args = parser.parse_args(argv)
    try:
        return run_check(args)
    except UsageError as exc:
        sys.stderr.write(f"{NAME}: {exc}\n")
        return 2
    except Exception as exc:  # a bug here, not a defect in the run's files
        sys.stderr.write(f"{NAME}: {exc}\n")
        return 3


if __name__ == "__main__":
    sys.exit(main())
