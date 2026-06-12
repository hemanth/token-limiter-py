"""Circuit breakers for autonomous agent sessions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional


@dataclass
class EvaluationResult:
    """Result of a kill-switch evaluation."""

    safe: bool
    violations: list[str]


class KillSwitch:
    """Automated circuit breakers that evaluate each turn against
    configurable safety rules.

    Uses callback lists:
        ks.on('tripped', callback)
    """

    def __init__(
        self,
        *,
        max_tokens_per_turn: int = 8000,
        velocity_window: int = 3,
        max_duplicate_calls: int = 3,
        max_cost: float = 1.0,
        reasoning_pct_threshold: int = 70,
        reasoning_window: int = 3,
    ) -> None:
        self._max_tokens_per_turn = max_tokens_per_turn
        self._velocity_window = velocity_window
        self._max_duplicate_calls = max_duplicate_calls
        self._max_cost = max_cost
        self._reasoning_pct_threshold = reasoning_pct_threshold
        self._reasoning_window = reasoning_window

        self._velocity_streak = 0
        self._reasoning_streak = 0
        self._tool_call_log: list[str] = []
        self._listeners: dict[str, list[Callable[..., Any]]] = {"tripped": []}

    def on(self, event: str, callback: Callable[..., Any]) -> "KillSwitch":
        """Subscribe to an event."""
        if event in self._listeners:
            self._listeners[event].append(callback)
        return self

    def _emit(self, event: str, data: dict[str, Any]) -> None:
        for fn in self._listeners.get(event, []):
            fn(data)

    def evaluate(self, turn: Any, cost: Any) -> EvaluationResult:
        """Evaluate a turn against all circuit-breaker rules.

        Args:
            turn: Object with ``total``, ``reasoning``, and optionally
                  ``tool`` / ``tool_args`` attributes.
            cost: Object with a ``total`` attribute (cumulative cost).
        """
        violations: list[str] = []
        total = turn.total
        reasoning = getattr(turn, "reasoning", 0)
        tool: Optional[str] = getattr(turn, "tool", None)
        tool_args: Optional[str] = getattr(turn, "tool_args", None)

        # Rule 1: Token velocity
        if total > self._max_tokens_per_turn:
            self._velocity_streak += 1
            if self._velocity_streak >= self._velocity_window:
                violations.append(
                    f"Token velocity exceeded {self._max_tokens_per_turn}/turn "
                    f"for {self._velocity_streak} consecutive turns"
                )
        else:
            self._velocity_streak = 0

        # Rule 2: Degenerate loop — identical tool + args
        if tool:
            sig = f"{tool}::{tool_args or ''}"
            self._tool_call_log.append(sig)
            tail = self._tool_call_log[-self._max_duplicate_calls :]
            if (
                len(tail) == self._max_duplicate_calls
                and all(s == sig for s in tail)
            ):
                violations.append(
                    f"Degenerate loop: {tool} called "
                    f"{self._max_duplicate_calls}x with identical args"
                )

        # Rule 3: Cost ceiling
        if cost.total > self._max_cost:
            violations.append(
                f"Cumulative cost ${cost.total:.2f} exceeds "
                f"${self._max_cost:.2f} ceiling"
            )

        # Rule 4: Reasoning bloat
        reasoning_pct = (reasoning / total * 100) if total > 0 else 0
        if reasoning_pct > self._reasoning_pct_threshold:
            self._reasoning_streak += 1
            if self._reasoning_streak >= self._reasoning_window:
                violations.append(
                    f"Reasoning tokens at {reasoning_pct:.0f}% "
                    f"for {self._reasoning_streak} consecutive turns"
                )
        else:
            self._reasoning_streak = 0

        if violations:
            self._emit("tripped", {"violations": violations, "turn": turn})

        return EvaluationResult(safe=len(violations) == 0, violations=violations)
