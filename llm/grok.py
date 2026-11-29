"""
llm/grok.py - Client for Grok (xAI) and OpenAI-compatible endpoints.
Reads GROK_API_KEY, MODEL_API_KEY, or OPENAI_API_KEY.
"""

from __future__ import annotations
import json
import os
import urllib.request
import urllib.error
from typing import Optional


class GrokLLMClient:
    """Client for Grok / xAI and OpenAI-compatible chat completion endpoints."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        temperature: float = 0.2,
        seed: Optional[int] = None,
    ):
        self.api_key = (
            api_key
            or os.getenv("GROK_API_KEY")
            or os.getenv("MODEL_API_KEY")
            or os.getenv("OPENAI_API_KEY")
        )
        self.model = model or os.getenv("GROK_MODEL") or os.getenv("MODEL_NAME", "grok-2-latest")
        self.base_url = (
            base_url
            or os.getenv("GROK_BASE_URL")
            or os.getenv("MODEL_BASE_URL", "https://api.x.ai/v1")
        ).rstrip("/")
        self.temperature = temperature
        self.seed = seed
        from llm.base import TokenUsage
        self.usage = TokenUsage()

    @property
    def is_available(self) -> bool:
        return bool(self.api_key and len(self.api_key.strip()) > 0)

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        role: Optional[str] = None,
        **kwargs,
    ) -> str:
        if not self.is_available:
            raise RuntimeError(
                "Grok/OpenAI provider is not configured. Please set GROK_API_KEY or OPENAI_API_KEY."
            )

        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": kwargs.get("temperature", self.temperature),
            "response_format": {"type": "json_object"},
        }
        if self.seed is not None:
            payload["seed"] = self.seed

        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data_bytes,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                res_body = json.loads(response.read().decode("utf-8"))
                usage_dict = res_body.get("usage", {})
                if usage_dict:
                    self.usage.add(
                        prompt=int(usage_dict.get("prompt_tokens", 0)),
                        completion=int(usage_dict.get("completion_tokens", 0)),
                        total=int(usage_dict.get("total_tokens", 0)),
                        available=True,
                    )
                else:
                    self.usage.add(prompt=0, completion=0, total=0, available=False)

                choices = res_body.get("choices", [])
                if not choices:
                    return json.dumps({"error": "No completion returned"})
                return choices[0].get("message", {}).get("content", "{}")
        except urllib.error.HTTPError as err:
            err_msg = err.read().decode("utf-8", errors="replace")
            safe_err = err_msg.replace(self.api_key, "[REDACTED]") if self.api_key else err_msg
            raise RuntimeError(f"Grok API request failed ({err.code}): {safe_err}")
        except Exception as exc:
            raise RuntimeError(f"Grok connection error: {exc}")
