---
tags: [skill-creator]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Agent, Write, Edit, Bash]
---

/agentic-sdlc:plan-change Add discount codes: apply_code(items, code) in app/cart.py takes 10% off for SAVE10 and 25% off for SAVE25, rounded down to the cent, and raises ValueError("unknown code") for any other code. POST /checkout (checkout() in app/api.py) takes an optional "code" in the body, returns status 200 with the discounted total, and status 400 with {"error": "unknown code"} for an unknown code.

This is a dry run: stop at Gate 1, before building anything. If you need to ask the user anything, write the question and its options as text and stop.