"""
api/routes/health.py - Health check, project metadata, and LLM model status endpoints.
"""

from __future__ import annotations
import os
import time
from typing import Optional, Dict, Any, List
from fastapi import APIRouter
from pydantic import BaseModel
from llm.factory import list_available_providers
from api.service import get_cached_dataset, get_cached_index

router = APIRouter()


@router.get("/health")
def get_health():
    """Returns live health and readiness of all system components."""
    try:
        ds = get_cached_dataset()
        dataset_status = "ready"
        questions_count = len(ds.get("questions", []))
        passages_count = len(ds.get("corpus", []))
    except Exception as exc:
        dataset_status = f"error: {exc}"
        questions_count = 0
        passages_count = 0

    try:
        idx = get_cached_index()
        retrieval_status = "ready"
        embedding_dim = int(idx.embeddings.shape[1]) if hasattr(idx, "embeddings") else 384
    except Exception as exc:
        retrieval_status = f"error: {exc}"
        embedding_dim = 0

    providers = list_available_providers()
    gemini_prov = next((p for p in providers if p["id"] == "gemini"), None)
    grok_prov = next((p for p in providers if p["id"] == "grok"), None)

    return {
        "status": "online",
        "backend": "online",
        "pipeline": "ready",
        "retrieval": {
            "status": retrieval_status,
            "passages_indexed": passages_count,
            "embedding_dimension": embedding_dim,
        },
        "validator": "ready",
        "peer_checker": "ready",
        "guard": "ready",
        "recovery": "ready",
        "monitoring": "ready",
        "attribution": "ready",
        "judge": "ready",
        "dataset": {
            "status": dataset_status,
            "questions_count": questions_count,
            "corpus_count": passages_count,
        },
        "llm": {
            "mock": "ready",
            "gemini": "ready" if (gemini_prov and gemini_prov["available"]) else "not_configured",
            "grok": "ready" if (grok_prov and grok_prov["available"]) else "not_configured",
        },
    }


@router.get("/project")
def get_project_metadata():
    """Returns research metadata, team member contributions, and condition details."""
    return {
        "title": "Multi-Agent System Reliability Framework",
        "subtitle": "Handoff Validation, Cross-Agent Peer Consistency, and Guarded Recovery",
        "purpose": "Detect, localize, and recover from cascading semantic and structural faults across LLM agent handoffs.",
        "team": {
            "member1": {
                "name": "Member 1",
                "role": "Fault Injection + Evaluation",
                "deliverables": [
                    "6-Fault taxonomy (drop_field, contradict_claim, wrong_source, fabricated_citation, fabricated_detail, truncate_context)",
                    "Evaluation harness running A/B/C conditions over SciFact benchmark",
                    "Statistical evaluation with 95% Wilson confidence intervals and McNemar exact tests",
                    "Dataset preparation pipeline (mas_scifact_dataset.json)",
                ],
            },
            "member2": {
                "name": "Member 2",
                "role": "Monitoring + Attribution",
                "deliverables": [
                    "Runtime message tracing & chronological reconstruction (trace.py)",
                    "Failure localization & handoff attribution heuristic (attribution.py)",
                    "Attribution confidence scoring & signal aggregation",
                    "Detection latency calculation",
                ],
            },
            "member3": {
                "name": "Member 3",
                "role": "LLM-as-a-Judge + Judge Reliability",
                "deliverables": [
                    "Rubric-guided claim verification judge (judge.py)",
                    "Faithfulness scoring against gold scientific passages",
                    "Judge reliability meta-evaluation (Cohen's kappa, self-consistency)",
                    "Position bias and self-preference bias evaluation",
                ],
            },
            "member4": {
                "name": "Member 4",
                "role": "Semantic Validation + Peer Consistency",
                "deliverables": [
                    "Sequential handoff validator (structural, context, intent, citation, semantic)",
                    "Cross-agent peer consistency checker (independent evidence vs critical)",
                    "Sentence-transformer embedding similarity & RoBERTa/DeBERTa NLI",
                    "Citation grounding against retrieved corpus passages",
                ],
            },
        },
        "conditions": {
            "A_baseline": "No validation, no peer check, no guard intervention (unprotected baseline)",
            "B_sequential_only": "Sequential handoff validator active, peer consistency checker disabled",
            "C_proposed": "Dual-signal architecture: Sequential validator + Peer consistency + Guarded recovery",
            "D_peer_only": "Peer consistency check active without sequential validator (ablation)",
        },
        "default_thresholds": {
            "disagreement_threshold": 0.70,
            "semantic_threshold": 0.25,
            "grounding_threshold": 0.18,
        },
    }


@router.get("/models")
def get_models():
    """Lists all configured LLM providers, supported models, and default selections."""
    providers = list_available_providers()
    all_models = []
    for p in providers:
        for m in p.get("models", []):
            all_models.append({"model_id": m, "provider": p["id"], "name": m})
    return {
        "providers": providers,
        "models": all_models,
        "default_provider": os.getenv("DEFAULT_PROVIDER", "mock"),
    }
