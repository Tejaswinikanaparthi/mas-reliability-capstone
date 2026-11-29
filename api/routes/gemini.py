"""
api/routes/gemini.py - Google Gemini configuration and live round-trip testing endpoints.
"""

from __future__ import annotations
import os
import time
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, List
from llm.gemini import GeminiLLMClient, DEFAULT_GEMINI_MODELS

router = APIRouter(prefix="/gemini", tags=["Gemini Cloud Integration"])


class GeminiConfigUpdate(BaseModel):
    api_key: Optional[str] = None
    project_name: Optional[str] = None
    project_number: Optional[str] = None
    model: Optional[str] = None


class GeminiTestRequest(BaseModel):
    model: Optional[str] = None


def _mask_api_key(key: Optional[str]) -> Optional[str]:
    if not key or len(key) < 8:
        return None
    return f"{key[:6]}...{key[-4:]}"


def _get_current_config() -> dict:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    proj_name = os.getenv("GEMINI_PROJECT_NAME", "projects/721679594827").strip()
    proj_num = os.getenv("GEMINI_PROJECT_NUMBER", "721679594827").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
    is_ready = bool(key and not key.startswith("your_"))
    return {
        "status": "ready" if is_ready else "not_configured",
        "available": is_ready,
        "name": "Google Gemini API Key",
        "project_name": proj_name,
        "project_number": proj_num,
        "api_key_masked": _mask_api_key(key),
        "model": model,
        "models": DEFAULT_GEMINI_MODELS,
    }


@router.get("/config")
def get_gemini_config():
    """Returns current active Google Gemini configuration."""
    return _get_current_config()


@router.post("/config")
def update_gemini_config(payload: GeminiConfigUpdate):
    """Updates runtime Gemini configuration and persists to .env."""
    env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
    env_lines = []
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            env_lines = f.readlines()

    updates = {}
    if payload.api_key and not payload.api_key.startswith("...") and "..." not in payload.api_key:
        os.environ["GEMINI_API_KEY"] = payload.api_key.strip()
        updates["GEMINI_API_KEY"] = payload.api_key.strip()
    if payload.project_name:
        os.environ["GEMINI_PROJECT_NAME"] = payload.project_name.strip()
        updates["GEMINI_PROJECT_NAME"] = payload.project_name.strip()
    if payload.project_number:
        os.environ["GEMINI_PROJECT_NUMBER"] = payload.project_number.strip()
        updates["GEMINI_PROJECT_NUMBER"] = payload.project_number.strip()
    if payload.model:
        os.environ["GEMINI_MODEL"] = payload.model.strip()
        updates["GEMINI_MODEL"] = payload.model.strip()

    if updates:
        new_lines = []
        seen = set()
        for line in env_lines:
            k = line.split("=")[0].strip() if "=" in line else None
            if k and k in updates:
                new_lines.append(f"{k}={updates[k]}\n")
                seen.add(k)
            else:
                new_lines.append(line)
        for k, v in updates.items():
            if k not in seen:
                new_lines.append(f"{k}={v}\n")
        try:
            with open(env_path, "w", encoding="utf-8") as f:
                f.writelines(new_lines)
        except Exception:
            pass

    return _get_current_config()


@router.post("/test")
def test_gemini_connection(payload: Optional[GeminiTestRequest] = None):
    """Sends a minimal prompt to Google Gemini to verify credentials, model, and latency."""
    t0 = time.time()
    model = (payload.model if payload else None) or os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    proj_name = os.getenv("GEMINI_PROJECT_NAME", "projects/721679594827")
    proj_num = os.getenv("GEMINI_PROJECT_NUMBER", "721679594827")

    try:
        client = GeminiLLMClient(model=model)
        res_raw = client.complete(
            system_prompt="You are an automated health-check responder. Output valid JSON: {\"status\": \"ok\", \"verified\": true}",
            user_prompt="Echo connectivity status.",
            role=None,
        )
        latency_ms = int((time.time() - t0) * 1000)

        return {
            "success": True,
            "latency_ms": latency_ms,
            "model": model,
            "project_name": proj_name,
            "project_number": proj_num,
            "message": f"Connection to Google Gemini ({model}) verified successfully in {latency_ms}ms.",
            "raw_response": res_raw[:200] if res_raw else None,
        }
    except Exception as exc:
        latency_ms = int((time.time() - t0) * 1000)
        return {
            "success": False,
            "latency_ms": latency_ms,
            "model": model,
            "project_name": proj_name,
            "project_number": proj_num,
            "error": str(exc),
            "message": f"Gemini connection failed: {exc}",
        }
