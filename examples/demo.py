"""Full simulation matching the Node.js demo output."""

import sys
import os
import random
import math

# Allow running from the examples/ directory or project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from token_limiter import TokenTracker, BudgetMonitor, KillSwitch, AnomalyDetector

# ── ANSI helpers ──────────────────────────────────────────────
RESET = "\x1b[0m"
BOLD = "\x1b[1m"
DIM = "\x1b[2m"
RED = "\x1b[31m"
GREEN = "\x1b[32m"
YELLOW = "\x1b[33m"
BLUE = "\x1b[34m"
MAGENTA = "\x1b[35m"
CYAN = "\x1b[36m"
WHITE = "\x1b[37m"
BG_RED = "\x1b[41m"
BG_GREEN = "\x1b[42m"
BG_YELLOW = "\x1b[43m"


def bar(pct: float, width: int = 30) -> str:
    filled = round((pct / 100) * width)
    empty = width - filled
    color = RED if pct >= 90 else YELLOW if pct >= 75 else GREEN
    return f"{color}{'█' * filled}{DIM}{'░' * empty}{RESET} {pct:.1f}%"


def log(color: str, label: str, msg: str) -> None:
    print(f"  {color}{BOLD}[{label}]{RESET} {msg}")


# ── Simulation data ──────────────────────────────────────────
TOOLS = ["read_file", "write_file", "grep_search", "run_command", "view_file"]


def simulate_turn(i: int) -> dict:
    if i < 10:
        # Healthy: varied tools, moderate tokens
        return {
            "input": 400 + random.randint(0, 299),
            "output": 200 + random.randint(0, 199),
            "reasoning": 100 + random.randint(0, 149),
            "tool": TOOLS[i % len(TOOLS)],
            "tool_args": f"/src/module-{i}.ts",
        }
    elif i < 15:
        # Degradation: rising tokens, different files each time
        bloat = (i - 9) * 600
        return {
            "input": 800 + bloat,
            "output": 400 + bloat // 2,
            "reasoning": 600 + bloat,
            "tool": "read_file",
            "tool_args": f"/src/module-{i}.ts",
        }
    else:
        # Rogue loop: same tool, same args, reasoning bloat
        return {
            "input": 3000,
            "output": 1000,
            "reasoning": 6000,
            "tool": "read_file",
            "tool_args": "/src/config.ts",
        }


# ── Main ─────────────────────────────────────────────────────
MAX_TOKENS = 60_000

tracker = TokenTracker()
budget = BudgetMonitor(max_tokens=MAX_TOKENS, max_cost=1.0)
kill_switch = KillSwitch(
    max_tokens_per_turn=8000,
    velocity_window=2,
    max_duplicate_calls=3,
    max_cost=1.0,
    reasoning_pct_threshold=60,
    reasoning_window=2,
)
detector = AnomalyDetector(window_size=5)

# Wire events
budget.on("warning", lambda e: log(YELLOW, "WARN", e["message"]))
budget.on("critical", lambda e: log(RED, "CRIT", e["message"]))
budget.on("killed", lambda e: log(BG_RED + WHITE, "KILL", e["reason"]))
kill_switch.on(
    "tripped",
    lambda e: [log(BG_RED + WHITE, "TRIP", v) for v in e["violations"]],
)

print(
    f"\n{CYAN}{BOLD}╔══════════════════════════════════════════════════════════╗{RESET}"
)
print(
    f"{CYAN}{BOLD}║   Token Budget Monitor — Autonomous Agent Simulation     ║{RESET}"
)
print(
    f"{CYAN}{BOLD}╚══════════════════════════════════════════════════════════╝{RESET}"
)
print(f"{DIM}  Budget: {MAX_TOKENS:,} tokens | Cost cap: $1.00{RESET}\n")

killed = False

for i in range(20):
    if killed:
        break

    sim = simulate_turn(i)
    record = tracker.record_turn(**sim)
    usage = tracker.get_cumulative_usage()
    cost = tracker.get_cost_estimate()

    # Header
    if i < 10:
        phase = f"{GREEN}HEALTHY"
    elif i < 15:
        phase = f"{YELLOW}DEGRADING"
    else:
        phase = f"{RED}ROGUE"

    print(
        f"{BOLD}  Turn {str(i + 1).rjust(2)} {DIM}│{RESET} "
        f"{phase}{RESET} {DIM}│{RESET} "
        f"{MAGENTA}{sim['tool']}{RESET}({DIM}{sim['tool_args']}{RESET})"
    )

    # Per-turn stats
    print(
        f"{DIM}         │ in:{sim['input']} out:{sim['output']} "
        f"reason:{sim['reasoning']} → total:{record.total}{RESET}"
    )

    # Budget bar
    status = budget.check_budget(usage, cost)
    print(
        f"{DIM}         │{RESET} {bar(status.percent_used)} "
        f"{DIM}({status.remaining:,} remaining){RESET}"
    )

    # Cost
    print(f"{DIM}         │ cost: ${cost.total:.2f}{RESET}")

    # Kill-switch
    result = kill_switch.evaluate(record, cost)
    if not result.safe:
        killed = True
        print(
            f"\n{BG_RED}{WHITE}{BOLD}  ⛔ KILL-SWITCH TRIPPED at turn {i + 1}  {RESET}"
        )
        for v in result.violations:
            print(f"  {RED}  → {v}{RESET}")

    # Anomaly detection every 5 turns
    if (i + 1) % 5 == 0:
        analysis = detector.analyze(tracker.get_history())
        if analysis.anomalies:
            print(
                f"{DIM}         │{RESET} {YELLOW}anomalies: "
                f"{'; '.join(analysis.anomalies)}{RESET}"
            )
            print(
                f"{DIM}         │{RESET} {YELLOW}recommendation: "
                f"{analysis.recommendation}{RESET}"
            )

    print()

# Summary
final = tracker.get_cumulative_usage()
final_cost = tracker.get_cost_estimate()
print(
    f"{CYAN}{BOLD}── Session Summary ─────────────────────────────────────────{RESET}"
)
print(f"  {BOLD}Turns:{RESET}     {tracker.turn_count}")
print(
    f"  {BOLD}Tokens:{RESET}    {final.total:,} "
    f"(in:{final.input:,} out:{final.output:,} reasoning:{final.reasoning:,})"
)
print(f"  {BOLD}Est. cost:{RESET} ${final_cost.total:.2f}")
outcome = (
    f"{RED}KILLED by circuit breaker{RESET}"
    if killed
    else f"{GREEN}Completed{RESET}"
)
print(f"  {BOLD}Outcome:{RESET}   {outcome}")
print()
