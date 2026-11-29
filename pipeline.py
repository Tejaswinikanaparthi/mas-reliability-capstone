"""
Wires the whole system together. This file should barely change once the
team agrees on it -- everyone else's work plugs INTO this, this doesn't
plug into theirs.

Supports three conditions (matches the experiment design in the project
document):
  A_baseline          -- no validation, no peer check, no intervention
  B_sequential_only   -- sequential validator active, peer check off
  C_proposed          -- both signals active (the actual contribution)

Run this file directly for a quick smoke test:  python pipeline.py
"""

from __future__ import annotations
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
import uuid
import time
from typing import Literal, Optional

from agents.agents import PlannerAgent, EvidenceAgent, CriticalAgent
from llm_client import MockLLMClient
from validation.sequential_validator import validate
from peer_consistency.checker import check as peer_check
from guard.decision import decide, DISAGREEMENT_THRESHOLD
from guard.recovery import recover
from evaluation.logger import log_message, log_run_result, log_event
from schemas.models import RunResult, FaultRecord, ValidationResult, PeerConsistencyResult, GuardDecision
from retrieval.retriever import Index, retrieve
from datetime import datetime

Condition = Literal["A_baseline", "B_sequential_only", "C_proposed", "D_peer_only"]


def _terminal_log(run_id: str, stage: str, message: str, detail: Optional[str] = None):
    """Outputs real structured events to the terminal with high-precision timestamp."""
    now_str = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    prefix = f"[{now_str}] [{run_id}] {stage:18s} | {message}"
    if detail:
        print(f"{prefix}\n                                   |-- {detail}", flush=True)
    else:
        print(prefix, flush=True)


def _safe_validate(val_fn, planner_output, agent_output, agent_name, **kwargs):
    try:
        return val_fn(planner_output, agent_output, agent_name, **kwargs)
    except TypeError:
        # Fallback to minimal positional call if kwargs mismatch
        context = kwargs.get("context")
        try:
            return val_fn(planner_output, agent_output, agent_name, context=context)
        except TypeError:
            return val_fn(planner_output, agent_output, agent_name)


def _safe_peer_check(peer_fn, evidence_output, critical_output, **kwargs):
    try:
        return peer_fn(evidence_output, critical_output, **kwargs)
    except TypeError:
        return peer_fn(evidence_output, critical_output)


def run_pipeline(
    research_question: str,
    condition: Condition = "C_proposed",
    injected_fault: Optional[FaultRecord] = None,
    fault_injector_fn=None,  # callable(evidence_output) -> (mutated_output, FaultRecord), or None
    llm_client=None,
    retrieval_index: Optional[Index] = None,  # pass retrieval.retriever.build_index(...) to turn on RAG
    top_k: int = 5,
    seed: Optional[int] = None,
    corpus_passage_ids: Optional[list[str]] = None,
    use_nli: bool = False,
    semantic_threshold: float = 0.20,
    grounding_threshold: float = 0.18,
    disagreement_threshold: float = DISAGREEMENT_THRESHOLD,
    include_peer_debug: bool = False,
    fault_location: str = "evidence->validator",
    run_id: Optional[str] = None,
    event_callback=None,  # callable(event_type: str, data: dict) -> None
) -> tuple[dict, RunResult]:
    run_id = run_id or f"RUN-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
    start = time.time()

    def notify(event_name: str, stage: str, agent: str, status: str, message: str, data: dict | None = None, detail: str | None = None):
        _terminal_log(run_id, stage, message, detail)
        log_event(run_id, stage, event_name, agent, status, data or {})
        if event_callback:
            try:
                event_callback(event_name, {
                    "run_id": run_id,
                    "stage": stage,
                    "agent": agent,
                    "status": status,
                    "message": message,
                    "data": data or {},
                })
            except Exception:
                pass

    notify("pipeline_started", "Pipeline", "System", "RUNNING", f"Pipeline execution started | Condition: {condition}", {"question": research_question, "condition": condition})
    notify("question_received", "Input", "User", "SUCCESS", f"Research Question: {research_question}")

    if llm_client is None:
        llm = MockLLMClient(seed=seed)
    else:
        llm = llm_client
        if seed is not None and hasattr(llm, "seed") and getattr(llm, "seed", None) is None:
            llm.seed = seed

    planner = PlannerAgent(llm)
    evidence_agent = EvidenceAgent(llm)
    critical_agent = CriticalAgent(llm)

    # 1. Planner decomposes the task
    notify("planner_started", "Planner", "Planner", "RUNNING", "Planner decomposing research question into subtasks")
    planner_output = planner.decompose(research_question)
    if not getattr(planner_output, "topic", None) or len(planner_output.topic.strip()) < 3:
        planner_output.topic = research_question
    if not getattr(planner_output, "subtask_evidence", None) or len(planner_output.subtask_evidence.strip()) < 3:
        planner_output.subtask_evidence = f"Find evidence regarding: {research_question}"
    if not getattr(planner_output, "subtask_critical", None) or len(planner_output.subtask_critical.strip()) < 3:
        planner_output.subtask_critical = f"Find counter-evidence regarding: {research_question}"

    fault_record = injected_fault
    if fault_injector_fn is not None and fault_location.startswith("planner"):
        planner_output, fault_record = fault_injector_fn(planner_output)
        notify("fault_injected", "Fault Injection", "Injector", "WARNING", f"Fault injected at Planner: {fault_record.fault_type}", fault_record.model_dump())

    planner_log = planner_output.model_dump()
    if getattr(planner, "last_call", None):
        planner_log["_prompt"] = planner.last_call
    log_message(run_id, "Planner", "Evidence+Critical", planner_log)
    notify("planner_completed", "Planner", "Planner", "SUCCESS", f"Planner generated subtasks for Evidence and Critical", planner_output.model_dump())

    # 2. Evidence and Critical produce INDEPENDENT outputs (neither sees the other yet).
    context = None
    retrieved_pids = []
    corpus_passages = None
    if retrieval_index is not None:
        notify("retrieval_started", "Retriever", "Retriever", "RUNNING", f"Retrieving top-{top_k} passages from SciFact index")
        context = retrieve(retrieval_index, research_question, k=top_k)
        retrieved_pids = [p["passage_id"] for p in context]
        log_message(run_id, "Retriever", "Evidence+Critical",
                    {"claim": research_question, "passage_ids": retrieved_pids, "passages": context})
        if corpus_passage_ids is None and hasattr(retrieval_index, "passages"):
            corpus_passage_ids = [p["passage_id"] for p in retrieval_index.passages]
        if hasattr(retrieval_index, "passages"):
            corpus_passages = {str(p["passage_id"]): p for p in retrieval_index.passages}
        notify("retrieval_completed", "Retriever", "Retriever", "SUCCESS", f"Retrieved {len(retrieved_pids)} passages: {retrieved_pids}", {"passage_ids": retrieved_pids, "passages": context})

    notify("evidence_started", "Evidence Agent", "Evidence", "RUNNING", "Evidence Agent generating grounded claims")
    evidence_output = evidence_agent.produce(planner_output.subtask_evidence, context=context)
    notify("evidence_completed", "Evidence Agent", "Evidence", "SUCCESS", f"Evidence Agent generated {len(evidence_output.claims)} claims", evidence_output.model_dump())

    notify("critical_started", "Critical Agent", "Critical", "RUNNING", "Critical Agent generating counter-claims")
    critical_output = critical_agent.produce(planner_output.subtask_critical, context=context)
    notify("critical_completed", "Critical Agent", "Critical", "SUCCESS", f"Critical Agent generated {len(critical_output.claims)} counter-claims", critical_output.model_dump())

    # Snapshot pre-fault outputs for handoff comparison
    orig_evidence_dump = evidence_output.model_dump()
    orig_critical_dump = critical_output.model_dump()

    # 2b. Optionally inject a fault into Evidence or Critical output, post-hoc, before validation
    if fault_injector_fn is not None and not fault_location.startswith("planner"):
        if fault_location.startswith("critical"):
            critical_output, fault_record = fault_injector_fn(critical_output)
            notify("fault_injected", "Fault Injection", "Injector", "WARNING", f"Fault injected at Critical: {fault_record.fault_type} ({fault_record.severity})", fault_record.model_dump())
        else:
            evidence_output, fault_record = fault_injector_fn(evidence_output)
            notify("fault_injected", "Fault Injection", "Injector", "WARNING", f"Fault injected at Evidence: {fault_record.fault_type} ({fault_record.severity})", fault_record.model_dump())

    # Log handoff comparison
    log_message(run_id, "Handoff", "Validator", {
        "source": "Critical" if fault_location.startswith("critical") else "Evidence",
        "destination": "Validator",
        "original": orig_critical_dump if fault_location.startswith("critical") else orig_evidence_dump,
        "mutated": critical_output.model_dump() if fault_location.startswith("critical") else evidence_output.model_dump(),
        "fault": fault_record.model_dump() if fault_record else None,
    })

    evidence_log = evidence_output.model_dump()
    if getattr(evidence_agent, "last_call", None):
        evidence_log["_prompt"] = evidence_agent.last_call
    log_message(run_id, "Evidence", "HandoffValidator", evidence_log)

    critical_log = critical_output.model_dump()
    if getattr(critical_agent, "last_call", None):
        critical_log["_prompt"] = critical_agent.last_call
    log_message(run_id, "Critical", "HandoffValidator", critical_log)

    # 3. Sequential validation (conditions B and C)
    notify("validation_started", "Validation", "Validator", "RUNNING", f"Sequential validation started on Evidence output (condition={condition})")
    if condition in ("B_sequential_only", "C_proposed"):
        validation_result = _safe_validate(
            validate,
            planner_output,
            evidence_output,
            "Evidence",
            context=context,
            corpus_passage_ids=corpus_passage_ids,
            corpus_passages=corpus_passages,
            semantic_threshold=semantic_threshold,
            grounding_threshold=grounding_threshold,
            use_nli=use_nli,
        )
    elif condition == "A_baseline":
        validation_result = ValidationResult(valid=True, reason="validation disabled (baseline)")
    else:
        validation_result = ValidationResult(valid=True, reason=f"validation disabled ({condition})")
    log_message(run_id, "Validator", "Guard", validation_result.model_dump())
    val_status = "SUCCESS" if validation_result.valid else "FAIL"
    notify("validation_completed", "Validation", "Validator", val_status, f"Sequential validation: {'PASS' if validation_result.valid else 'FAIL'} | Reason: {validation_result.reason}", validation_result.model_dump(), detail=f"failed_checks={validation_result.failed_checks}")

    # 4. Peer-consistency check (conditions C and D)
    notify("peer_check_started", "Peer Check", "PeerChecker", "RUNNING", "Peer consistency check comparing Evidence vs Critical")
    if condition in ("C_proposed", "D_peer_only"):
        peer_result = _safe_peer_check(
            peer_check,
            evidence_output,
            critical_output,
            context=context,
            disagreement_threshold=disagreement_threshold,
            use_nli=use_nli,
            include_debug=include_peer_debug,
        )
    else:
        peer_result = PeerConsistencyResult(disagreement_score=0.0)
    log_message(run_id, "PeerConsistency", "Guard", peer_result.model_dump())
    peer_flagged = peer_result.disagreement_score > disagreement_threshold
    peer_status = "WARNING" if peer_flagged else "SUCCESS"
    notify("peer_check_completed", "Peer Check", "PeerChecker", peer_status, f"Peer check completed | Disagreement = {peer_result.disagreement_score:.3f} (Threshold = {disagreement_threshold})", peer_result.model_dump(), detail=f"flagged_claim_pairs={len(peer_result.flagged_claim_pairs)}")

    # 5. Guard decision
    notify("guard_started", "Safety Guard", "Guard", "RUNNING", "Guard evaluating sequential validation & peer consistency signals")
    if condition == "A_baseline":
        guard_result = GuardDecision(decision="ALLOW", explanation="baseline: no guard active")
    else:
        guard_result = decide(validation_result, peer_result, disagreement_threshold=disagreement_threshold)
    log_message(run_id, "Guard", "Pipeline", guard_result.model_dump())
    notify("guard_decision", "Safety Guard", "Guard", guard_result.decision, f"Guard Decision: {guard_result.decision} (Triggered by: {guard_result.triggered_by})", guard_result.model_dump(), detail=guard_result.explanation)

    # 6. Recovery: if the guard says RECOVER, regenerate Evidence's output
    # 6. Recovery: if the guard says RECOVER, regenerate Evidence's output
    recovered = verified = abstained = False
    final_evidence_output = evidence_output
    last_reval: Optional[ValidationResult] = None
    last_re_peer: Optional[PeerConsistencyResult] = None

    if guard_result.decision == "ABSTAIN":
        abstained = True
    elif guard_result.decision == "RECOVER":
        notify("recovery_started", "Recovery", "RecoveryModule", "RUNNING", f"Attempting autonomous recovery (Triggered by: {guard_result.triggered_by})")

        recovery_info = {
            "reason": validation_result.reason if not validation_result.valid else f"Peer disagreement ({peer_result.disagreement_score:.3f} > {disagreement_threshold})",
            "failed_checks": validation_result.failed_checks,
            "allowed_pids": retrieved_pids,
            "triggered_by": guard_result.triggered_by,
        }

        def regenerate_fn(_current_output, attempt=0):
            try:
                return evidence_agent.produce(
                    planner_output.subtask_evidence,
                    context=context,
                    is_recovery=True,
                    recovery_info=recovery_info,
                )
            except TypeError:
                return evidence_agent.produce(
                    planner_output.subtask_evidence,
                    context=context,
                    is_recovery=True,
                )

        def verify_fn(new_output):
            nonlocal last_reval, last_re_peer
            last_reval = _safe_validate(
                validate,
                planner_output,
                new_output,
                "Evidence",
                context=context,
                corpus_passage_ids=corpus_passage_ids,
                corpus_passages=corpus_passages,
                semantic_threshold=semantic_threshold,
                grounding_threshold=grounding_threshold,
                use_nli=use_nli,
            )
            last_re_peer = _safe_peer_check(
                peer_check,
                new_output,
                critical_output,
                disagreement_threshold=disagreement_threshold,
                use_nli=use_nli,
            )
            val_ok = bool(last_reval.valid)
            peer_ok = bool(last_re_peer.disagreement_score <= disagreement_threshold)

            if condition == "B_sequential_only":
                return peer_ok
            if condition == "D_peer_only":
                return peer_ok
            # For C_proposed: follow independent verification contract (never verify with same signal that flagged)
            if "sequential" in guard_result.triggered_by and "peer" in guard_result.triggered_by:
                return val_ok and peer_ok
            if "sequential" in guard_result.triggered_by:
                return peer_ok
            if "peer" in guard_result.triggered_by:
                return val_ok
            return val_ok and peer_ok

        final_evidence_output, recovered, verified, abstained = recover(
            evidence_output, regenerate_fn, verify_fn, guard_result.triggered_by
        )

        if last_reval is not None:
            reval_status = "SUCCESS" if last_reval.valid else "FAIL"
            notify(
                "revalidation_completed",
                "Re-validation",
                "Validator",
                reval_status,
                f"Re-validation: {'PASS' if last_reval.valid else 'FAIL'} | Reason: {last_reval.reason}",
                last_reval.model_dump(),
            )

        rec_status = "SUCCESS" if (recovered and verified) else ("ABSTAIN" if abstained else "FAIL")
        notify("recovery_completed", "Recovery", "RecoveryModule", rec_status, f"Recovery completed: recovered={recovered}, verified={verified}, abstained={abstained}", {
            "recovered": recovered,
            "verified": verified,
            "abstained": abstained,
            "triggered_by": guard_result.triggered_by,
            "revalidation": last_reval.model_dump() if last_reval else None,
        })
        log_message(run_id, "Recovery", "Evidence", {
            "recovered": recovered,
            "verified": verified,
            "abstained": abstained,
            "triggered_by": guard_result.triggered_by,
            "revalidation": last_reval.model_dump() if last_reval else None,
        })

    # 7. Planner synthesis
    notify("synthesis_started", "Final Report", "Planner", "RUNNING", "Planner synthesizing final report")
    if abstained:
        final_report_dict = {"summary": None, "supporting_claims": [], "abstained": True}
        log_message(run_id, "Planner", "FinalReport", final_report_dict)
        notify("synthesis_completed", "Final Report", "Planner", "ABSTAIN", "Controlled abstention report generated", final_report_dict)
    else:
        final_report = planner.synthesize(final_evidence_output, critical_output, question=research_question)
        final_report_dict = final_report.model_dump()
        log_message(run_id, "Planner", "FinalReport", final_report_dict)
        notify("synthesis_completed", "Final Report", "Planner", "SUCCESS", f"Final report synthesized with {len(final_report.supporting_claims)} claims", final_report_dict)

    detected = guard_result.decision != "ALLOW"
    detected_by = "none"
    if detected:
        if "sequential" in guard_result.triggered_by and "peer" in guard_result.triggered_by:
            detected_by = "both"
        elif "sequential" in guard_result.triggered_by:
            detected_by = "sequential"
        elif "peer" in guard_result.triggered_by:
            detected_by = "peer"

    # Determine final observability status and root cause
    if abstained:
        final_guard_decision = "ABSTAIN"
        final_status = "ABSTAINED"
        recovery_status = "FAILED" if guard_result.decision == "RECOVER" else "NOT_REQUIRED"
        if not validation_result.valid and peer_flagged:
            root_cause = f"Both sequential validation ({validation_result.reason}) and peer consistency contradiction (disagreement={peer_result.disagreement_score:.3f}) detected unrecoverable divergence."
        elif not validation_result.valid:
            root_cause = f"Sequential validation failure: {validation_result.reason}"
        elif peer_flagged:
            root_cause = f"Peer consistency contradiction: disagreement={peer_result.disagreement_score:.3f} > {disagreement_threshold}."
        else:
            root_cause = "Autonomous recovery could not satisfy reliability verification criteria after maximum retry budget."
    elif recovered and verified:
        final_guard_decision = "ALLOW"
        final_status = "ACCEPTED_AFTER_RECOVERY"
        recovery_status = "SUCCESS"
        root_cause = None
    elif guard_result.decision == "ALLOW":
        final_guard_decision = "ALLOW"
        final_status = "ACCEPTED"
        recovery_status = "NOT_REQUIRED"
        root_cause = None
    else:
        final_guard_decision = guard_result.decision
        final_status = "COMPLETED"
        recovery_status = "NOT_REQUIRED"
        root_cause = None

    model_name = getattr(llm, "model", None) or getattr(llm, "model_name", None) or llm.__class__.__name__
    effective_seed = seed if seed is not None else getattr(llm, "seed", None)

    # Token and LLM telemetry accounting
    llm_usage = getattr(llm, "usage", None)
    if llm_usage is not None:
        p_tokens = int(getattr(llm_usage, "prompt_tokens", 0))
        c_tokens = int(getattr(llm_usage, "completion_tokens", 0))
        t_tokens = int(getattr(llm_usage, "total_tokens", 0))
        n_calls = int(getattr(llm_usage, "llm_calls", 0))
        usage_avail = bool(getattr(llm_usage, "available", False))
    else:
        p_tokens = int(getattr(llm, "prompt_tokens", 0))
        c_tokens = int(getattr(llm, "completion_tokens", 0))
        t_tokens = int(getattr(llm, "total_tokens", 0))
        n_calls = int(getattr(llm, "calls", 0))
        usage_avail = bool(t_tokens > 0)

    result = RunResult(
        run_id=run_id,
        condition=condition,
        fault=fault_record,
        detected=detected,
        detected_by=detected_by,
        guard_decision=guard_result.decision,
        recovered=recovered,
        verified=verified,
        abstained=abstained,
        disagreement_score=float(peer_result.disagreement_score),
        validation_reason=validation_result.reason,
        model=model_name,
        seed=effective_seed,
        retrieved_passages=retrieved_pids,
        latency_seconds=time.time() - start,
        prompt_tokens=p_tokens,
        completion_tokens=c_tokens,
        total_tokens=t_tokens,
        llm_calls=n_calls,
        token_usage_available=usage_avail,
        final_status=final_status,
        recovery_status=recovery_status,
        root_cause=root_cause,
        revalidation_reason=last_reval.reason if last_reval else None,
        revalidation_valid=last_reval.valid if last_reval else None,
    )
    log_run_result(result.model_dump())
    notify("pipeline_completed", "Pipeline", "System", "COMPLETED", f"Pipeline completed in {result.latency_seconds:.3f}s | Final status: {result.final_status} | Guard: {result.guard_decision}", result.model_dump())
    return final_report_dict, result


if __name__ == "__main__":
    print("Running end-to-end smoke test with MockLLMClient (no API key needed)...\n")
    report, result = run_pipeline(
        "Write a comparison between GPT-4 and Gemini using at least 5 research papers, under a 50000 budget.",
        condition="C_proposed",
        seed=42,
    )
    print("Final report:", report)
    print("\nRun result:", result.model_dump())
    print("\nCheck logs/messages.jsonl and logs/runs.jsonl for the full trace.")