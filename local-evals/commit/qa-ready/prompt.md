---
tags: [skill-creator]
max_turns: 40
timeout_seconds: 1500
allowed_tools: [Read, Glob, Grep, Skill, Agent, Edit, Write, Bash]
---

/agentic-sdlc:commit change the greeting text

When asked "Run QA first?", the answer is "Run QA (separate session)". Stop at Gate 2 (the approval question) and do not commit. If you need to ask the user anything else, write the question as text and stop.
