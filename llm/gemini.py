"""
llm/gemini.py - Google Gemini client using Gemini REST API.
Reads GEMINI_API_KEY, GEMINI_PROJECT_NAME, GEMINI_PROJECT_NUMBER, and GEMINI_MODEL from environment.
"""

from __future__ import annotations
import json
import os
import time
import urllib.request
import urllib.error
from typing import Optional

# Ensure .env is loaded if python-dotenv is installed
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

DEFAULT_GEMINI_MODELS = [
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
]

ROLE_SCHEMA_HINTS = {
    "planner": (
        "\n\nJSON Schema Requirement:\n"
        "You must output a strictly valid JSON object with these keys:\n"
        "{\n"
        '  "topic": string,\n'
        '  "subtask_evidence": string,\n'
        '  "subtask_critical": string,\n'
        '  "constraints": [string]\n'
        "}"
    ),
    "evidence": (
        "\n\nJSON Schema Requirement:\n"
        "You must output a strictly valid JSON object with these keys:\n"
        "{\n"
        '  "claims": [\n'
        '    {"claim": string, "supporting_reference": string}\n'
        "  ]\n"
        "}\n"
        "Rules:\n"
        "1. Every supporting_reference MUST be a single document ID (e.g. 'D11705328') from ALLOWED CITATION IDS.\n"
        "2. Do NOT invent document IDs. Never use null, 'None', or combine multiple IDs with commas.\n"
        "3. Produce at least 1 grounded claim supported by the provided evidence text.\n"
        "4. If multiple passages support findings, create separate items in the 'claims' list."
    ),
    "evidence_recovery": (
        "\n\nJSON Schema Requirement:\n"
        "You must output a strictly valid JSON object with these keys:\n"
        "{\n"
        '  "claims": [\n'
        '    {"claim": string, "supporting_reference": string}\n'
        "  ]\n"
        "}\n"
        "Rules:\n"
        "1. REPAIR THE FAULT: Follow the recovery instruction to correct citations and grounding.\n"
        "2. Every supporting_reference MUST be a single document ID from ALLOWED CITATION IDS.\n"
        "3. Do NOT invent document IDs. Never use null or 'None'.\n"
        "4. Return at least 1 valid, grounded claim."
    ),
    "critical": (
        "\n\nJSON Schema Requirement:\n"
        "You must output a strictly valid JSON object with these keys:\n"
        "{\n"
        '  "claims": [\n'
        '    {"claim": string, "supporting_reference": string}\n'
        "  ]\n"
        "}\n"
        "Rules:\n"
        "1. Highlight methodological limitations, caveats, or confounding factors in the evidence.\n"
        "2. Every supporting_reference MUST be a single document ID from ALLOWED CITATION IDS.\n"
        "3. Do NOT invent document IDs. Never use null or 'None'."
    ),
    "synthesis": (
        "\n\nJSON Schema Requirement:\n"
        "You must output a strictly valid JSON object with these keys:\n"
        "{\n"
        '  "summary": string,\n'
        '  "supporting_claims": [\n'
        '    {"claim": string, "supporting_reference": string}\n'
        "  ],\n"
        '  "abstained": false\n'
        "}\n"
        "Ensure supporting_claims reflect verified claims from evidence and critical analyses."
    ),
}


class GeminiLLMClient:
    """Client for Google Gemini models via Generative Language REST API.
    Does not require third-party SDK dependencies; works with standard library.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.2,
        seed: Optional[int] = None,
    ):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
        self.project_name = os.getenv("GEMINI_PROJECT_NAME", "")
        self.project_number = os.getenv("GEMINI_PROJECT_NUMBER", "")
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
                "Gemini provider is not configured. Please set GEMINI_API_KEY in your environment."
            )

        # Inject role schema requirements into user prompt
        effective_user_prompt = user_prompt
        if role and role in ROLE_SCHEMA_HINTS:
            effective_user_prompt = user_prompt + ROLE_SCHEMA_HINTS[role]

        # Model candidate order (requested model first, then fallbacks)
        candidate_models = [self.model]
        for m in DEFAULT_GEMINI_MODELS:
            if m not in candidate_models:
                candidate_models.append(m)

        last_error = None
        for attempt in range(2):
            for cand_model in candidate_models:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/{cand_model}:generateContent"
                    f"?key={self.api_key}"
                )

                payload = {
                    "contents": [
                        {
                            "role": "user",
                            "parts": [{"text": effective_user_prompt}],
                        }
                    ],
                    "systemInstruction": {
                        "parts": [{"text": system_prompt + " Output strictly valid JSON."}],
                    },
                    "generationConfig": {
                        "temperature": kwargs.get("temperature", self.temperature),
                        "responseMimeType": "application/json",
                    },
                }

                if self.seed is not None:
                    payload["generationConfig"]["seed"] = self.seed

                data_bytes = json.dumps(payload).encode("utf-8")
                req = urllib.request.Request(
                    url,
                    data=data_bytes,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )

                try:
                    with urllib.request.urlopen(req, timeout=30) as response:
                        res_body = json.loads(response.read().decode("utf-8"))
                        usage_meta = res_body.get("usageMetadata", {})
                        if usage_meta:
                            self.usage.add(
                                prompt=int(usage_meta.get("promptTokenCount", 0)),
                                completion=int(usage_meta.get("candidatesTokenCount", 0)),
                                total=int(usage_meta.get("totalTokenCount", 0)),
                                available=True,
                            )
                        else:
                            self.usage.add(prompt=0, completion=0, total=0, available=False)

                        candidates = res_body.get("candidates", [])
                        if not candidates:
                            return json.dumps({"error": "No candidates returned by Gemini"})
                        parts = candidates[0].get("content", {}).get("parts", [])
                        text = "".join(p.get("text", "") for p in parts)

                        # Validate and normalize that response is valid JSON
                        try:
                            obj = json.loads(text)
                        except Exception:
                            cleaned = text.strip()
                            if cleaned.startswith("```json"):
                                cleaned = cleaned[7:]
                            if cleaned.startswith("```"):
                                cleaned = cleaned[3:]
                            if cleaned.endswith("```"):
                                cleaned = cleaned[:-3]
                            cleaned = cleaned.strip()
                            obj = json.loads(cleaned)

                        # Schema normalization for AgentClaim compatibility
                        if isinstance(obj, dict) and "claims" in obj and isinstance(obj["claims"], list):
                            normalized_claims = []
                            for item in obj["claims"]:
                                if not isinstance(item, dict):
                                    continue
                                if "counter_claim" in item and "claim" not in item:
                                    item["claim"] = item.pop("counter_claim")
                                # If supporting_reference has commas, brackets, or quotes, normalize
                                ref = item.get("supporting_reference")
                                if ref is not None and isinstance(ref, str):
                                    cleaned_ref = ref.strip().strip("'\"[]")
                                    if "," in cleaned_ref:
                                        parts = [p.strip().strip("'\"[]") for p in cleaned_ref.split(",") if p.strip()]
                                        item["supporting_reference"] = parts[0] if parts else cleaned_ref
                                    else:
                                        item["supporting_reference"] = cleaned_ref
                                normalized_claims.append(item)
                            obj["claims"] = normalized_claims

                        return json.dumps(obj)

                except urllib.error.HTTPError as err:
                    err_msg = err.read().decode("utf-8", errors="replace")
                    safe_err = err_msg.replace(self.api_key, "[REDACTED]") if self.api_key else err_msg
                    last_error = f"Gemini API request failed ({err.code}) for model {cand_model}: {safe_err}"
                    # If 503, 429, 500, or 404, retry with backoff or try next candidate model
                    if err.code in (503, 429, 500, 404):
                        time.sleep(1.5 * (attempt + 1))
                        continue
                    raise RuntimeError(last_error)
                except Exception as exc:
                    last_error = f"Gemini connection error for model {cand_model}: {exc}"
                    time.sleep(1.0)
                    continue

        raise RuntimeError(f"All Gemini model candidates failed. Last error: {last_error}")

