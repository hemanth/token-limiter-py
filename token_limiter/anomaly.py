"""Sliding-window anomaly detection for autonomous agent sessions."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AnalysisResult:
    """Result of anomaly analysis."""

    anomalies: list[str]
    score: float
    recommendation: str


class AnomalyDetector:
    """Sliding-window pattern detector for autonomous agent sessions.

    Identifies repeated file reads, circular tool calls,
    and reasoning-trace repetition.
    """

    def __init__(self, *, window_size: int = 5) -> None:
        self._window_size = window_size

    def analyze(self, history: list) -> AnalysisResult:
        """Analyze recent history for anomalous patterns.

        Args:
            history: List of turn records (objects with ``tool``,
                     ``tool_args``, ``reasoning``, ``total`` attributes).
        """
        window = history[-self._window_size :]
        anomalies: list[str] = []
        score = 0.0

        # Repeated file reads
        reads = [t for t in window if getattr(t, "tool", None) and "read" in t.tool]
        read_args = [getattr(t, "tool_args", None) for t in reads]
        unique_reads = set(read_args)
        if len(reads) >= 3 and len(unique_reads) == 1:
            anomalies.append(
                f"Same file read {len(reads)}x in last {self._window_size} turns"
            )
            score += 0.4

        # Circular tool calls (A→B→A→B pattern)
        tools = [t.tool for t in window if getattr(t, "tool", None)]
        if len(tools) >= 4:
            pattern = ",".join(tools[:2])
            repeated = ",".join(tools[2:4])
            if pattern == repeated:
                anomalies.append(
                    f"Circular tool pattern detected: {' → '.join(tools[:2])}"
                )
                score += 0.3

        # Reasoning repetition — consistently high reasoning %
        reasoning_pcts = [
            (getattr(t, "reasoning", 0) / t.total) * 100
            for t in window
            if getattr(t, "total", 0) > 0
        ]
        avg_reasoning = (
            sum(reasoning_pcts) / len(reasoning_pcts) if reasoning_pcts else 0
        )
        if avg_reasoning > 60:
            anomalies.append(
                f"Reasoning averaging {avg_reasoning:.0f}% of tokens over window"
            )
            score += 0.3

        score = min(score, 1.0)
        if score >= 0.7:
            recommendation = "KILL — agent is in a degenerate loop"
        elif score >= 0.4:
            recommendation = "WARN — patterns suggest degradation"
        else:
            recommendation = "OK — behavior within normal parameters"

        return AnalysisResult(
            anomalies=anomalies,
            score=score,
            recommendation=recommendation,
        )

    @staticmethod
    def similarity(a: str, b: str) -> float:
        """Simple bigram similarity between two strings (0–1)."""
        if a == b:
            return 1.0
        if len(a) < 2 or len(b) < 2:
            return 0.0

        def _bigrams(s: str) -> dict[str, int]:
            counts: dict[str, int] = {}
            for i in range(len(s) - 1):
                bg = s[i : i + 2]
                counts[bg] = counts.get(bg, 0) + 1
            return counts

        a_bg = _bigrams(a)
        b_bg = _bigrams(b)
        intersect = sum(min(count, b_bg.get(bg, 0)) for bg, count in a_bg.items())
        return (2 * intersect) / (len(a) + len(b) - 2)
