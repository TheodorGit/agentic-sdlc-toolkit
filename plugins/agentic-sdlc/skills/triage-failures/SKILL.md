---
name: triage-failures
description: Groups a test run's failures by root cause and writes a short triage report (actual vs expected, screenshot, evidence, scope), with optional defect drafts. Reads JUnit XML, Playwright, Jest and pytest-json-report JSON and Allure results; other formats through a small JSON. Use when asked to triage, group or explain failing tests.
argument-hint: "[run output: JUnit XML, report JSON or results folder] [report path]"
allowed-tools: Bash(python "${CLAUDE_SKILL_DIR}/scripts/triage.py" *), Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/triage.py" *), PowerShell(python "${CLAUDE_SKILL_DIR}/scripts/triage.py" *), PowerShell(python3 "${CLAUDE_SKILL_DIR}/scripts/triage.py" *), Read, Glob, Grep
disallowed-tools: Edit, NotebookEdit
---

# Triage a failed test run

The bundled script does the work and states the facts. You choose the run, add one guessed
cause and severity per root cause, and, only for a format the script does not know, write
its input JSON. Run only the commands below. Do not write scripts. Do not edit files the
script wrote. Never commit or push.

`scripts/triage.py` is the command. `scripts/formats.py` holds its readers; it is imported
by `triage.py`, never run on its own. If `python` is not found, use `python3` in every
command.

Run each command exactly as shown, as its own shell call: nothing chained with `;`, `&&` or
`|`, and no `cd`, `echo` or `ls` added. Only these exact commands are pre-approved; anything
added makes the call need a permission. A non-zero exit code is shown in the tool result.
Read files with the Read tool, find them with Glob and Grep, never with Bash. For part of
a large file, use Read with `offset` and `limit`, not `head` or `cat`.

## 1. Find the run output

- Use the path in `$ARGUMENTS` if given. A second path there is where the report goes.
- Otherwise look in the current repo, skipping `.venv`, `node_modules` and `.git`, for
  JUnit XML (`**/junit*.xml`, `**/*results*.xml`, `test-results/**/*.xml`,
  `reports/**/*.xml`), report JSON (`**/*report*.json`, `**/jest*.json`) and folders such as
  `allure-results/`, `test-results/`, `playwright-report/`, `test_results/run_*/`. Take the
  most recent run and say which one you took. If several are equally likely, ask which.
- If there is no run output, say so and give the command that would make one (for example
  `pytest --junitxml=report.xml`). Run it only if the user says to.

## 2. Make the work folder

```
python "${CLAUDE_SKILL_DIR}/scripts/triage.py" --new-workdir
```

It prints a new folder, called `W` below. Every file of this run goes in `W`; the report
goes to the path the user named, else `W/triage.md`.

## 3. Read the run

```
python "${CLAUDE_SKILL_DIR}/scripts/triage.py" <input>
```

It prints the report and writes nothing. Exit codes:

- **0:** go on. Note the `Fingerprint:` value on the second line.
- **2:** the input cannot be read. Show the message and stop.
- **3:** a format the script does not know. Read the run's own files and write
  `W/failures.json` with the Write tool. Do not run Python or any other code to build it,
  not even `python -c`; read the files and write the JSON yourself, as `reference.md` next
  to this file describes:
  facts only, the first error line exactly as recorded, only the error lines as `details`,
  evidence as absolute paths, a field left out rather than guessed. Run records often do
  not name their screenshots, so also Glob the run folder for evidence files (`**/*.png`,
  `**/*.jpg`, `**/*.webm`, `**/*.zip`, `**/*.txt` beside them) and give each test the files
  whose folder or name carries that test's name; a file that matches no test is left out.
  Then run this step again on `W/failures.json`. Pass on the script's tip about JUnit in
  your reply.

## 4. Write the guesses

For each root cause, read its traceback and, where it helps, the code under test it points
to. Write `W/guesses.json` with the Write tool:

```json
{"fingerprint": "<from step 3>",
 "causes": {"1": {"cause": "<one sentence, naming the file or behaviour you suspect>",
                  "severity": "Major", "why": "<one short reason>"}}}
```

Severity is one of these, judged by what a user of the system loses, not by how many tests
fail:

- **Critical:** a core flow (sign-in, checkout, saving data) is blocked, or data is wrong
  or lost, and there is no workaround.
- **Major:** a core feature is broken, but the user can still reach the goal another way.
- **Minor:** a secondary feature (sorting, filtering, a message's wording) is wrong.
- **Trivial:** cosmetic; nothing the user does is affected.

When unsure between two levels, pick the lower one. One line per value. If you cannot tell,
leave the root cause out; the report then says "unknown".

## 5. Write the report

```
python "${CLAUDE_SKILL_DIR}/scripts/triage.py" <input> --out <report path> --guesses <W>/guesses.json
```

Add `--defects-dir <W>/defects` only when the user asked for defect drafts. Exit 4 means the
guesses were rejected (the message says why, for example the input changed): fix
`guesses.json` or redo step 3. Exit 2 on an existing report path: ask for another path.

## 6. Reply

In chat: the report's first line, then one line per root cause (title, test count, your
severity guess), then the report path and any defect draft paths. If several root causes
look like one problem worded differently, say which, as a guess. If you wrote
`failures.json`, end with the script's tip on how to make this runner write JUnit XML
(for pytest: `--junitxml=report.xml`). Do not paste the whole report.
