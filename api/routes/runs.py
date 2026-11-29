"""
api/routes/runs.py - Pipeline execution, run history, and trace inspection endpoints.
"""

from __future__ import annotations
import json
import os
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from api.service import execute_pipeline_sync
from monitoring.trace import parse_trace_from_messages
from monitoring.attribution import localize, compute_detection_latency

router = APIRouter()


class RunRequest(BaseModel):
    question: str = Field(..., description="Research question or SciFact claim")
    condition: str = Field("C_proposed", description="A_baseline, B_sequential_only, C_proposed, or D_peer_only")
    fault_type: Optional[str] = Field(None, description="Fault to inject: drop_field, contradict_claim, etc.")
    severity: str = Field("medium", description="Fault severity: low, medium, or high")
    provider: str = Field("mock", description="LLM provider: mock, gemini, grok")
    model: Optional[str] = Field(None, description="Specific model name")
    top_k: int = Field(5, description="Number of passages to retrieve")
    seed: int = Field(42, description="Random seed for reproducibility")
    use_nli: bool = Field(False, description="Enable transformer NLI cross-encoders")
    disagreement_threshold: float = Field(0.70, description="Peer disagreement threshold")
    semantic_threshold: float = Field(0.25, description="Semantic similarity threshold")
    grounding_threshold: float = Field(0.18, description="Citation grounding threshold")
    fault_location: str = Field("evidence->validator", description="Handoff location for fault injection")


@router.get("/runs")
def list_runs(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    condition: Optional[str] = None,
    fault_type: Optional[str] = None,
):
    """Lists past execution runs from logs/runs.jsonl, ordered newest first."""
    log_path = os.path.join("logs", "runs.jsonl")
    if not os.path.exists(log_path):
        return {"runs": [], "total": 0}

    runs = []
    with open(log_path, "r", encoding="utf-8") as f:
        for line in f:
            try:
                line_str = line.strip()
                if line_str:
                    entry = json.loads(line_str)
                    if condition and entry.get("condition") != condition:
                        continue
                    if fault_type and (entry.get("fault") or {}).get("fault_type") != fault_type:
                        continue
                    runs.append(entry)
            except Exception:
                continue

    # Newest first
    runs.reverse()
    total = len(runs)
    paginated = runs[offset : offset + limit]

    return {
        "runs": paginated,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/runs/{run_id}")
def get_run(run_id: str):
    """Retrieves full details for a specific run including trace and attribution."""
    # Find in runs.jsonl
    run_entry = None
    runs_file = os.path.join("logs", "runs.jsonl")
    if os.path.exists(runs_file):
        with open(runs_file, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line.strip())
                    if e.get("run_id") == run_id:
                        run_entry = e
                        break
                except Exception:
                    continue

    # Find messages in messages.jsonl
    messages = []
    msgs_file = os.path.join("logs", "messages.jsonl")
    if os.path.exists(msgs_file):
        with open(msgs_file, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line.strip())
                    if e.get("run_id") == run_id:
                        messages.append(e)
                except Exception:
                    continue

    if not run_entry and not messages:
        raise HTTPException(status_code=404, detail=f"Run {run_id!r} not found in logs")

    trace = parse_trace_from_messages(messages, run_id=run_id)
    localization = localize(trace)
    latency = compute_detection_latency(trace)

    return {
        "run_id": run_id,
        "run_result": run_entry,
        "trace_summary": trace.summary(),
        "trace_messages": messages,
        "attribution": localization,
        "detection_latency": latency,
        "components": {
            "planner": trace.planner_output,
            "retrieval": trace.retrieval_output,
            "evidence": trace.evidence_output,
            "critical": trace.critical_output,
            "validation": trace.validator_result,
            "peer": trace.peer_result,
            "guard": trace.guard_decision,
            "recovery": trace.recovery_events,
            "synthesis": trace.synthesis_output,
        },
    }


@router.get("/runs/{run_id}/trace")
def get_run_trace(run_id: str):
    """Returns chronological trace messages and message timeline for a run."""
    messages = []
    msgs_file = os.path.join("logs", "messages.jsonl")
    if os.path.exists(msgs_file):
        with open(msgs_file, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line.strip())
                    if e.get("run_id") == run_id:
                        messages.append(e)
                except Exception:
                    continue

    if not messages:
        raise HTTPException(status_code=404, detail=f"No messages found for run {run_id!r}")

    trace = parse_trace_from_messages(messages, run_id=run_id)
    return {
        "run_id": run_id,
        "messages": messages,
        "summary": trace.summary(),
    }


@router.get("/runs/{run_id}/events")
def get_run_events(run_id: str):
    """Returns chronological structured events logged during a pipeline run."""
    events = []
    events_path = os.path.join("logs", "events.jsonl")
    if os.path.exists(events_path):
        with open(events_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    entry = json.loads(line.strip())
                    if entry.get("run_id") == run_id:
                        events.append(entry)
                except Exception:
                    continue
    return {"run_id": run_id, "events": events, "total": len(events)}


@router.post("/runs")
def run_mas_pipeline(req: RunRequest):
    """Executes a live pipeline run with the real backend and returns comprehensive results."""
    try:
        result = execute_pipeline_sync(
            question=req.question,
            condition=req.condition,
            fault_type=req.fault_type if req.fault_type != "none" else None,
            fault_location=req.fault_location,
            severity=req.severity,
            provider=req.provider,
            model=req.model,
            top_k=req.top_k,
            seed=req.seed,
            use_nli=req.use_nli,
            disagreement_threshold=req.disagreement_threshold,
            semantic_threshold=req.semantic_threshold,
            grounding_threshold=req.grounding_threshold,
        )
        return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Pipeline execution error: {str(exc)}")


@router.post("/runs/test")
def run_test_pipeline(question: Optional[str] = Query(None, description="Optional custom test question")):
    """Runs a quick baseline smoke test to verify backend health."""
    test_q = (question or "").strip() or "Evaluate empirical evidence and study design limitations across biomedical literature."
    return execute_pipeline_sync(
        question=test_q,
        condition="C_proposed",
        fault_type=None,
        provider="mock",
    )
