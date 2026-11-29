"""
api/service.py - Backend orchestration service for MAS pipeline, monitoring,
attribution, evaluation, and LLM providers.
"""

from __future__ import annotations
import asyncio
import os
import time
import uuid
from typing import Any, Callable, Dict, List, Optional

from dataset import load_dataset
from evaluation.judge import faithfulness_score, judge_detailed
from evaluation.logger import log_message, log_run_result
from fault_injection.injector import FAULT_REGISTRY, SEVERITIES, make_injector
from guard.decision import DISAGREEMENT_THRESHOLD, decide
from guard.recovery import recover
from llm.factory import get_llm_client, list_available_providers
from monitoring.attribution import compute_detection_latency, localize
from monitoring.trace import ExecutionTrace, parse_trace_from_messages
from peer_consistency.checker import check as peer_check
from pipeline import run_pipeline
from retrieval.retriever import Index, build_index, retrieve
from schemas.models import (
    FaultRecord,
    GuardDecision,
    PeerConsistencyResult,
    RunResult,
    ValidationResult,
)
from validation.sequential_validator import validate

# Global in-memory singletons for performance (reuse index and dataset)
_DATASET: Optional[Dict[str, Any]] = None
_INDEX: Optional[Index] = None


def get_cached_dataset() -> Dict[str, Any]:
    global _DATASET
    if _DATASET is None:
        _DATASET = load_dataset()
    return _DATASET


def get_cached_index() -> Index:
    global _INDEX
    if _INDEX is None:
        data = get_cached_dataset()
        _INDEX = build_index(data["corpus"])
    return _INDEX


def execute_pipeline_sync(
    question: str,
    condition: str = "C_proposed",
    fault_type: Optional[str] = None,
    fault_location: str = "evidence->validator",
    severity: str = "medium",
    provider: str = "mock",
    model: Optional[str] = None,
    top_k: int = 5,
    seed: int = 42,
    use_nli: bool = False,
    disagreement_threshold: float = DISAGREEMENT_THRESHOLD,
    semantic_threshold: float = 0.25,
    grounding_threshold: float = 0.18,
    api_key: Optional[str] = None,
    run_id: Optional[str] = None,
    event_callback: Optional[Callable[[str, dict], None]] = None,
) -> Dict[str, Any]:
    """Synchronously executes the full MAS pipeline and collects all outputs,
    traces, attribution, and judge verdicts."""
    dataset = get_cached_dataset()
    index = get_cached_index()
    corpus_pids = [p["passage_id"] for p in dataset["corpus"]]
    passages_lookup = dataset["passages"]

    llm = get_llm_client(
        provider=provider,
        model=model,
        seed=seed,
        api_key=api_key,
    )

    injector_fn = None
    fault_rec = None
    if fault_type and fault_type in FAULT_REGISTRY:
        import random
        rng = random.Random(seed)
        base_injector = make_injector(
            fault_type,
            severity,
            corpus_pids,
            rng=rng,
            injected_at=fault_location,
        )

        def injector_fn(evidence_out):
            return base_injector(evidence_out)

    t0 = time.time()
    report_dict, run_res = run_pipeline(
        research_question=question,
        condition=condition,
        fault_injector_fn=injector_fn,
        llm_client=llm,
        retrieval_index=index,
        top_k=top_k,
        seed=seed,
        corpus_passage_ids=corpus_pids,
        use_nli=use_nli,
        semantic_threshold=semantic_threshold,
        grounding_threshold=grounding_threshold,
        disagreement_threshold=disagreement_threshold,
        include_peer_debug=True,
        fault_location=fault_location,
        run_id=run_id,
        event_callback=event_callback,
    )
    total_elapsed = time.time() - t0

    # Load messages for this run to reconstruct trace
    messages = []
    log_file = os.path.join("logs", "messages.jsonl")
    if os.path.exists(log_file):
        import json
        with open(log_file, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    entry = json.loads(line.strip())
                    if entry.get("run_id") == run_res.run_id:
                        messages.append(entry)
                except Exception:
                    continue

    trace = parse_trace_from_messages(messages, run_id=run_res.run_id)
    localization = localize(trace)
    latency_sec = compute_detection_latency(trace)

    # Question lookup for gold label
    question_dict = next(
        (q for q in dataset["questions"] if q["claim"] == question or q["qid"] == question),
        {"claim": question, "gold_label": None, "gold_passages": []},
    )

    judge_details = judge_detailed(report_dict, question_dict, llm)
    faith_score = faithfulness_score(report_dict, question_dict, llm, passages_lookup)

    # Determine propagation tracking
    fault_injected = fault_type is not None and fault_type != "none"
    propagation = {
        "fault_injected": fault_injected,
        "injected_at": "Evidence" if fault_injected else None,
        "fault_type": fault_type,
        "severity": severity,
        "detected": run_res.detected,
        "detected_by": run_res.detected_by,
        "detected_at": "Validator / Peer" if run_res.detected else None,
        "stopped_by_guard": run_res.guard_decision in ("RECOVER", "ABSTAIN"),
        "guard_decision": run_res.guard_decision,
        "recovered": run_res.recovered,
        "verified": run_res.verified,
        "abstained": run_res.abstained,
        "reached_synthesis": not run_res.abstained and (not fault_injected or run_res.recovered or not run_res.detected),
    }

    # Extract component outputs
    planner_out = trace.planner_output
    retrieval_out = trace.retrieval_output
    evidence_out = trace.evidence_output
    critical_out = trace.critical_output
    val_out = trace.validator_result
    peer_out = trace.peer_result
    guard_out = trace.guard_decision
    recovery_events = trace.recovery_events
    handoff_msgs = trace.get_messages(sender="Handoff", receiver="Validator")
    handoff_out = handoff_msgs[0].content if handoff_msgs else None

    citations_set = set()
    for sc in (report_dict.get("supporting_claims") or []):
        if isinstance(sc, dict) and sc.get("supporting_reference"):
            citations_set.add(sc["supporting_reference"])

    return {
        "run_id": run_res.run_id,
        "status": "abstained" if run_res.abstained else "completed",
        "final_status": run_res.final_status,
        "recovery_status": run_res.recovery_status,
        "root_cause": run_res.root_cause,
        "question": question,
        "condition": condition,
        "model": run_res.model,
        "answer": report_dict.get("summary"),
        "claims": report_dict.get("supporting_claims", []),
        "citations": sorted(list(citations_set)),
        "guard_decision": run_res.guard_decision,
        "report": report_dict,
        "run_result": run_res.model_dump(),
        "validation": val_out,
        "peer_check": peer_out,
        "peer_consistency": peer_out,
        "guard": guard_out,
        "recovery": recovery_events,
        "trace_messages": [
            {
                "timestamp": m.timestamp,
                "sender": m.sender,
                "receiver": m.receiver,
                "round": m.round,
                "content": m.content,
            }
            for m in trace.messages
        ],
        "trace_summary": trace.summary(),
        "attribution": localization,
        "detection_latency": latency_sec,
        "judge": judge_details,
        "faithfulness": faith_score,
        "components": {
            "planner": planner_out,
            "retrieval": retrieval_out,
            "evidence": evidence_out,
            "critical": critical_out,
            "handoff": handoff_out,
            "validation": val_out,
            "peer": peer_out,
            "guard": guard_out,
            "recovery": recovery_events,
            "synthesis": report_dict,
        },
        "propagation": propagation,
        "total_latency_seconds": total_elapsed,
    }


async def execute_pipeline_streaming(
    question: str,
    condition: str = "C_proposed",
    fault_type: Optional[str] = None,
    fault_location: str = "evidence->validator",
    severity: str = "medium",
    provider: str = "mock",
    model: Optional[str] = None,
    top_k: int = 5,
    seed: int = 42,
    use_nli: bool = False,
    disagreement_threshold: float = DISAGREEMENT_THRESHOLD,
    semantic_threshold: float = 0.25,
    grounding_threshold: float = 0.18,
    api_key: Optional[str] = None,
    event_callback: Optional[Callable[[str, Dict[str, Any]], Any]] = None,
) -> Dict[str, Any]:
    """Streams step-by-step progress events while running the pipeline asynchronously."""
    from datetime import datetime
    run_id = f"RUN-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
    loop = asyncio.get_running_loop()

    def sync_event_bridge(event_type: str, data: Dict[str, Any]):
        if event_callback:
            payload = {"run_id": run_id, **data}
            if asyncio.iscoroutinefunction(event_callback):
                asyncio.run_coroutine_threadsafe(event_callback(event_type, payload), loop)
            else:
                loop.call_soon_threadsafe(event_callback, event_type, payload)

    # Initial run started notification
    sync_event_bridge("run_started", {
        "question": question,
        "condition": condition,
        "fault_type": fault_type,
        "fault_location": fault_location,
        "severity": severity,
        "provider": provider,
    })

    # Run the synchronous pipeline in thread executor with live step-by-step notifications
    result = await loop.run_in_executor(
        None,
        lambda: execute_pipeline_sync(
            question=question,
            condition=condition,
            fault_type=fault_type,
            fault_location=fault_location,
            severity=severity,
            provider=provider,
            model=model,
            top_k=top_k,
            seed=seed,
            use_nli=use_nli,
            disagreement_threshold=disagreement_threshold,
            semantic_threshold=semantic_threshold,
            grounding_threshold=grounding_threshold,
            api_key=api_key,
            run_id=run_id,
            event_callback=sync_event_bridge,
        ),
    )

    sync_event_bridge("judge_completed", {"judge": result["judge"], "faithfulness": result["faithfulness"]})
    sync_event_bridge("attribution_completed", {"attribution": result["attribution"]})
    sync_event_bridge("run_completed", {"result": result})

    return result
