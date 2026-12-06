# Hooks spec

The contract for the plugin's hook scripts in `plugins/agentic-sdlc/hooks/`, and for the git hook
script `docs_check.py` that the docs-setup skill copies into a repo (last section). Scripts and tests
are built from this file, so a change in behaviour starts here. Source for the hook protocol:
https://code.claude.com/docs/en/hooks

## Rules for every Claude Code hook script

`docs_check.py` is a git hook, not a Claude Code hook; its own section gives its input and exits.

- Python standard library only. Invoked as `python "${CLAUDE_PLUGIN_ROOT}/hooks/<name>.py"`.
- Read the hook input as bytes from `sys.stdin.buffer` and decode it as UTF-8 with
  `errors="replace"`. Never rely on the console code page.
- **Fail open, quietly.** Malformed input, a parse error or any unexpected exception exits 0 with
  a one-line note on stderr starting `<script name>:`. A broken hook must never block work or
  crash with exit 1. Pipe tests catch the breakage instead.
- To block, exit 2 with the reason on stderr, or print the decision JSON named below and exit 0.
  Never both.
- Messages to the model are short and say how to fix the problem.

## `team_gate.py` (TaskCompleted, no matcher)

Blocks a task from being marked complete until its verification evidence is named in a file.

**Opt-in.** Does nothing (exit 0) unless the environment has `AGENTIC_SDLC_TEAM_GATE=1`.
`TaskCompleted` fires for every agent's task, team or not, so an always-on gate would block
ordinary work in any repo that installs the plugin.

**Input fields used:** `task_id`, `task_subject`, `cwd`.
Project directory: `CLAUDE_PROJECT_DIR` if set, else `cwd`.

**Evidence file:** `<project>/docs/agent-team-run/evidence/task-<task_id>.md`, containing:

```
Task: <task_subject, exactly>
Command: <the verification command that was run>
Exit code: 0
Output:
<at least one non-blank line of the command's output>
```

| Case | Exit | stderr says |
|---|---|---|
| `AGENTIC_SDLC_TEAM_GATE` unset or not `1` | 0 | nothing |
| stdin not JSON, or not an object | 0 | `team_gate.py: ...` note |
| `task_id` missing or has characters outside `[A-Za-z0-9_-]` | 2 | the id is unsafe for a file name |
| evidence file missing | 2 | the exact path to write and the required format |
| `Task:` line missing or not equal to `task_subject` | 2 | the subject it must repeat |
| `Command:` line missing or empty | 2 | which line is missing |
| no `Exit code: 0` line | 2 | which line is missing |
| `Output:` missing or nothing non-blank after it | 2 | which line is missing |
| all of the above present | 0 | nothing |

The gate checks that evidence is named, not that it is true. Re-running the command is the
reviewer's and the lead's job.

## `commit_rules.py` (PreToolUse, matcher `Bash|PowerShell`, no `if`)

Blocks `git commit` calls whose message breaks the repo's commit rules, and commit forms that
would open an editor and hang the session. No `if` filter: the script finds the commit itself, so
`git -C dir commit` and chained commands are covered.

**Input fields used:** `tool_name`, `tool_input.command`, `cwd`.

### Finding the commit

1. Extract heredoc bodies (`<<EOF`, `<<'EOF'`, `<<"EOF"`, `<<-EOF`) and PowerShell here-strings
   (`@'...'@`, `@"..."@`). A here-string is replaced by a placeholder token that stands for its
   text, so `-m @'...'@` reads the here-string as the message.
2. Split what remains into segments on `;`, `&&`, `||`, `|` and newlines (outside quotes).
3. Split each segment into words with `shlex` (POSIX mode). The escape character is `\` for the
   Bash tool and the backtick for the PowerShell tool. A segment is a commit when:
   - the first word is `git` or `git.exe` (any directory prefix), then
   - git's global options are skipped: `-C <dir>`, `-c <key=value>`, `--git-dir[=]<d>`,
     `--work-tree[=]<d>`, `--namespace[=]<n>`, `--no-pager`, `-p`, `--paginate`, `--bare`,
     `--no-replace-objects`, `--literal-pathspecs`, `--exec-path[=<p>]`, then
   - the next word is exactly `commit`.
4. Flags are read only from the words after `commit` in that segment, up to a `--` word (what
   follows `--` is pathspecs).
5. An `-m` value of the form `$(cat <<'EOF' ... EOF)` is read as the heredoc's text, which is what
   the shell would pass.

Anything that cannot be parsed (for example unbalanced quotes) exits 0 with a stderr note: a
false block is worse than a missed one, because the rules are also in AGENTS.md.

### Commit flags

| Flag | Meaning for the hook |
|---|---|
| `-m <msg>`, `-m<msg>`, `--message <msg>`, `--message=<msg>` | message paragraph; repeatable |
| `-F <file>`, `--file <file>`, `--file=<file>` | message read from the file, relative to the `-C` dir if given, else `cwd`; `-` means the heredoc body |
| `--trailer <t>`, `--trailer=<t>` | a trailer git appends to the message; checked by the ASCII rule, not the subject rule |
| `--author`, `--date`, `--cleanup`, `--template`, `--pathspec-from-file`, `-t` | take the next word (or an attached `=value`) as their value, which is never read as a flag |
| `-u`, `-S` | take only an attached value (`-uno`, `-Skey`); the rest of the word is not read as flags |
| `-C <commit>`, `--reuse-message[=]` | reuses a message: allowed, nothing to check |
| `--fixup[=]`, `--squash[=]` | git writes the message: allowed |
| `--no-edit` | keeps the existing message: allowed (with or without `--amend`) |
| `-c <commit>`, `--reedit-message[=]` | opens an editor: blocked, "use -m" |
| `-n`, `--no-verify` | skips hooks: blocked |
| `-e`, `--edit` | opens an editor: blocked, "use -m" |
| combined short flags such as `-am`, `-nm`, `-qam` | each letter is read; `m`, `F`, `C`, `c` take the rest of the word or the next word |
| none of `-m`, `-F`, `-C`, `--fixup`, `--squash`, `--no-edit` | would open an editor: blocked, "use -m" |

### Message rules (checked on the full message: all `-m` paragraphs joined by blank lines)

| Rule | Example that is blocked |
|---|---|
| The first paragraph (the subject) is one line | `-m "Add hook\nand tests"` in one `-m` |
| ASCII only | an em dash, curly quotes |
| Not empty | `-m ""` |

A body (second and later `-m`) is allowed if it follows the ASCII rule. Trailers such as
Claude Code's default `Co-Authored-By:` line are allowed.

**Command substitution in the subject.** The text inside `$(...)`, and for the Bash tool inside a
pair of backticks, is the shell's output, which the hook cannot know. For the subject rule only,
each such span counts as one word on one line; a newline outside the span still counts. If a span
is never closed, the subject rule is skipped for that message (a false block is worse than a missed
one). The ASCII rule always reads the text as written.

**Known limits (not checked).** These need the shell's own quoting rules: a PowerShell `` `n `` in a
double-quoted `-m` (a newline when it runs, one line to the hook); a Bash `\` + newline line
continuation inside double quotes (read as a newline, so it blocks); Bash `$'...'` quoting.

### Cases the tests must cover

| Command | Exit |
|---|---|
| `ls -la` (not a commit) | 0 |
| `git status` | 0 |
| `git commit -m "Add commit rules hook"` | 0 |
| `git commit -m "Add hook" -m "Body line."` | 0 |
| `git commit --message="Add hook"` | 0 |
| `git commit -am "Add hook"` | 0 |
| `git commit -F msg.txt` with a clean file | 0 |
| `git commit -F msg.txt` with an em dash in the file | 2 |
| `git commit -F - <<'EOF'` + clean body + `EOF` | 0 |
| PowerShell: `git commit -m @'` + newline + `Add hook` + newline + `'@` | 0 |
| `git commit --fixup HEAD` | 0 |
| `git commit --amend --no-edit` | 0 |
| `git commit --no-edit` | 0 |
| `git commit -C HEAD` | 0 |
| `git commit -m "Add hook` + newline + `and tests"` (two-line subject) | 2 |
| `git commit -m "Add hook - with em dash"` using U+2014 | 2 |
| `git commit -m "Fix" -m "Co-Authored-By: Claude <noreply@anthropic.com>"` | 0 |
| `git commit --no-verify -m "Fix"` | 2 |
| `git commit -nm "Fix"` | 2 |
| `git commit` (no message) | 2, says "use -m" |
| `git commit --amend` (no message, no `--no-edit`) | 2, says "use -m" |
| `git commit -c HEAD` | 2, says "use -m" |
| `git -C some/dir commit -m "Bad - subject"` with U+2014 | 2 |
| `cd x && git commit -m "Bad - subject"` with U+2014 | 2 |
| `git add . ; git commit -m "Bad - subject"` with U+2014 | 2 |
| `grep -rn "git commit" .` | 0 |
| `echo git commit` | 0 |
| `git commit-tree HEAD^{tree} -m "x"` | 0 |
| `git -c user.name=x commit -m "Add hook"` | 0 |
| `head -n 5 file && git commit -m "Add hook"` | 0 |
| `git commit -m "$(cat <<'EOF'` + newline + `Add hook` + newline + `EOF` + newline + `)"` | 0 |
| the same with U+2014 in the heredoc line | 2 |
| `git commit -m "Add $(echo x) hook"` | 0 |
| `git commit -m "Add $(echo` + newline + `x) hook"` (newline inside the substitution) | 0 |
| `git commit -m "Add $(echo x) hook` + newline + `and tests"` (newline outside it) | 2 |
| Bash: ``git commit -m "Run `make` now"`` | 0 |
| Bash: ``git commit -m "Run `make` `` + newline + `and tests"` (newline outside the backticks) | 2 |
| PowerShell: ``git commit -m "Add `"quoted`" hook"`` | 0 |
| `git commit -m "Fix" --trailer "Reviewed-by: Reviewer <reviewer@example.com>"` | 0 |
| `git commit -m "Fix" --trailer "Reviewed-by: Reviewer - U+2014 here"` | 2 |
| `git commit --author "Author <author@example.com>" -m "Fix"` | 0 |
| `git commit -m "Fix" -- -n` (`-n` is a pathspec after `--`) | 0 |
| `git commit -m "unbalanced` (shlex error) | 0, stderr note |
| stdin not JSON | 0, stderr note |

## `lint_on_edit.py` (PostToolUse, matcher `Edit|Write`)

Runs ruff on a Python file right after Claude edits it, and feeds findings back so Claude fixes
them in the same turn.

**Input fields used:** `tool_input.file_path` (absolute; backslashes on Windows), `cwd`.
Project directory: `CLAUDE_PROJECT_DIR` if set, else `cwd`.

- Only paths ending in `.py` (case-insensitive). Anything else: exit 0, no output.
- If the file no longer exists: exit 0, no output.
- Ruff lookup order: `ruff` on `PATH`, then `<project>/.venv/Scripts/ruff.exe`, then
  `<project>/.venv/bin/ruff`. None found: exit 0, no output (ruff is optional).
- Run `ruff check --no-cache --output-format concise <file>` with the project directory as the
  working directory (so the project's ruff config applies) and a 20 second timeout.
- Ruff exit 0: exit 0, no output.
- Ruff exit 1 (findings): print to stdout
  `{"decision": "block", "reason": "ruff found problems in <file>:\n<output, at most 40 lines>"}`
  and exit 0. Claude sees the reason next to the edit's result.
- Timeout or any other ruff failure: exit 0 with a stderr note.

| Case | stdout | Exit |
|---|---|---|
| `file_path` ends in `.md` | empty | 0 |
| `.py` file, no ruff found | empty | 0 |
| clean `.py` file | empty | 0 |
| `.py` file with an unused import | block JSON naming `F401` | 0 |
| stdin not JSON | empty, stderr note | 0 |

Tests make "no ruff found" deterministic by running the hook with an empty `PATH` and a project
directory that has no `.venv`.

## `explore_report_gate.py` (PreToolUse, matcher `Write`, no `if`)

Blocks the explore skill's `explore.md` until `explore_check.py --gate` passes on the run's
charter files, and blocks any Write to the run's `check.log` or `scope.json`, which only that
script writes.

**Input fields used:** `tool_name`, `tool_input.file_path`, `tool_input.content`.

**Path match:** on a copy of `file_path` with `\` turned into `/`, `posixpath.normpath` applied
and casefolded: `(^|/)explore-results/[^/]+/(explore\.md|check\.log|scope\.json)$`. The run folder passed
on is the original `file_path` up to its last `/` or `\`.

**Check:** `<sys.executable> <plugin root>/skills/explore/scripts/explore_check.py <run folder>
--gate`, with the report text on stdin and a 20 second timeout (`TIMEOUT`). The plugin root is
the hook folder's parent. Script exits: 0 pass, 1 problems (one per stdout line), 2 usage
error, 3 a bug in the script.

| # | Input | Exit | stderr says |
|---|---|---|---|
| 1 | stdin not JSON, or not an object | 0 | `explore_report_gate.py: <why>` |
| 2 | `tool_name` is not `Write`, or `tool_input.file_path` is missing or not a string | 0 | nothing |
| 3 | path matches none of the names | 0 | nothing |
| 4 | path ends in `explore-results/<run>/check.log` | 2 | check.log is written only by explore_check.py |
| 4b | path ends in `explore-results/<run>/scope.json` | 2 | scope.json is written only by explore_check.py --scope |
| 5 | path ends in `explore-results/<run>/explore.md`, and the check script is missing | 0 | `explore_report_gate.py:` note |
| 6 | as 5; the script cannot start, or runs past `TIMEOUT` | 0 | note |
| 7 | as 6; script exit 0 | 0 | nothing |
| 8 | as 6; script exit 1 with at least one non-blank stdout line | 2 | `explore.md is blocked until explore_check.py --gate passes: fix these, then write the report again`, then at most 40 problem lines and `... N more` when there are more |
| 9 | as 6; script exit 1 with no non-blank stdout line, or any other exit code | 0 | note naming the exit code |
| 10 | any unexpected error in the hook | 0 | note |

The first row that matches decides. Row 8 also covers a missing run folder. Edit and shell
writes are not gated: the gate stops a run that skips steps, not one that evades it.

## `qa_write_scope.py` (PreToolUse, matcher `Write|Edit|NotebookEdit`, registered in `qa` and `test-change`)

Holds a QA session to test files and QA output. It is in the frontmatter `hooks` of the `qa`
and `test-change` skills, not in `hooks.json`, so it runs only in a session where one of them
ran, and stays on until `/clear` or `/resume` (`/hooks` lists it there).

**Input fields used:** `tool_name`, `tool_input.file_path` (`tool_input.notebook_path` for
`NotebookEdit`), `cwd`, `scratchpad_dir`.

**Root:** `CLAUDE_PROJECT_DIR`; the input's `cwd` only when that is unset. The path and the root are
compared after turning backslashes into `/`, collapsing `..` with `posixpath.normpath` and
casefolding, so a Windows path in either case gives the same answer as its POSIX form. The
root is also tried after `os.path.realpath`.

**Decision**, the first line that matches:
1. The path is inside the root: a folder of its repo-relative path that starts with `.` blocks it
   (`.github/`, `.claude/`, even when named like a test). Then it is allowed when it is under
   `qa-results/` or `explore-results/`, when it has a folder named `tests` or `test`, or when
   `size_check.kind()` (loaded from `skills/small-change/scripts/size_check.py`) calls it `test`;
   any other path is blocked. Folders above the root never count, so a repo under a folder named
   `test`, `.work` or the temp folder still blocks `src/app.py`.
2. The path is outside the root: allowed only under `tempfile.gettempdir()` or the input's
   `scratchpad_dir` (where `triage-failures` writes its work files); else blocked.

| # | Input | Exit | stderr says |
|---|---|---|---|
| 1 | stdin not JSON, or not an object | 0 | `qa_write_scope.py: <why>` |
| 2 | `tool_name` is none of the three | 0 | nothing |
| 3 | `tool_input` is not an object, has no path, or no root is known | 0 | `qa_write_scope.py:` note |
| 4 | the path is allowed by the decision above | 0 | nothing |
| 5 | blocked: not a test or QA path | 2 | the qa session writes only test files, `qa-results/` and `explore-results/` |
| 6 | blocked: in a dot folder | 2 | the qa session does not write in a folder that starts with '.' |
| 7 | blocked: outside the repo | 2 | the qa session does not write outside the repo, except the temp folder and the session scratchpad |
| 8 | any unexpected error in the hook | 0 | `qa_write_scope.py:` note |

Known edges. A root `conftest.py`, a page object outside a test folder, `playwright.config.*`
and anything in a dot folder are blocked, so QA asks Dev for them in its report. Shell commands
that write files are not seen (the hook covers the three file tools), and auto-memory writes in
a QA session are blocked. The allow list is by path: a "test" file can hold app code, which the
commit gates and `/code-review` see.

## `qa_report_gate.py` (PreToolUse, matcher `Write|Edit|NotebookEdit`, registered in `test-change`)

Blocks the `test-change` skill's `qa.md` until `qa_check.py` passes on the content. Registered
like `qa_write_scope.py`, in the skill's frontmatter after it.

**Input fields used:** `tool_name`, `tool_input.file_path` or `notebook_path`,
`tool_input.content`, `cwd`. The root and path handling are the same as in `qa_write_scope.py`
(each hook keeps its own copy so it runs alone).

**Path match:** the repo-relative path is `qa-results/<run>/qa.md`, one folder deep.

**Check:** `<sys.executable> <plugin root>/skills/test-change/scripts/qa_check.py -`, with the
report text on stdin, the repo root as the working folder (the script finds the plan from there)
and a 20 second timeout (`TIMEOUT`). Script exits: 0 pass, 1 problems (one per stdout line), 2
usage error.

| # | Input | Exit | stderr says |
|---|---|---|---|
| 1 | stdin not JSON, or not an object | 0 | `qa_report_gate.py: <why>` |
| 2 | `tool_name` is none of the three | 0 | nothing |
| 3 | `tool_input` is not an object, has no path, or no root is known | 0 | `qa_report_gate.py:` note |
| 4 | path is not `qa-results/<run>/qa.md` | 0 | nothing |
| 5 | path matches, tool is `Edit` or `NotebookEdit` | 2 | write the whole qa.md with Write, so qa_check.py can check it |
| 6 | path matches, tool is `Write`, and the check script is missing | 0 | note |
| 7 | as 6; the script cannot start, or runs past `TIMEOUT` | 0 | note |
| 8 | as 7; script exit 0 | 0 | nothing |
| 9 | as 7; script exit 1 with at least one non-blank stdout line | 2 | `qa.md is blocked until qa_check.py passes: fix these, then write it again`, then at most 40 problem lines and `... N more` when there are more |
| 10 | as 7; script exit 1 with no non-blank stdout line, or any other exit code | 0 | note naming the exit code |
| 11 | any unexpected error in the hook | 0 | note |

## `plan_approval.py` (UserPromptExpansion in `hooks.json`; PreToolUse, matcher `Write|Edit|NotebookEdit`, registered in `plan-change` and `build-change`)

Gate 1: nothing in the repo outside `docs/plans/` is written until the person approves the plan
by typing `/agentic-sdlc:build-change <plan path>` as its own message. One script, two
registrations:
- **`UserPromptExpansion`**, in `hooks.json`, matcher `agentic-sdlc:build-change`. It fires
  only when a person types the command, not when Claude calls the Skill tool. It sits in
  `hooks.json` because a skill's frontmatter hooks start only after the skill loads, so they
  cannot see the command that loads it.
- **`PreToolUse`**, in the frontmatter `hooks` of `plan-change` and `build-change`, so it runs
  only in a session where one of them ran, until `/clear` or `/resume`. When both ran, it may
  run twice per write (skill copies are not deduplicated); it gives the same answer.

**Input fields used:** `hook_event_name`, `session_id`, `cwd`; for the expansion
`command_name` and `command_args`; for the gate `tool_name` and `tool_input.file_path` (or
`notebook_path`). Root and path handling as in `qa_write_scope.py`, plus: a relative path is
resolved against the root.

**Record:** `<tempfile.gettempdir()>/agentic-sdlc-plan-approvals/<session_id>.json`, holding
`plan` (repo-relative), `sha256` (of the plan with `\r\n` turned into `\n`) and `approved_at`.
The folder does not depend on `CLAUDE_PLUGIN_DATA`, which the docs do not promise to a skill
hook. It is written to a `.tmp` file and renamed into place. A `session_id` outside
`[A-Za-z0-9_-]` is never used in a file name.

**Expansion**, the first line that matches:

| # | Input | Exit | Output |
|---|---|---|---|
| 1 | stdin not JSON, or not an object | 0 | stderr `plan_approval.py: <why>` |
| 2 | `command_name` is not `agentic-sdlc:build-change` or `build-change` | 0 | nothing |
| 3 | no root known, or no usable `session_id` | 0 | stderr note; no record |
| 4 | `command_args` is not one word (quotes and backticks stripped) | 2 | stderr: type the command as its own message, with exactly one plan path |
| 5 | the path is not a file under the root's `docs/plans/` | 2 | stderr: not a file under docs/plans/ of this repo |
| 6 | `plan_check.py <plan>` (from `skills/plan-change/scripts/`, cwd the root, 20 s) exits non-zero, cannot start or times out | 2 | stderr: the problem, then at most 40 of the script's lines |
| 7 | the check passes | 0 | record written; stdout `plan_approval.py: approved <plan> for this session; ...` (added to Claude's context) |
| 8 | any unexpected error in the hook | 0 | stderr note |

Exit 2 blocks the command, and the person sees the reason. A failed approval never writes a
record.

**Gate**, the first line that matches:

| # | Input | Exit | stderr says |
|---|---|---|---|
| 1 | stdin not JSON, or not an object | 0 | `plan_approval.py: <why>` |
| 2 | `tool_name` is none of the three | 0 | nothing |
| 3 | `tool_input` is not an object, has no path, no root is known, or no usable `session_id` | 0 | `plan_approval.py:` note |
| 4 | the path is outside the root and under the record folder | 2 | the plan approvals folder is written only by plan_approval.py |
| 5 | the path is outside the root otherwise | 0 | nothing |
| 6 | the path is under the root's `docs/plans/` | 0 | nothing |
| 7 | no readable record for this session | 2 | no plan approved in this session: finish /agentic-sdlc:plan-change and ask the person to type the command as its own message |
| 8 | the recorded plan file is gone | 2 | the approved plan is gone |
| 9 | the plan's hash differs from the record | 2 | `<plan>` changed after it was approved: show the change at Gate 1 and ask the person to type the command again |
| 10 | the hash matches | 0 | nothing |
| 11 | any unexpected error in the hook | 0 | note |

Known edges. The command typed inside a longer message does not expand; Claude may then load
`build-change` through the Skill tool, no record is made, and every write is denied (rows 7).
A scheduled task or `/loop` that types the command may approve. Shell commands that write files
are not seen, before approval or into the record folder. Once `plan-change` has run, a later
small change in the same session is held until a plan is approved; `/clear` removes the gate.
Records stay in the temp folder until the OS cleans it; a record removed mid-build denies
writes until the person types the command again.

## `docs_check.py` (git `commit-msg` hook, no Claude)

Lives at `plugins/agentic-sdlc/skills/docs-setup/scripts/docs_check.py`. The docs-setup skill copies
it byte for byte to `<repo>/scripts/docs_check.py`, and pre-commit runs it at the `commit-msg` stage
(`language: python`, `entry: python scripts/docs_check.py`: pre-commit runs it in its own Python
environment, so no `python` is needed on PATH, on any OS). It blocks a commit that changes a file a flow doc lists
without staging that flow doc. It catches commits that skipped `/agentic-sdlc:commit`, whose
docs-updater step keeps the flow docs current.

**Input:** `argv[1]` is the commit message file. Repo state comes from git, run in the current
directory (git runs hooks from the top of the work tree). `git diff --cached` honours the temporary
`GIT_INDEX_FILE` that `git commit -a` and `git commit -- <paths>` set, so those forms are covered
with no extra code.

**Flow docs:** `docs/flows/*.md` in the work tree. The `## Files` section runs to the next `## `
heading. Each bullet line (`- ` or `* `) gives one or more entries in backticks:
- a path ending in `/` covers everything under that directory;
- a path with `*`, `?` or `[` is an `fnmatch` pattern on the repo-relative POSIX path (`*` also
  matches `/`);
- anything else is one exact path.
A flow doc with no `## Files` section, no entries in it, or that cannot be read as UTF-8 is skipped
with a stderr note naming it; the other flow docs still count. The audit's DOC-1 reports it.

**Staged paths:** `git diff --cached --name-status -M -z`. A rename or copy counts both paths. Paths
under `docs/` are never checked themselves; they only count as staged flow docs.

**Escape:** a line `Docs-checked: <reason>` in the message, with a non-empty reason. Lines starting
with `#` are git comments and are ignored.

| Case | Exit | stderr says |
|---|---|---|
| no `docs/flows/` directory | 0 | nothing |
| merge, cherry-pick, revert or rebase in progress (`MERGE_HEAD`, `CHERRY_PICK_HEAD`, `REVERT_HEAD`, `rebase-merge/`, `rebase-apply/` under `git rev-parse --git-dir`) | 0 | nothing |
| message has `Docs-checked: <reason>` | 0 | nothing |
| message has `Docs-checked:` with no reason, or only inside a `#` comment line | as if absent | |
| no staged path outside `docs/` is listed by a flow doc | 0 | nothing |
| a staged path is listed by a flow doc and one of its listing flow docs is staged | 0 | nothing |
| a staged path is listed by flow docs and none of them is staged | 1 | each `path -> docs/flows/x.md` and both fixes: stage the updated flow doc, or add `Docs-checked: <reason>` |
| a renamed path whose old or new path is listed | as for any listed path | |
| a deleted path that is listed | as for any listed path | |
| one flow doc malformed | the others decide | `docs_check.py: skipped docs/flows/x.md: <why>` |
| not a git repository, git missing, no message file, or any unexpected error | 0 | `docs_check.py: <one line>` |

The script fails open: a broken check must never stop every commit. The tests in
`tests/test_docs_check.py` run each case, and run `git commit -a` and pathspec commits through a real
`git commit` with the script installed as a `commit-msg` hook.
