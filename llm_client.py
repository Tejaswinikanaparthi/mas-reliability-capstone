"""
A tiny abstraction so agents don't call an API directly. This means:
  - anyone can run the whole pipeline with MockLLMClient, no API key needed
  - swapping in the real Grok/LLM client later is a one-line change in pipeline.py

RULE FOR THE TEAM: agents should only ever call self.llm.complete(...).
Never hardcode an API call inside an agent -- it breaks testing for everyone else.
"""

from __future__ import annotations
import ast
import json
import os
import random
import re
from typing import Optional, Protocol


class LLMClient(Protocol):
    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        role: Optional[str] = None,
        **kwargs,
    ) -> str:
        ...


from llm.mock import MockLLMClient


class RealGrokClient:
    """Real LLM client for API integration (e.g. Grok, OpenAI-compatible).
    Reads API key from MODEL_API_KEY, GROK_API_KEY, or OPENAI_API_KEY environment variable if not passed."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
    ):
        self.api_key = (
            api_key
            or os.getenv("MODEL_API_KEY")
            or os.getenv("GROK_API_KEY")
            or os.getenv("OPENAI_API_KEY")
        )
        self.model = (
            model
            or os.getenv("MODEL_NAME")
            or ("grok-beta" if os.getenv("GROK_API_KEY") else "gpt-4o-mini")
        )
        self.base_url = (
            base_url
            or os.getenv("MODEL_BASE_URL")
            or ("https://api.x.ai/v1" if ("grok" in self.model.lower() or os.getenv("GROK_API_KEY")) else "https://api.openai.com/v1")
        ).rstrip("/")
        from llm.base import TokenUsage
        self.usage = TokenUsage()

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        role: Optional[str] = None,
        **kwargs,
    ) -> str:
        if not self.api_key:
            raise RuntimeError(
                "Real LLM client API key not configured. "
                "Set MODEL_API_KEY, GROK_API_KEY, or OPENAI_API_KEY environment variable."
            )
        import urllib.request
        import urllib.error

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
        }
        req_data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=req_data, headers=headers, method="POST")

        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                resp_json = json.loads(resp.read().decode("utf-8"))
                usage_dict = resp_json.get("usage", {})
                if usage_dict:
                    self.usage.add(
                        prompt=int(usage_dict.get("prompt_tokens", 0)),
                        completion=int(usage_dict.get("completion_tokens", 0)),
                        total=int(usage_dict.get("total_tokens", 0)),
                        available=True,
                    )
                else:
                    self.usage.add(prompt=0, completion=0, total=0, available=False)

                content = resp_json["choices"][0]["message"]["content"]
                # Clean markdown fences if present
                content_clean = content.strip()
                if content_clean.startswith("```json"):
                    content_clean = content_clean[7:]
                elif content_clean.startswith("```"):
                    content_clean = content_clean[3:]
                if content_clean.endswith("```"):
                    content_clean = content_clean[:-3]
                return content_clean.strip()
        except urllib.error.HTTPError as e:
            err_msg = e.read().decode("utf-8")
            raise RuntimeError(f"LLM API HTTPError {e.code}: {err_msg}")
        except Exception as e:
            raise RuntimeError(f"LLM API completion failed: {str(e)}")


RealLLMClient = RealGrokClient

# Expose new provider factory and Gemini client for convenience
from llm.gemini import GeminiLLMClient
from llm.factory import get_llm_client, list_available_providers
