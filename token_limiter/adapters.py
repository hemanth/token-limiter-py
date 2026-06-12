"""Provider adapters — map any LLM response to ``{input, output, reasoning}``."""

from __future__ import annotations

from typing import Any


def from_openai(response: Any) -> dict[str, int]:
    """OpenAI / OpenAI-compatible (Groq, Together, Fireworks, LM Studio, etc.)"""
    u = getattr(response, "usage", None) or {}
    if hasattr(u, "prompt_tokens"):
        prompt = u.prompt_tokens or 0
        completion = u.completion_tokens or 0
        details = getattr(u, "completion_tokens_details", None)
        reasoning = getattr(details, "reasoning_tokens", 0) if details else 0
    else:
        prompt = u.get("prompt_tokens", 0) if isinstance(u, dict) else 0
        completion = u.get("completion_tokens", 0) if isinstance(u, dict) else 0
        details = u.get("completion_tokens_details") if isinstance(u, dict) else None
        reasoning = (
            details.get("reasoning_tokens", 0)
            if isinstance(details, dict)
            else 0
        )
    return {"input": prompt, "output": completion, "reasoning": reasoning}


def from_gemini(response: Any) -> dict[str, int]:
    """Google Gemini (AI Studio / Vertex)."""
    resp = getattr(response, "response", None)
    u = getattr(resp, "usageMetadata", None) if resp else None
    if u is None:
        u = getattr(response, "usageMetadata", None) or getattr(response, "usage_metadata", None)
    if u is None:
        u = {}
    if isinstance(u, dict):
        return {
            "input": u.get("promptTokenCount", 0),
            "output": u.get("candidatesTokenCount", 0),
            "reasoning": u.get("thoughtsTokenCount", 0),
        }
    return {
        "input": getattr(u, "promptTokenCount", 0) or getattr(u, "prompt_token_count", 0),
        "output": getattr(u, "candidatesTokenCount", 0) or getattr(u, "candidates_token_count", 0),
        "reasoning": getattr(u, "thoughtsTokenCount", 0) or getattr(u, "thoughts_token_count", 0),
    }


def from_anthropic(response: Any) -> dict[str, int]:
    """Anthropic Claude."""
    u = getattr(response, "usage", None) or {}
    if isinstance(u, dict):
        return {
            "input": u.get("input_tokens", 0),
            "output": u.get("output_tokens", 0),
            "reasoning": 0,
        }
    return {
        "input": getattr(u, "input_tokens", 0),
        "output": getattr(u, "output_tokens", 0),
        "reasoning": 0,
    }


def from_ollama(response: Any) -> dict[str, int]:
    """Ollama (local models)."""
    if isinstance(response, dict):
        return {
            "input": response.get("prompt_eval_count", 0),
            "output": response.get("eval_count", 0),
            "reasoning": 0,
        }
    return {
        "input": getattr(response, "prompt_eval_count", 0),
        "output": getattr(response, "eval_count", 0),
        "reasoning": 0,
    }


def from_raw(input: int, output: int, reasoning: int = 0) -> dict[str, int]:
    """Raw numbers — when you already have the counts."""
    return {"input": input, "output": output, "reasoning": reasoning}
