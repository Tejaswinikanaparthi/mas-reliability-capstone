"""
llm/base.py - Base Protocol and Interfaces for LLM Clients.
"""

from __future__ import annotations
from typing import Optional, Protocol, runtime_checkable


from dataclasses import dataclass, field


@dataclass
class TokenUsage:
    """Tracks token usage metrics across LLM invocations."""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    llm_calls: int = 0
    available: bool = False

    def add(self, prompt: int, completion: int, total: int, available: bool = True):
        self.prompt_tokens += prompt
        self.completion_tokens += completion
        self.total_tokens += total
        self.llm_calls += 1
        if available:
            self.available = True

    def reset(self):
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.total_tokens = 0
        self.llm_calls = 0
        self.available = False


@runtime_checkable
class LLMClient(Protocol):
    """Protocol for all LLM clients in the MAS Reliability system."""

    model: str
    seed: Optional[int]

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        role: Optional[str] = None,
        **kwargs,
    ) -> str:
        """Generates completion text matching system and user prompts."""
        ...
