"""Token usage tracker for autonomous agent sessions."""

from __future__ import annotations

import uuid
import time
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class TurnRecord:
    """Immutable record of a single turn's token usage."""

    id: str
    timestamp: float
    input: int
    output: int
    reasoning: int
    total: int
    tool: Optional[str] = None
    tool_args: Optional[str] = None


@dataclass
class CumulativeUsage:
    """Running totals for token usage."""

    input: int = 0
    output: int = 0
    reasoning: int = 0
    total: int = 0


@dataclass
class CostEstimate:
    """Cost breakdown in USD."""

    input: float = 0.0
    output: float = 0.0
    reasoning: float = 0.0
    total: float = 0.0


class TokenTracker:
    """Tracks token usage across an autonomous agent session.

    Records per-turn breakdowns, accumulates session totals,
    and estimates cost based on configurable rates.
    """

    def __init__(
        self,
        *,
        input_rate: float = 0.01,
        output_rate: float = 0.03,
        reasoning_rate: float = 0.05,
    ) -> None:
        self._input_rate = input_rate
        self._output_rate = output_rate
        self._reasoning_rate = reasoning_rate
        self._history: list[TurnRecord] = []
        self._cumulative = CumulativeUsage()

    def record_turn(
        self,
        *,
        input: int,
        output: int,
        reasoning: int = 0,
        tool: Optional[str] = None,
        tool_args: Optional[str] = None,
    ) -> TurnRecord:
        """Record a single turn's token usage."""
        total = input + output + reasoning
        record = TurnRecord(
            id=str(uuid.uuid4()),
            timestamp=time.time(),
            input=input,
            output=output,
            reasoning=reasoning,
            total=total,
            tool=tool,
            tool_args=tool_args,
        )
        self._history.append(record)
        self._cumulative.input += input
        self._cumulative.output += output
        self._cumulative.reasoning += reasoning
        self._cumulative.total += total
        return record

    def get_cumulative_usage(self) -> CumulativeUsage:
        """Return a copy of cumulative token usage."""
        c = self._cumulative
        return CumulativeUsage(
            input=c.input,
            output=c.output,
            reasoning=c.reasoning,
            total=c.total,
        )

    def get_cost_estimate(self) -> CostEstimate:
        """Estimate session cost in USD based on configured rates."""
        c = self._cumulative
        inp = (c.input / 1000) * self._input_rate
        out = (c.output / 1000) * self._output_rate
        rsn = (c.reasoning / 1000) * self._reasoning_rate
        return CostEstimate(input=inp, output=out, reasoning=rsn, total=inp + out + rsn)

    def get_history(self) -> list[TurnRecord]:
        """Return a copy of the full turn history."""
        return list(self._history)

    @property
    def turn_count(self) -> int:
        """Number of turns recorded."""
        return len(self._history)
