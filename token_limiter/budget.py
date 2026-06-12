"""Unified token-limiter monitor factory."""

from __future__ import annotations

from typing import Any, Callable, Optional

from .tracker import TokenTracker
from .monitor import BudgetMonitor
from .kill_switch import KillSwitch
from .anomaly import AnomalyDetector, AnalysisResult
from .tracker import CumulativeUsage, CostEstimate, TurnRecord


class _Monitor:
    """Unified monitor wiring tracking, budgets, and kill-switches.

    Create via ``token_limiter()`` — not instantiated directly.
    """

    def __init__(
        self,
        *,
        max_tokens: int = 1_000_000,
        max_cost: float = 10.0,
        max_duplicate_calls: int = 3,
        reasoning_pct_threshold: int = 80,
        input_rate: float = 0.01,
        output_rate: float = 0.03,
        reasoning_rate: float = 0.05,
    ) -> None:
        self._tracker = TokenTracker(
            input_rate=input_rate,
            output_rate=output_rate,
            reasoning_rate=reasoning_rate,
        )
        self._budget = BudgetMonitor(max_tokens=max_tokens, max_cost=max_cost)
        self._kill_switch = KillSwitch(
            max_cost=max_cost,
            max_duplicate_calls=max_duplicate_calls,
            reasoning_pct_threshold=reasoning_pct_threshold,
        )
        self._detector = AnomalyDetector()

        self._ok = True
        self._reason: Optional[str] = None
        self._listeners: dict[str, list[Callable[..., Any]]] = {
            "warning": [],
            "tripped": [],
        }

        # Wire internal events to public listeners
        self._budget.on("warning", lambda e: self._fire("warning", e))
        self._budget.on("critical", lambda e: self._fire("warning", e))
        self._kill_switch.on("tripped", lambda e: self._fire("tripped", e))

    def _fire(self, event: str, data: Any) -> None:
        for fn in self._listeners.get(event, []):
            fn(data)

    def record(self, usage: dict[str, Any]) -> "_Monitor":
        """Record a turn. Pass output from a provider adapter or a raw dict.

        Args:
            usage: Dict with ``input``, ``output``, and optionally
                   ``reasoning``, ``tool``, ``tool_args`` keys.
        """
        record = self._tracker.record_turn(**usage)
        cumulative = self._tracker.get_cumulative_usage()
        cost = self._tracker.get_cost_estimate()

        status = self._budget.check_budget(cumulative, cost)
        result = self._kill_switch.evaluate(record, cost)

        if not status.allowed or not result.safe:
            self._ok = False
            if result.violations:
                self._reason = result.violations[0]
            else:
                self._reason = (
                    f"Budget exceeded: {cumulative.total:,} tokens, "
                    f"${cost.total:.2f}"
                )

        return self

    @property
    def ok(self) -> bool:
        """``True`` if the agent should continue."""
        return self._ok

    @property
    def reason(self) -> Optional[str]:
        """Reason the monitor stopped the agent, or ``None``."""
        return self._reason

    @property
    def usage(self) -> CumulativeUsage:
        """Cumulative token usage."""
        return self._tracker.get_cumulative_usage()

    @property
    def cost(self) -> CostEstimate:
        """Estimated cost breakdown."""
        return self._tracker.get_cost_estimate()

    @property
    def turns(self) -> int:
        """Number of turns recorded."""
        return self._tracker.turn_count

    @property
    def history(self) -> list[TurnRecord]:
        """Full turn history."""
        return self._tracker.get_history()

    def analyze(self) -> AnalysisResult:
        """Run anomaly detection on history."""
        return self._detector.analyze(self._tracker.get_history())

    def on(self, event: str, callback: Callable[..., Any]) -> "_Monitor":
        """Subscribe to ``'warning'`` or ``'tripped'`` events."""
        if event in self._listeners:
            self._listeners[event].append(callback)
        return self


def token_limiter(
    *,
    max_tokens: int = 1_000_000,
    max_cost: float = 10.0,
    max_duplicate_calls: int = 3,
    reasoning_pct_threshold: int = 80,
    input_rate: float = 0.01,
    output_rate: float = 0.03,
    reasoning_rate: float = 0.05,
) -> _Monitor:
    """Create a unified token-limiter monitor.

    Wires together ``TokenTracker``, ``BudgetMonitor``, ``KillSwitch``,
    and ``AnomalyDetector`` into a single ``record() → ok`` API.
    """
    return _Monitor(
        max_tokens=max_tokens,
        max_cost=max_cost,
        max_duplicate_calls=max_duplicate_calls,
        reasoning_pct_threshold=reasoning_pct_threshold,
        input_rate=input_rate,
        output_rate=output_rate,
        reasoning_rate=reasoning_rate,
    )
