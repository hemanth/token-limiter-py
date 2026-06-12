"""token-budget — Token budget monitoring and kill-switches for autonomous AI agents."""

from .budget import token_budget
from .tracker import TokenTracker, TurnRecord, CumulativeUsage, CostEstimate
from .monitor import BudgetMonitor, BudgetStatus
from .kill_switch import KillSwitch, EvaluationResult
from .anomaly import AnomalyDetector, AnalysisResult
from .adapters import from_openai, from_gemini, from_anthropic, from_ollama, from_raw

__all__ = [
    "token_budget",
    "TokenTracker",
    "TurnRecord",
    "CumulativeUsage",
    "CostEstimate",
    "BudgetMonitor",
    "BudgetStatus",
    "KillSwitch",
    "EvaluationResult",
    "AnomalyDetector",
    "AnalysisResult",
    "from_openai",
    "from_gemini",
    "from_anthropic",
    "from_ollama",
    "from_raw",
]
