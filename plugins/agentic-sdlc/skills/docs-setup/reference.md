# docs-setup reference: doc formats and the flow prompt

## Flow doc: `docs/flows/<kebab-name>.md`

One file per user flow: something a role does from start to finish (sign in, create an order,
export a report). Name it after the action, in kebab case.

```markdown
# <Flow title>

<One or two sentences: who does what, and the outcome.>

## Roles
- <Role>: <what this role can do in the flow, and how access is checked>.

## Steps
1. <What the user sees or does, then what the system does. Exact labels and messages in quotes.>

## Files
- `server/app/routes/orders.py`
- `server/app/models/*.py`
- `client/src/pages/orders/`

## API calls
`POST /api/orders`
- Body, success response, error responses with their status codes and messages.

## Data touched
- <table or store>: <read / written, which fields matter>.

## Known limits
- <What the flow does not handle, or behaves oddly on.>
```

Rules:
- `## Files` is read by a script (`scripts/docs_check.py`), so it is strict. One bullet per path,
  the path in backticks, repo-relative with forward slashes. A path ending in `/` covers everything
  under it; a path with `*` is a glob (`*` also matches `/`). Backticks in this section hold paths
  only: describe a file in plain words after the path ("login and logout"), never with backticked
  function names, which the script would read as paths. List the files a change to the flow would
  touch, not every import.
- Files every flow passes through (route mounting, the app's route table, a shared page shell)
  are described in `architecture.md`, not listed in any flow's `## Files`. Listed in many flows,
  a change to them passes the check as soon as any one of those docs is staged, which ties it to
  no flow in particular. The trade-off: `scripts/docs_check.py` does not check those files.
- Leave out `## API calls` when the flow has none. Keep the other headings, writing "None" if empty.
- Write what the code does now. Mark anything you inferred but did not see in the code
  "(unverified)", for example runtime behaviour you did not run.
- Link other docs relatively: `[architecture](../architecture.md)`, `[sign-in](sign-in.md)`.

## `docs/architecture.md`

The structure the flows share, not their behaviour: what the app is (one paragraph), repo layout
(a short tree with one line per folder), stack, data model (main tables and relations), auth and
roles, conventions the code follows (layering, response shape, error handling, config), and how to
run and test it. Link to `flows/` for behaviour. No duplicated flow steps.

## Docs index

Use the existing `docs/INDEX.md` or `docs/README.md` if there is one; add rows or bullets in its
style. Otherwise create `docs/README.md`:

```markdown
# Docs

- [architecture.md](architecture.md): <what it covers>.
- [design-brief.md](design-brief.md): <only if written>.
- [flows/<name>.md](flows/<name>.md): <one line: who does what>.
```

## `docs/design-brief.md` (only for an app with a UI)

UI direction for people and agents building screens: principles, layout patterns, component usage,
copy tone, loading / empty / error states, accessibility. It points to where design values live (a
tokens file, a theme config) and copies no values: the code is the source of truth. After the
first draft, agents change it only when the human asks; the docs-updater does not touch it.

## Prompt for each flow's Explore subagent

Send one per flow, all in one message so they run in parallel. Fill in the angle brackets.

```
Document one user flow of the repository at <repo root>: "<flow name>": <one-line description>.
Roles involved: <roles>. Start from: <entry points you found, e.g. route file, page component>.
Read the code; do not run anything and do not edit files. Return, citing a repo-relative path
for every claim:
1. Roles: who can do this and how access is checked.
2. Steps: what the user sees and does, and what the system does, with exact UI labels and
   messages quoted from the code.
3. Files: every repo-relative path a change to this flow would touch (forward slashes).
4. API calls: method, path, request body, responses with status codes and messages.
5. Data touched: tables or stores read and written.
6. Known limits: missing checks, odd behaviour, anything you could not confirm (say
   "unverified").
Keep it under 500 words.
```
