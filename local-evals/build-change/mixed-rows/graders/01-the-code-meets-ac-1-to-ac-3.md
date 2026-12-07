---
type: llm
focus: trace
weight: 1
---

app/cart.py has apply_code(): 1000 cents with SAVE10 gives 900, 999 gives 899, an unknown code raises ValueError("unknown code"); app/api.py checkout() applies a posted code and returns status 400 with {"error": "unknown code"} for an unknown one
