"""
llm/factory.py - Unified LLM client provider factory and discovery.
"""

from __future__ import annotations
import os
from typing import Optional, Dict, Any, List

from llm.base import LLMClient
from llm.mock import MockLLMClient
from llm.gemini import GeminiLLMClient
from llm.grok import GrokLLMClient


def get_llm_client(
    provider: str = "mock",
    model: Optional[str] = None,
    seed: Optional[int] = None,
    temperature: float = 0.2,
    api_key: Optional[str] = None,
) -> LLMClient:
    """Instantiates the requested LLMClient based on provider name."""
    prov = (provider or "mock").lower().strip()

    if prov in ("mock", "mockllmclient"):
        return MockLLMClient(seed=seed, model=model or "MockLLMClient")

    if prov == "gemini":
        return GeminiLLMClient(
            api_key=api_key,
            model=model or os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
            temperature=temperature,
            seed=seed,
        )

    if prov in ("grok", "openai", "openai-compatible"):
        return GrokLLMClient(
            api_key=api_key,
            model=model,
            temperature=temperature,
            seed=seed,
        )

    raise ValueError(f"Unknown LLM provider: {provider!r}. Choose from: 'mock', 'gemini', 'grok'")


def list_available_providers() -> List[Dict[str, Any]]:
    """Lists supported LLM providers and their configuration status."""
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    has_gemini = bool(os.getenv("GEMINI_API_KEY"))
    has_grok = bool(os.getenv("GROK_API_KEY") or os.getenv("MODEL_API_KEY"))
    has_openai = bool(os.getenv("OPENAI_API_KEY"))

    return [
        {
            "id": "mock",
            "name": "Deterministic Mock",
            "status": "ready",
            "available": True,
            "models": ["MockLLMClient"],
            "default_model": "MockLLMClient",
            "description": "Zero-cost offline execution with deterministic agent outputs and seeded recovery",
        },
        {
            "id": "gemini",
            "name": "Google Gemini",
            "status": "ready" if has_gemini else "not_configured",
            "available": has_gemini,
            "models": ["gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash"],
            "default_model": os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
            "project_name": os.getenv("GEMINI_PROJECT_NAME", ""),
            "project_number": os.getenv("GEMINI_PROJECT_NUMBER", ""),
            "api_key_masked": (os.getenv("GEMINI_API_KEY")[:9] + "..." + os.getenv("GEMINI_API_KEY")[-6:]) if os.getenv("GEMINI_API_KEY") else None,
            "description": "Google Gemini Generative AI (requires GEMINI_API_KEY)",
        },
        {
            "id": "grok",
            "name": "xAI Grok",
            "status": "ready" if has_grok else "not_configured",
            "available": has_grok,
            "models": ["grok-2-latest", "grok-beta"],
            "default_model": os.getenv("GROK_MODEL", "grok-2-latest"),
            "description": "xAI Grok API (requires GROK_API_KEY)",
        },
        {
            "id": "openai",
            "name": "OpenAI / Compatible",
            "status": "ready" if has_openai else "not_configured",
            "available": has_openai,
            "models": ["gpt-4o", "gpt-4o-mini"],
            "default_model": "gpt-4o-mini",
            "description": "OpenAI-compatible chat completion endpoints (requires OPENAI_API_KEY)",
        },
    ]
