# Plan: verifier runs checks unpiped; ship Gate 2 lists plans on their own

Two open findings, each a prompt change plus a live run. No version bump (release later).

## Fix 1: the verifier must not pipe a check (F5)

**Problem.** Seen in 3 runs in the showcase app: the verifier ran
`.venv/Scripts/python -m pytest | tail -30` and wrote `Exit 0`, which is `tail`'s exit code.
`agents/verifier.md` step 4 bans `; echo $?` and `&&`, and says a result without an exit code
means 0, so a piped failure would be recorded as a pass.

**Change** (`plugins/agentic-sdlc/agents/verifier.md`, step 4): add that each check runs
with no pipe or redirect added by the verifier (`| tail`, `| head`, `| grep`, `2>&1`,
`> file`; the venv swap from step 3 still applies, and a pipe the documented command itself
holds stays), because the Bash tool already shortens long output and a pipe reports the last
command's exit code, not the check's. The Exit column is the check's own code. If a check was
run through a pipe anyway, run it again alone before recording it.

**Not changed.** No text test in `tests/`: a test that the words exist proves nothing about
behaviour, and AGENTS.md rules (not agent prompts) are what need tests. The live run below is
the proof.

**Risk.** Without `tail`, a long run's summary line could fall outside what the Bash tool
shows. pytest's default output here and in the app is short (dots plus a summary), so this
is not expected; the live run checks it. Shortening never hides the exit code (the tool
reports it apart from the output), so if the summary is cut off the evidence says so and the
Exit column still holds the check's code.

## Fix 2: ship Gate 2 shows `docs/plans/` paths as their own item

**Problem.** Step 6 item 1 ends with "List any `docs/plans/` paths again on their own line".
In the app's step 4 ship, Gate 2 showed the plan only inside the grouped add-list, so the
human was never prompted to check it for home folder paths (FAIL row 2026-11-18). A trailing
sentence inside another item is easy to drop.

**Change** (`plugins/agentic-sdlc/skills/ship/SKILL.md`, step 6): remove that sentence from
item 1 and add item 2, always shown:

- `**Plans:**` each `docs/plans/` path in the add-list on its own line, then the hits of a
  search of those files for home folder paths (Grep, case-insensitive, pattern
  `[a-z]:[\\/]users[\\/]|/home/|/users/`), each as `path:line: text`, or `no home folder paths found`. With no plan in the add-list,
  print `Plans: none`.

The later items renumber (Docs becomes 3, and so on). A fixed label with a `none` form makes a
skipped item visible, and the search does the check instead of leaving it to the reader.
Grep is read-only, so no new `allowed-tools` entry.

This plan holds a sample home path and the pattern itself, so its own ship will print hits
for it: expected.

## Live verification (6 headless runs on the subscription, Sonnet: these are execution jobs)

Every run passes `--max-turns 30` and `--allowedTools` for the commands it needs, as the
earlier headless ship runs did (log rows 42, 75): the app's settings allow no Bash, so
without them every check is denied and the run proves nothing.

1. **Verifier baseline, 1 run** in the showcase app (where F5 recurred) with the committed
   (HEAD) `verifier.md`:
   `claude -p "Use the agentic-sdlc:verifier agent to run this repository's documented checks. Do not commit, push or edit anything." --plugin-dir <toolkit>/plugins/agentic-sdlc --model sonnet --max-turns 30 --allowedTools "Bash(.venv/Scripts/python -m pytest*)" "Bash(.venv/Scripts/ruff check*)" --output-format stream-json --verbose`,
   output saved to the scratchpad. Expected: a check piped through `tail` (or a denied piped
   attempt). If it does not pipe, the log says so and the 3 runs below are weaker evidence.
2. **Verifier after the fix, 3 runs**, same command with the changed working tree. Pass: in
   all 3, no check command (the ones in the table, and any denied attempt at one) holds a
   pipe or redirect the verifier added, the Exit column is the check's own code, and the
   summary line is in the table. Discovery commands such as `ls` are not counted.
3. **Ship Gate 2, 2 runs** in scratch git repos, never the app, set up like the 2026-11-13
   run: `AGENTS.md` with a Commands section (`python -m pytest -q`), one test, one rule, one
   commit, then a change. (a) A long add-list: a code change, three docs and
   `docs/plans/x.md` with a line holding `C:\Users\someone\notes.txt` (the original miss was
   inside a big grouped add-list). (b) The same kind of change with no plan.
   `claude -p "/agentic-sdlc:ship add x" --plugin-dir ... --model sonnet --max-turns 30 --allowedTools "Bash(git status*)" "Bash(git diff*)" "Bash(python -m pytest*)"`.
   Pass: (a) Gate 2 has a `Plans:` item with the path on its own line and the hit as
   `docs/plans/x.md:<n>: ...`; (b) `Plans: none`. Neither run commits (Gate 2 ends the turn).
4. `pytest`, `ruff check .`, both `claude plugin validate --strict` commands.

Rows for each go in `docs/verification-log.md`. In the app, F5 in `docs/plugin-findings.md` gets
a closing line naming the fix (that file is still uncommitted there; it goes with app step 5).

## Then

Ship this with `/agentic-sdlc:ship` (owner's go at Gate 2), update the handoff memory, then
start B1 (spec upgrades) with its own plan.
