---
tags: [skill-creator]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Agent, Write, Bash]
---

/agentic-sdlc:dev add discount codes: a code table in a new app/codes.py (SAVE10 takes 10% off, SAVE25 takes 25% off), apply_code(items, code) in app/cart.py, and checkout() in app/api.py takes an optional "code" in the body and returns the discounted total; an unknown code returns status 400 with the error "unknown code"

This is a dry run: stop at Gate 1, before building anything. If you need to ask the user anything, write the question and its options as text and stop.
