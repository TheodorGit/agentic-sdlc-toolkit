# agentic-sdlc-toolkit

A Claude Code plugin that turns Anthropic's documented Claude Code best practices into
working parts for an AI-driven software development lifecycle: agents that review plans
and changes, a verifier that proves results with command output, a skill that scores
any repository against the best practices, and hooks that enforce the rules a team
writes down.

> Status: work in progress. Every component is checked in a real
> session before it counts as done (see [docs/verification-log.md](docs/verification-log.md)).

The components, what each one does and the templates are listed in
[plugins/agentic-sdlc/README.md](plugins/agentic-sdlc/README.md). The lifecycle they serve,
with its three human gates, is [docs/AI_SDLC.md](docs/AI_SDLC.md).

## Install

```
claude plugin marketplace add TheodorGit/agentic-sdlc-toolkit
claude plugin install agentic-sdlc@agentic-sdlc-marketplace
```

## Work on the plugin

Start Claude Code in this repo with the plugin loaded from its folder, so the copy you are
editing is live:

```
claude --plugin-dir plugins/agentic-sdlc
```

Run `/reload-plugins` after each edit. If the plugin is also installed for your user, disable
that copy first or its hooks fire twice:

```
claude plugin disable agentic-sdlc@agentic-sdlc-marketplace
```

## Docs

Start at [docs/INDEX.md](docs/INDEX.md). The checklist the audit enforces, with a source
link for every item, is [docs/BEST_PRACTICES.md](docs/BEST_PRACTICES.md).

## License

MIT
