"""Budget monitoring with threshold alerts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class BudgetStatus:
    """Result of a budget check."""

    allowed: bool
    remaining: int
    percent_used: float
    alerts: list[str]


class BudgetMonitor:
    """Enforces token and cost budget ceilings with threshold alerts.

    Uses callback lists instead of EventEmitter:
        monitor.on('warning', callback)
    """

    def __init__(
        self,
        *,
        max_tokens: int,
        max_cost: float = 2.0,
        thresholds: list[int] | None = None,
    ) -> None:
        self._max_tokens = max_tokens
        self._max_cost = max_cost
        self._thresholds = sorted(thresholds or [50, 75, 90])
        self._fired: set[int] = set()
        self._listeners: dict[str, list[Callable[..., Any]]] = {
            "warning": [],
            "critical": [],
            "killed": [],
        }

    def on(self, event: str, callback: Callable[..., Any]) -> "BudgetMonitor":
        """Subscribe to an event."""
        if event in self._listeners:
            self._listeners[event].append(callback)
        return self

    def _emit(self, event: str, data: dict[str, Any]) -> None:
        for fn in self._listeners.get(event, []):
            fn(data)

    def check_budget(self, usage: Any, cost: Any) -> BudgetStatus:
        """Check current budget status against ceilings.

        Args:
            usage: Object with a ``total`` attribute (cumulative token usage).
            cost: Object with a ``total`` attribute (cumulative cost estimate).
        """
        percent_used = (usage.total / self._max_tokens) * 100
        remaining = self._max_tokens - usage.total
        alerts: list[str] = []

        for t in self._thresholds:
            if percent_used >= t and t not in self._fired:
                self._fired.add(t)
                level = "critical" if t >= 90 else "warning"
                msg = f"Budget {t}% — {usage.total:,} / {self._max_tokens:,} tokens"
                alerts.append(msg)
                self._emit(
                    level,
                    {"percent": t, "usage": usage, "cost": cost, "message": msg},
                )

        allowed = usage.total < self._max_tokens and cost.total < self._max_cost
        if not allowed:
            self._emit("killed", {"reason": "Budget exhausted", "usage": usage, "cost": cost})

        return BudgetStatus(
            allowed=allowed,
            remaining=remaining,
            percent_used=min(percent_used, 100),
            alerts=alerts,
        )

    def enforce(self, callback: Callable[..., Any], usage: Any, cost: Any) -> Any:
        """Guard a callable with budget enforcement.

        Raises ``RuntimeError`` if the budget is exceeded.
        """
        status = self.check_budget(usage, cost)
        if not status.allowed:
            raise RuntimeError("Budget exceeded — execution killed")
        return callback()
