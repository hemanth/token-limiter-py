"""Minimal usage example."""

import sys
import os
import random

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from token_limiter import token_limiter, from_raw

budget = token_limiter(
    max_tokens=100_000,
    max_cost=2.00,
    input_rate=0.00125,     # Gemini 2.5 Pro rates
    output_rate=0.01,
    reasoning_rate=0.0125,
)

budget.on("warning", lambda e: print(f"⚠️  {e['message']}"))
budget.on("tripped", lambda e: print(f"🔴 {e['violations']}"))

# Simulate your agent loop
for i in range(10):
    # Replace with real usage from your LLM provider:
    #   budget.record(from_openai(response))
    budget.record(from_raw(
        input=round(2000 + random.random() * 1000),
        output=round(500 + random.random() * 500),
        reasoning=round(1000 + random.random() * 2000),
    ))

    print(
        f"Turn {i + 1}: {budget.usage.total:,} tokens | "
        f"{(budget.usage.total / 100_000 * 100):.1f}% budget used"
    )

    if not budget.ok:
        print("Agent stopped —", budget.reason)
        break

print(f"\nTotal cost: ${budget.cost.total:.4f}")
