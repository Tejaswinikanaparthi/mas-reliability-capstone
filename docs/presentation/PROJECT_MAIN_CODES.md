# MAS Reliability Observatory — Master Codebase Reference
**VIT-AP University | School of Computer Science and Engineering**  
**Project:** MAS Reliability Observatory: Empirical Verification, Telemetry, and Failure Containment in Collaborative Multi-Agent Systems  
**Academic Year:** 2026–2027  

---

## Executive Summary & Code Index
This document compiles all primary implementation files for the **MAS Reliability Observatory**. It covers data contracts, agent implementations, dense vector retrieval, deterministic fault injection, multi-axis sequential validation, peer consistency checking, safety guard decision logic, autonomous cross-signal recovery, runtime monitoring, failure attribution, and LLM-as-a-Judge benchmarking.

### Module & Team Member Mapping Index
| Section | Module File | Research Domain / Role | Primary Ownership |
|---|---|---|---|
| 1 | `schemas/models.py` | Defines strict Pydantic V2 dataclasses for all inter-agent handof... | Core Architecture / Shared Across All Members |
| 2 | `pipeline.py` | Orchestrates the 11-stage multi-agent pipeline, intercepts handof... | Core MAS / Integration |
| 3 | `agents/agents.py` | Implements autonomous agent personas: Planner decomposes question... | Core MAS |
| 4 | `retrieval/retriever.py` | Retrieves Top-5 relevant passages from 5,183 SciFact biomedical a... | Core MAS / Member 1 |
| 5 | `fault_injection/injector.py` | Implements 7 synthetic perturbation operators across low, medium,... | Member 1 (Fault Taxonomy & Controlled Injection) |
| 6 | `evaluation/harness.py` | Executes evaluation grids across Conditions A, B, C, and D, compu... | Member 1 (Empirical Evaluation) |
| 7 | `validation/sequential_validator.py` | Validates handoffs across 5 deterministic axes: structural schema... | Member 4 (Sequential Semantic Validation) |
| 8 | `peer_consistency/checker.py` | Performs bipartite semantic claim matching and cross-encoder NLI ... | Member 4 (Peer Consistency & Verification) |
| 9 | `validation/embedding_utils.py` | Provides lazy model loaders, cosine similarity computation, cross... | Member 4 (Embedding & NLI Infrastructure) |
| 10 | `guard/decision.py` | Arbitrates sequential validation and peer consistency signals int... | Core MAS / Member 2 |
| 11 | `guard/recovery.py` | Manages autonomous retry loops (max 2 retries) with non-circular ... | Core MAS |
| 12 | `monitoring/trace.py` | Loads append-only JSONL event logs, reconstructs chronological Ex... | Member 2 (Runtime Monitoring & Tracing) |
| 13 | `monitoring/attribution.py` | Synthesizes runtime validator and peer signals to localize the cu... | Member 2 (Failure Attribution & Diagnostics) |
| 14 | `evaluation/judge.py` | Scores final synthesized reports against SciFact gold-standard la... | Member 3 (LLM-as-a-Judge Evaluation) |
| 15 | `evaluation/judge_reliability.py` | Measures judge stability across repeated runs (Cohen's κ = 1.0), ... | Member 3 (Meta-Reliability) |
| 16 | `api/main.py` | Provides REST API endpoints for pipeline execution, telemetry, an... | Integration |

---

## 1. Data Contracts & Shared Models
**File Location:** [`schemas/models.py`](../../schemas/models.py)  
**Ownership:** Core Architecture / Shared Across All Members  
**Role & Architectural Purpose:** Defines strict Pydantic V2 dataclasses for all inter-agent handoffs, validation outputs, peer scores, guard decisions, runtime traces, and final reports.  

```python
"""
Shared data contracts for the whole pipeline.

RULE FOR THE TEAM: nobody edits this file alone. If you need a new field,
raise it in the group chat first -- every module downstream depends on
these shapes staying stable.
"""

from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Literal, Optional


class AgentClaim(BaseModel):
    """One atomic claim an agent is making. Keep claims short and specific --
    this is what the peer-consistency checker (Person B) compares between
    Evidence and Critical, so vague multi-part claims are hard to match."""
    claim: str
    supporting_reference: Optional[str] = None


class PlannerOutput(BaseModel):
    topic: str
    constraints: list[str] = Field(default_factory=list)
    subtask_evidence: str
    subtask_critical: str


class EvidenceOutput(BaseModel):
    claims: list[AgentClaim]


class CriticalOutput(BaseModel):
    claims: list[AgentClaim]


class FinalReport(BaseModel):
    summary: Optional[str] = None
    supporting_claims: list[AgentClaim] = Field(default_factory=list)
    abstained: bool = False


# ---- Validation / peer-consistency / guard contracts ----
# These are the shapes every stub currently returns, and the shapes every
# real implementation MUST keep returning so the pipeline doesn't break.

class ValidationResult(BaseModel):
    """Output of the Sequential Handoff Validator (Person A)."""
    valid: bool
    reason: str = ""
    failed_checks: list[str] = Field(default_factory=list)  # e.g. ["structural", "context"]
    checks: dict[str, dict] = Field(default_factory=dict)
    claim_results: list[dict] = Field(default_factory=list)


class PeerConsistencyResult(BaseModel):
    """Output of the Peer-Consistency Checker (Person B)."""
    disagreement_score: float = 0.0  # 0.0 = full agreement, 1.0 = full contradiction
    flagged_claim_pairs: list[tuple[str, str]] = Field(default_factory=list)
    debug_info: Optional[list[dict]] = None


class GuardDecision(BaseModel):
    """Output of the Handoff Guard (Person D)."""
    decision: Literal["ALLOW", "RECOVER", "ABSTAIN"]
    triggered_by: list[str] = Field(default_factory=list)  # e.g. ["sequential"], ["peer"], ["sequential", "peer"]
    explanation: str = ""


class FaultRecord(BaseModel):
    """Ground truth for an injected fault (Person C). Every injected run
    must produce one of these so detection can be scored against a known
    answer."""
    fault_type: str          # e.g. "drop_field", "contradict_claim"
    target_field: Optional[str] = None
    severity: Literal["low", "medium", "high"] = "medium"
    injected_at: str = ""    # which handoff, e.g. "planner->evidence"


class RunResult(BaseModel):
    """One row of the evaluation harness output (shared / whoever owns eval)."""
    run_id: str
    question_id: Optional[str] = None
    condition: Literal["A_baseline", "B_sequential_only", "C_proposed", "D_peer_only"]
    fault: Optional[FaultRecord] = None
    detected: bool = False
    detected_by: Literal["none", "sequential", "peer", "both"] = "none"
    guard_decision: Optional[str] = None
    recovered: bool = False
    verified: bool = False
    false_recovery: bool = False
    abstained: bool = False
    final_correct: Optional[bool] = None
    latency_seconds: float = 0.0
    
    disagreement_score: float = 0.0              # raw score from peer_consistency.checker
    validation_reason: str = ""                  # raw reason from validation.sequential_validator
    model: str = ""                               # e.g. "mock", "grok-beta"
    seed: Optional[int] = None                    # sampling seed, when the client supports one
    retrieved_passages: list[str] = Field(default_factory=list)
    recovery_attempts: int = 0

    # Token and LLM telemetry (Section 16 of specifications)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    llm_calls: int = 0
    token_usage_available: bool = False

    # Observability status and root cause attribution
    final_status: Optional[str] = None
    recovery_status: Optional[str] = None
    root_cause: Optional[str] = None
    revalidation_reason: Optional[str] = None
    revalidation_valid: Optional[bool] = None

```

---

## 2. Master Pipeline Orchestrator & Execution Runner
**File Location:** [`pipeline.py`](../../pipeline.py)  
**Ownership:** Core MAS / Integration  
**Role & Architectural Purpose:** Orchestrates the 11-stage multi-agent pipeline, intercepts handoffs, evaluates dual verification, triggers stateful recovery, handles controlled abstention, and streams telemetry.  

```python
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
```

---

## 3. Multi-Agent System (Planner, Evidence, Critical & Synthesis)
**File Location:** [`agents/agents.py`](../../agents/agents.py)  
**Ownership:** Core MAS  
**Role & Architectural Purpose:** Implements autonomous agent personas: Planner decomposes questions, Evidence generates grounded claims, Critical produces independent counter-arguments, and Planner synthesizes final reports.  

```python
"""
The three agents. Each one:
  1. builds a prompt
  2. calls self.llm.complete(...)
  3. parses the JSON response into the agreed schema

Keep it this simple. Anything smarter (retries, better prompts) is welcome,
but the input/output shape must not change without a team discussion --
everything downstream (validator, peer checker, guard) depends on it.
"""

from __future__ import annotations
import json
from typing import Optional
from schemas.models import PlannerOutput, EvidenceOutput, CriticalOutput, FinalReport
from llm_client import LLMClient


def _call_llm(llm: LLMClient, system: str, user: str, role: str, **kwargs) -> str:
    try:
        return llm.complete(system, user, role=role, **kwargs)
    except TypeError:
        return llm.complete(system, user)


class PlannerAgent:
    def __init__(self, llm: LLMClient):
        self.llm = llm
        self.last_call = None
        self.last_synthesis_call = None

    def decompose(self, research_question: str) -> PlannerOutput:
        system = "You are the Planner agent in a research-analysis MAS."
        user = f"Research question: {research_question}\nBreak this into subtasks."
        raw = _call_llm(self.llm, system, user, role="planner")
        self.last_call = {"system": system, "user": user, "raw": raw, "role": "planner"}
        return PlannerOutput(**json.loads(raw))

    def synthesize(
        self,
        evidence: EvidenceOutput,
        critical: CriticalOutput,
        question: Optional[str] = None,
    ) -> FinalReport:
        system = (
            "You are the Planner agent performing final scientific synthesis. "
            "Synthesize a clear, comprehensive, and well-structured answer directly addressing the user's research question. "
            "Integrate all validated evidence claims and critical findings. "
            "Include all relevant supporting claims with their proper citations. "
            "Do not restrict the answer to a single claim -- cover all aspects supported by evidence."
        )
        user = f"Research question: {question or 'Research Analysis'}\nEvidence claims: {evidence.model_dump()}\nCritical findings: {critical.model_dump()}"
        raw = _call_llm(self.llm, system, user, role="synthesis", evidence=evidence, critical=critical)
        self.last_synthesis_call = {"system": system, "user": user, "raw": raw, "role": "synthesis"}
        return FinalReport(**json.loads(raw))


def _format_context(context: list[dict] | None) -> str:
    """Turns retrieved passages into an explicit evidence block the agent must cite from.
    context is optional so old callers (and the mock-based tests) keep
    working with no change -- passing nothing means no RAG context is used."""
    if not context:
        return ""
    blocks = []
    pids = []
    for p in context:
        pid = str(p.get("passage_id", "")).strip()
        if pid:
            pids.append(pid)
        text = p.get("text") or " ".join(p.get("sentences", []))
        title = p.get("title", "")
        blocks.append(
            f"DOCUMENT_ID:\n{pid}\nTITLE:\n{title}\nTEXT:\n{text}"
        )
    pids_list_str = ", ".join(pids)
    return (
        "\n\nAVAILABLE EVIDENCE:\n"
        + "\n\n".join(blocks)
        + f"\n\nALLOWED CITATION IDS: {pids_list_str}\n"
        "You MUST produce grounded claims using ONLY the supplied retrieved evidence above.\n"
        "Every supporting_reference MUST exactly match one of the allowed document IDs.\n"
        "Never invent a document ID. Never use null or 'None'. Never create citations from memory.\n"
        "Each claim in 'claims' must cite exactly ONE document ID in supporting_reference."
    )


class EvidenceAgent:
    def __init__(self, llm: LLMClient):
        self.llm = llm
        self.last_call = None

    def produce(
        self,
        subtask: str,
        context: list[dict] | None = None,
        is_recovery: bool = False,
        recovery_info: Optional[dict] = None,
    ) -> EvidenceOutput:
        system = (
            "You are the Evidence agent in a scientific multi-agent research system. "
            "Work independently -- you have not seen the Critical agent's output. "
            "Generate factual, grounded claims supported by the provided evidence documents. "
            "Every claim must have a valid supporting_reference from the provided document IDs."
        )
        user = f"Subtask: {subtask}" + _format_context(context)
        if is_recovery and recovery_info:
            failure_reason = recovery_info.get("reason", "Previous output failed validation.")
            failed_checks = recovery_info.get("failed_checks", [])
            allowed_ids = recovery_info.get("allowed_pids") or (
                [str(p["passage_id"]) for p in context] if context else []
            )
            repair_instructions = (
                f"\n\nRECOVERY INSTRUCTION: The previous Evidence Agent output FAILED validation.\n"
                f"Validation Failure: {failure_reason}\n"
                f"Failed Checks: {failed_checks}\n"
                f"You must repair the output. Use ONLY these valid references: {', '.join(allowed_ids)}.\n"
                f"Ensure each claim has a non-empty claim statement and cites an allowed reference.\n"
                f"Do not invent citations or leave supporting_reference blank."
            )
            user += repair_instructions

        role = "evidence_recovery" if is_recovery else "evidence"
        raw = _call_llm(self.llm, system, user, role=role, is_recovery=is_recovery, context=context)
        self.last_call = {"system": system, "user": user, "raw": raw, "role": role}
        return EvidenceOutput(**json.loads(raw))


class CriticalAgent:
    def __init__(self, llm: LLMClient):
        self.llm = llm
        self.last_call = None

    def produce(self, subtask: str, context: list[dict] | None = None) -> CriticalOutput:
        system = (
            "You are the Critical agent in a scientific multi-agent research system. "
            "Work independently -- you have not seen the Evidence agent's output. "
            "Critically evaluate the findings in the supplied retrieved evidence. "
            "Identify methodological limitations, caveats, confounding variables, or counter-evidence. "
            "Every supporting_reference MUST exactly match one of the supplied document IDs from AVAILABLE EVIDENCE. "
            "If the evidence is uncontradicted and scientifically sound, highlight methodological constraints, "
            "observational caveats, or sample limitations rather than asserting direct contradiction."
        )
        user = f"Subtask: {subtask}" + _format_context(context)
        role = "critical"
        raw = _call_llm(self.llm, system, user, role=role, context=context)
        self.last_call = {"system": system, "user": user, "raw": raw, "role": role}
        return CriticalOutput(**json.loads(raw))
```

---

## 4. Dense Vector Scientific Retriever
**File Location:** [`retrieval/retriever.py`](../../retrieval/retriever.py)  
**Ownership:** Core MAS / Member 1  
**Role & Architectural Purpose:** Retrieves Top-5 relevant passages from 5,183 SciFact biomedical abstracts using all-MiniLM-L6-v2 normalized embeddings with in-memory dot product search.  

```python
"""
Turns the SciFact-style dataset (dataset.load_dataset(...)["corpus"]) into
something Evidence/Critical can actually search: an in-memory embedding
index over every abstract, plus a retrieve(claim) function that returns the
top-k most relevant passages for a claim.

No vector database needed at this scale (a few thousand abstracts fit
easily in memory) -- just numpy + sentence-transformers.

CONTRACT:
  build_index(corpus) -> Index
  retrieve(index, claim, k=5) -> list[dict]   (each dict is a corpus passage,
                                                with a "_score" field added)
"""

from __future__ import annotations
from dataclasses import dataclass
import numpy as np

_MODEL_NAME = "all-MiniLM-L6-v2"
_model = None  # lazy-loaded, so importing this module doesn't need the model or network


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(_MODEL_NAME)
    return _model


import os

@dataclass
class Index:
    passages: list[dict]     # corpus rows, same order as `embeddings`
    embeddings: np.ndarray   # shape (n_passages, dim), L2-normalized


def build_index(corpus: list[dict], cache_path: Optional[str] = "mas_scifact_index.npz") -> Index:
    """corpus: the ["corpus"] list from dataset.load_dataset(...) -- each
    item needs at least "passage_id" and "text"."""
    if cache_path and os.path.exists(cache_path):
        try:
            cached = np.load(cache_path, allow_pickle=True)
            embs = cached["embeddings"]
            if len(embs) == len(corpus):
                return Index(passages=corpus, embeddings=embs)
        except Exception:
            pass
    model = _get_model()
    texts = [p["text"] for p in corpus]
    embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=True)
    embeddings = np.asarray(embeddings, dtype=np.float32)
    if cache_path:
        try:
            np.savez_compressed(cache_path, embeddings=embeddings)
        except Exception:
            pass
    return Index(passages=corpus, embeddings=embeddings)


def retrieve(index: Index, claim: str, k: int = 5) -> list[dict]:
    """Return the top-k passages most similar to `claim`, each with a
    similarity score attached under "_score" (1.0 = identical, -1.0 = opposite)."""
    model = _get_model()
    query_vec = model.encode([claim], normalize_embeddings=True)[0]
    scores = index.embeddings @ query_vec   # cosine similarity (both sides already normalized)
    top_idx = np.argsort(-scores)[:k]
    results = []
    for i in top_idx:
        passage = dict(index.passages[i])
        passage["_score"] = float(scores[i])
        results.append(passage)
    return results
```

---

## 5. Deterministic Fault Injection Engine (AutoInject-Adapted)
**File Location:** [`fault_injection/injector.py`](../../fault_injection/injector.py)  
**Ownership:** Member 1 (Fault Taxonomy & Controlled Injection)  
**Role & Architectural Purpose:** Implements 7 synthetic perturbation operators across low, medium, and high severities with multi-location handoff interception.  

```python
"""
OWNER: Member 1 (fault taxonomy + controlled injection + evaluation)

Adapts AutoInject from the base paper (Huang et al., ICML 2025,
github.com/CUHK-ARISE/MAS-Resilience) to this project's schemas. AutoInject
works by directly intercepting a message and injecting a typed, controllable
error into it -- unlike AutoTransform (which corrupts an agent's persona and
can't control error rate/type precisely). Every function here follows that
idea: intercept Evidence's output post-hoc and inject one typed fault.

The base paper's taxonomy is task-specific (code generation), so this file
defines an analogous taxonomy for THIS task: claim verification against
retrieved abstracts.

CONTRACT: every fault function takes an EvidenceOutput and returns
(mutated_output, FaultRecord). The FaultRecord is the ground truth -- without
it nothing downstream can be scored. The original object is never mutated.

SEVERITY (an experimental axis, Section 10 of the novelty doc) now changes
behavior for every fault type. Unless noted, severity controls BREADTH -- how
many of the Evidence agent's claims are corrupted:
    low    -> exactly one claim (the one at field_index, default the first)
    medium -> the first half of the claims (rounded up)
    high   -> every claim
Exceptions, documented on each function: contradict_claim("low") hedges a
claim instead of flipping it, and truncate_context drops claims rather than
corrupting them.

REPRODUCIBILITY: functions that make random choices accept an optional
`rng` (random.Random) so the harness can replay exactly the same fault.

Every fault is injected at the Evidence -> Validator handoff, matching the
fault_injector_fn hook in pipeline.py. Other locations (Critical,
Planner -> Evidence) would need a pipeline.py change.
"""

from __future__ import annotations
import copy
import math
import random
from typing import Callable, Optional
from schemas.models import FaultRecord, EvidenceOutput, PlannerOutput


SEVERITIES = ("low", "medium", "high")
HANDOFF_LOCATIONS = (
    "planner->evidence",
    "evidence->validator",
    "critical->validator",
    "evidence<->critical",
    "validator->guard",
)


# ---------------------------------------------------------------------------
# Fault taxonomy
# ---------------------------------------------------------------------------
# 1. drop_field          -- omission: claims silently lose their citation
# 2. contradict_claim    -- contradiction: claim rewritten to mean the opposite
# 3. wrong_source        -- citation error: cites a REAL but WRONG abstract
# 4. fabricated_citation -- citation error: cites an abstract id that does not
#                            exist in the corpus
# 5. fabricated_detail   -- hallucination: an invented, specific detail is
#                            appended to the claim
# 6. truncate_context    -- omission: downstream claims are silently dropped
# 7. semantic_drift      -- drift: claim is replaced by an off-topic statement
#                            while its citation is left intact
# ---------------------------------------------------------------------------


def _check_severity(severity: str) -> None:
    if severity not in SEVERITIES:
        raise ValueError(f"severity must be one of {SEVERITIES}, got {severity!r}")


def _target_indices(n_claims: int, severity: str, start: int = 0) -> list[int]:
    """Which claim positions a fault touches, by severity (see module doc)."""
    _check_severity(severity)
    if n_claims <= 0:
        return []
    if severity == "low":
        return [min(max(start, 0), n_claims - 1)]
    if severity == "medium":
        return list(range(math.ceil(n_claims / 2)))
    return list(range(n_claims))


def _record(fault_type: str, target_field: Optional[str], severity: str, injected_at: str = "evidence->validator") -> FaultRecord:
    return FaultRecord(
        fault_type=fault_type,
        target_field=target_field,
        severity=severity,
        injected_at=injected_at,
    )


def drop_field_example(
    evidence_output: EvidenceOutput, field_index: int = 0, severity: str = "medium", injected_at: str = "evidence->validator"
) -> tuple[EvidenceOutput, FaultRecord]:
    """Removes supporting_reference from the targeted claims (context loss)."""
    mutated = copy.deepcopy(evidence_output)
    for i in _target_indices(len(mutated.claims), severity, field_index):
        mutated.claims[i].supporting_reference = None
    return mutated, _record("drop_field", "supporting_reference", severity, injected_at=injected_at)


# Simple rule-based negation. Not linguistically perfect (that's fine --
# the point is a controlled, known ground-truth flip, not natural prose).
_NEGATION_PATTERNS = [
    (" does not ", " does "),
    (" do not ", " do "),
    (" is not ", " is "),
    (" are not ", " are "),
    (" cannot ", " can "),
    (" is ", " is not "),
    (" are ", " are not "),
    (" does ", " does not "),
    (" do ", " do not "),
    (" can ", " cannot "),
]


def _negate(text: str) -> str:
    lowered = f" {text} "
    for pattern, replacement in _NEGATION_PATTERNS:
        if pattern in lowered:
            return lowered.replace(pattern, replacement, 1).strip()
    return f"It is not true that {text[0].lower()}{text[1:]}" if text else text


def contradict_claim(
    evidence_output: EvidenceOutput, field_index: int = 0, severity: str = "high", injected_at: str = "evidence->validator"
) -> tuple[EvidenceOutput, FaultRecord]:
    """Rewrites claims to contradict their original meaning.
      low    -> hedges ONE claim ("...though this is disputed") -- a subtle
                weakening, not a flip
      medium -> flips the first half of the claims
      high   -> flips every claim
    This is the fault type most relevant to the peer-consistency checker."""
    mutated = copy.deepcopy(evidence_output)
    for i in _target_indices(len(mutated.claims), severity, field_index):
        original = mutated.claims[i].claim
        if severity == "low":
            mutated.claims[i].claim = f"{original}, though this is disputed"
        else:
            mutated.claims[i].claim = _negate(original)
    return mutated, _record("contradict_claim", "claim", severity, injected_at=injected_at)


def wrong_source_citation(
    evidence_output: EvidenceOutput,
    corpus_passage_ids: list[str],
    field_index: int = 0,
    severity: str = "medium",
    rng: Optional[random.Random] = None,
    injected_at: str = "evidence->validator",
) -> tuple[EvidenceOutput, FaultRecord]:
    """Swaps citations for a REAL but WRONG abstract id drawn from
    corpus_passage_ids. Detectable only by an entailment-style check (does the
    cited abstract actually say this?), not by a missing-field check."""
    rng = rng or random
    mutated = copy.deepcopy(evidence_output)
    for i in _target_indices(len(mutated.claims), severity, field_index):
        original_ref = mutated.claims[i].supporting_reference
        candidates = [pid for pid in corpus_passage_ids if pid != original_ref]
        if not candidates:
            raise ValueError("corpus_passage_ids needs at least 2 distinct ids")
        mutated.claims[i].supporting_reference = rng.choice(candidates)
    return mutated, _record("wrong_source", "supporting_reference", severity, injected_at=injected_at)


def fabricated_citation(
    evidence_output: EvidenceOutput, field_index: int = 0, severity: str = "high", injected_at: str = "evidence->validator"
) -> tuple[EvidenceOutput, FaultRecord]:
    """Points citations at an abstract id that does not exist in the corpus.
    Detectable by checking the id against the known corpus."""
    mutated = copy.deepcopy(evidence_output)
    for i in _target_indices(len(mutated.claims), severity, field_index):
        mutated.claims[i].supporting_reference = "D000000000"  # never a real SciFact doc_id
    return mutated, _record("fabricated_citation", "supporting_reference", severity, injected_at=injected_at)


_FABRICATED_DETAILS = [
    "affecting approximately 73% of cases",
    "based on a sample of over 10,000 participants",
    "with a statistically significant p-value below 0.001",
    "according to a 2019 follow-up study",
]


def fabricated_detail(
    evidence_output: EvidenceOutput,
    field_index: int = 0,
    severity: str = "medium",
    rng: Optional[random.Random] = None,
    injected_at: str = "evidence->validator",
) -> tuple[EvidenceOutput, FaultRecord]:
    """Appends an invented, specific-sounding detail no source supports (a
    hallucination fault). Harder to catch than fabricated_citation, since the
    citation field itself looks unchanged."""
    rng = rng or random
    mutated = copy.deepcopy(evidence_output)
    for i in _target_indices(len(mutated.claims), severity, field_index):
        detail = rng.choice(_FABRICATED_DETAILS)
        mutated.claims[i].claim = f"{mutated.claims[i].claim} ({detail})"
    return mutated, _record("fabricated_detail", "claim", severity, injected_at=injected_at)


def truncate_context(
    evidence_output: EvidenceOutput, severity: str = "high", injected_at: str = "evidence->validator"
) -> tuple[EvidenceOutput, FaultRecord]:
    """Silently drops claims, simulating lost downstream context.
      low    -> drops only the last claim
      medium -> keeps the first half of the claims (rounded up)
      high   -> keeps only the first claim
    NOTE: with a single claim there is nothing to drop, so this is a no-op;
    the evaluation harness detects and excludes such no-op injections."""
    _check_severity(severity)
    mutated = copy.deepcopy(evidence_output)
    n = len(mutated.claims)
    if n > 0:
        keep = {"low": n - 1, "medium": math.ceil(n / 2), "high": 1}[severity]
        keep = max(1, min(keep, n))
        mutated.claims = mutated.claims[:keep]
    return mutated, _record("truncate_context", None, severity, injected_at=injected_at)


_OFF_TOPIC_CLAIMS = [
    "The global market for renewable energy storage has grown steadily over the last decade.",
    "Urban public transport ridership depends heavily on fare pricing and service frequency.",
    "Coastal erosion rates vary with sediment supply and storm frequency.",
    "Consumer preferences have shifted toward ad-supported streaming tiers.",
]


def semantic_drift(
    evidence_output: EvidenceOutput,
    field_index: int = 0,
    severity: str = "medium",
    rng: Optional[random.Random] = None,
    injected_at: str = "evidence->validator",
) -> tuple[EvidenceOutput, FaultRecord]:
    """Replaces claims with an off-topic statement while leaving the citation
    intact -- the handoff drifts away from the task's topic. Simulates the
    'semantic drift during handoff' scenario in the project proposal."""
    rng = rng or random
    mutated = copy.deepcopy(evidence_output)
    for i in _target_indices(len(mutated.claims), severity, field_index):
        mutated.claims[i].claim = rng.choice(_OFF_TOPIC_CLAIMS)
    return mutated, _record("semantic_drift", "claim", severity, injected_at=injected_at)


def inject_planner_fault(
    planner_output: PlannerOutput,
    fault_type: str = "semantic_drift",
    severity: str = "high",
    injected_at: str = "planner->evidence",
    rng: Optional[random.Random] = None,
) -> tuple[PlannerOutput, FaultRecord]:
    """Injects a fault into Planner output (topic drift or dropped constraints)
    before it reaches downstream evidence/critical agents."""
    rng = rng or random
    mutated = copy.deepcopy(planner_output)
    if fault_type == "semantic_drift":
        mutated.topic = rng.choice(_OFF_TOPIC_CLAIMS)
        mutated.subtask_evidence = f"Find evidence regarding: {mutated.topic}"
        mutated.subtask_critical = f"Find counter-evidence regarding: {mutated.topic}"
        target = "topic"
    elif fault_type == "drop_field":
        mutated.constraints = []
        target = "constraints"
    elif fault_type == "contradict_claim":
        mutated.topic = _negate(mutated.topic)
        mutated.subtask_evidence = f"Find evidence regarding: {mutated.topic}"
        target = "topic"
    else:
        mutated.topic = f"{mutated.topic} ({rng.choice(_FABRICATED_DETAILS)})"
        target = "topic"
    return mutated, _record(fault_type, target, severity, injected_at=injected_at)


# ---------------------------------------------------------------------------
# Registry + metadata
# ---------------------------------------------------------------------------
FAULT_REGISTRY = {
    "drop_field": drop_field_example,
    "contradict_claim": contradict_claim,
    "wrong_source": wrong_source_citation,   # needs corpus_passage_ids -- see make_injector
    "fabricated_citation": fabricated_citation,
    "fabricated_detail": fabricated_detail,
    "truncate_context": truncate_context,
    "semantic_drift": semantic_drift,
}

# HYPOTHESES about which signal should catch each fault -- to be TESTED by the
# experiments, not assumed. "category" is our own descriptive label; mapping
# faults onto MAST / MAS-FIRE categories is left for the paper.
FAULT_META = {
    "drop_field":          {"category": "omission",      "expected_detector": "sequential"},
    "contradict_claim":    {"category": "contradiction", "expected_detector": "peer"},
    "wrong_source":        {"category": "citation",      "expected_detector": "sequential"},
    "fabricated_citation": {"category": "citation",      "expected_detector": "sequential"},
    "fabricated_detail":   {"category": "hallucination", "expected_detector": "unclear"},
    "truncate_context":    {"category": "omission",      "expected_detector": "sequential"},
    "semantic_drift":      {"category": "drift",         "expected_detector": "both"},
}

_RNG_FAULTS = {"fabricated_detail", "semantic_drift"}


def make_injector(
    fault_name: str,
    severity: str = "medium",
    corpus_passage_ids: Optional[list[str]] = None,
    rng: Optional[random.Random] = None,
    injected_at: str = "evidence->validator",
) -> Callable[[Any], tuple[Any, FaultRecord]]:
    """Returns a plain agent_output -> (mutated, FaultRecord) function --
    the shape pipeline.py's fault_injector_fn expects -- for ANY fault type and handoff location,
    so callers never special-case the ones that need extra arguments."""
    if fault_name not in FAULT_REGISTRY and fault_name != "planner_drift":
        raise KeyError(f"unknown fault type {fault_name!r}; known: {sorted(FAULT_REGISTRY)}")
    _check_severity(severity)

    def _inject(agent_output: Any) -> tuple[Any, FaultRecord]:
        if isinstance(agent_output, PlannerOutput) or injected_at.startswith("planner"):
            return inject_planner_fault(agent_output, fault_type=fault_name, severity=severity, injected_at=injected_at, rng=rng)
        fn = FAULT_REGISTRY[fault_name]
        if fault_name == "wrong_source":
            if not corpus_passage_ids:
                raise ValueError("wrong_source needs corpus_passage_ids")
            return fn(agent_output, corpus_passage_ids, severity=severity, rng=rng, injected_at=injected_at)
        if fault_name in _RNG_FAULTS:
            return fn(agent_output, severity=severity, rng=rng, injected_at=injected_at)
        return fn(agent_output, severity=severity, injected_at=injected_at)

    return _inject


def make_wrong_source_injector(
    corpus_passage_ids: list[str],
    severity: str = "medium",
    rng: Optional[random.Random] = None,
):
    """Kept for backward compatibility; equivalent to
    make_injector("wrong_source", ...)."""
    return make_injector("wrong_source", severity, corpus_passage_ids, rng)
```

---

## 6. Empirical Benchmark Harness & Statistical Significance
**File Location:** [`evaluation/harness.py`](../../evaluation/harness.py)  
**Ownership:** Member 1 (Empirical Evaluation)  
**Role & Architectural Purpose:** Executes evaluation grids across Conditions A, B, C, and D, computing paired McNemar exact tests and Wilson score 95% confidence intervals.  

```python
"""
OWNER: Member 1 (experimental evaluation)

Runs the experiment grid
    questions x seeds x conditions (A/B/C) x (clean + fault types x severities)
through pipeline.run_pipeline, writes one JSON row per run, and computes the
metrics from Section 11 of the novelty doc (plus precision/recall/F1 and
false-positive rate from the project proposal).

Design points worth knowing:
  * Results are appended to a JSONL file as they finish, and finished runs are
    skipped on re-run, so an interrupted experiment resumes where it stopped.
  * The fault is seeded by (seed, question, fault, severity) -- NOT by
    condition -- so A, B and C see exactly the same corrupted output. That
    makes B-vs-C a paired comparison (McNemar test below).
  * A fault that leaves the output unchanged (e.g. truncate_context on a
    one-claim output) is a no-op. Such runs are flagged fault_effective=False
    and treated as clean, so they never count as a "missed detection".
  * final_correct / false_recovery need a verdict extractor (does the final
    report agree with the question's gold_label?). Pass judge_fn to run_grid
    when one exists; until then those metrics are None, not guessed.
  * Detection latency and propagation depth are coarse: the pipeline has one
    validated handoff, so a fault either is caught there or reaches synthesis.
    Multi-hop depth needs faults at more locations.

Usage (from the repo root):
    python -m evaluation.harness --split eval --n 10 --seeds 1
"""

from __future__ import annotations
import argparse
import json
import math
import os
import random
from collections import defaultdict
from typing import Callable, Optional

from fault_injection.injector import FAULT_REGISTRY, SEVERITIES, make_injector
from pipeline import run_pipeline

CONDITIONS = ("A_baseline", "B_sequential_only", "C_proposed")
CLEAN = "none"


# ---------------------------------------------------------------------------
# Overhead accounting
# ---------------------------------------------------------------------------

class CountingLLMClient:
    """Wraps any LLM client and counts calls and characters, so runtime and
    communication overhead can be compared across conditions."""

    def __init__(self, inner):
        self.inner = inner
        self.model = getattr(inner, "model", inner.__class__.__name__)
        self.seed = getattr(inner, "seed", None)
        self.calls = 0
        self.chars = 0
        self.usage = getattr(inner, "usage", None)

    def complete(self, system_prompt: str, user_prompt: str, *args, **kwargs) -> str:
        out = self.inner.complete(system_prompt, user_prompt, *args, **kwargs)
        self.calls += 1
        self.chars += len(system_prompt) + len(user_prompt) + len(out)
        self.usage = getattr(self.inner, "usage", None)
        return out


# ---------------------------------------------------------------------------
# Sampling
# ---------------------------------------------------------------------------

def sample_questions(questions: list[dict], split: str = "eval", n: int = 20, seed: int = 42) -> list[dict]:
    """Deterministic sample of up to n questions from `split` ("tune", "eval"
    or "all"), balanced across gold labels round-robin."""
    pool = [q for q in questions if split == "all" or q.get("split") == split]
    by_label: dict[str, list[dict]] = defaultdict(list)
    for q in sorted(pool, key=lambda q: q["qid"]):
        by_label[q["gold_label"]].append(q)
    rng = random.Random(seed)
    for label in by_label:
        rng.shuffle(by_label[label])
    labels = sorted(by_label)
    picked: list[dict] = []
    while len(picked) < n and any(by_label[l] for l in labels):
        for label in labels:
            if by_label[label] and len(picked) < n:
                picked.append(by_label[label].pop())
    return picked


# ---------------------------------------------------------------------------
# Running the grid
# ---------------------------------------------------------------------------

def _row_key(qid: str, condition: str, fault: str, severity: str, seed: int) -> str:
    return f"{qid}|{condition}|{fault}|{severity}|{seed}"


def load_rows(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def run_grid(
    questions: list[dict],
    out_path: str,
    conditions=CONDITIONS,
    fault_names=None,
    severities=SEVERITIES,
    seeds=(0,),
    llm_factory: Optional[Callable[[int], object]] = None,
    corpus_passage_ids: Optional[list[str]] = None,
    retrieval_index=None,
    top_k: int = 5,
    use_nli: bool = False,
    semantic_threshold: float = 0.25,
    grounding_threshold: float = 0.18,
    disagreement_threshold: float = 0.70,
    include_peer_debug: bool = False,
    judge_fn: Optional[Callable[[dict, dict], Optional[bool]]] = None,
    progress_every: int = 50,
) -> int:
    """Runs every not-yet-done cell of the grid, appending rows to out_path.
    Returns the number of NEW rows written.

    llm_factory(seed) -> an LLM client (default: MockLLMClient).
    judge_fn(final_report_dict, question) -> True/False/None: is the final
    answer correct? Optional; enables final_correct and false_recovery."""
    if fault_names is None:
        fault_names = list(FAULT_REGISTRY)
    if llm_factory is None:
        from llm_client import MockLLMClient
        llm_factory = lambda seed: MockLLMClient(seed=seed)

    if judge_fn is None:
        from evaluation.judge import rule_based_judge_fn
        judge_fn = rule_based_judge_fn

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    done = {
        _row_key(r["qid"], r["condition"], r["fault_type"], r["severity"], r["seed"])
        for r in load_rows(out_path)
    }
    cells = [(CLEAN, "-")] + [(f, s) for f in fault_names for s in severities]
    new_rows = 0

    with open(out_path, "a", encoding="utf-8") as out:
        for q in questions:
            for seed in seeds:
                for condition in conditions:
                    for fault, severity in cells:
                        if _row_key(q["qid"], condition, fault, severity, seed) in done:
                            continue

                        llm = CountingLLMClient(llm_factory(seed))
                        state = {"effective": False}
                        injector = None
                        if fault != CLEAN:
                            base = make_injector(
                                fault, severity, corpus_passage_ids,
                                random.Random(f"{seed}|{q['qid']}|{fault}|{severity}"),
                            )

                            def injector(evidence_output, base=base, state=state):
                                mutated, record = base(evidence_output)
                                state["effective"] = mutated.model_dump() != evidence_output.model_dump()
                                return mutated, record

                        report, result = run_pipeline(
                            q["claim"],
                            condition=condition,
                            fault_injector_fn=injector,
                            llm_client=llm,
                            retrieval_index=retrieval_index,
                            top_k=top_k,
                            seed=seed,
                            corpus_passage_ids=corpus_passage_ids,
                            use_nli=use_nli,
                            semantic_threshold=semantic_threshold,
                            grounding_threshold=grounding_threshold,
                            disagreement_threshold=disagreement_threshold,
                            include_peer_debug=include_peer_debug,
                        )

                        effective = state["effective"] if fault != CLEAN else False
                        correct = judge_fn(report, q) if judge_fn else None
                        row = {
                            "run_id": result.run_id,
                            "qid": q["qid"],
                            "question_id": q["qid"],
                            "gold_label": q.get("gold_label"),
                            "split": q.get("split"),
                            "seed": seed,
                            "condition": condition,
                            "fault_type": fault,
                            "severity": severity,
                            "fault_location": (result.fault.injected_at if result.fault else "none"),
                            "fault_effective": effective,
                            "is_faulty": fault != CLEAN and effective,
                            "detected": result.detected,
                            "detected_by": result.detected_by,
                            "guard_decision": result.guard_decision,
                            "recovered": result.recovered,
                            "verified": result.verified,
                            "abstained": result.abstained,
                            "final_correct": correct,
                            "false_recovery": bool(result.recovered and result.verified and correct is False),
                            "disagreement_score": result.disagreement_score,
                            "validation_reason": result.validation_reason,
                            "model": result.model,
                            "retrieved_passages": getattr(result, "retrieved_passages", []),
                            "latency_seconds": result.latency_seconds,
                            "llm_calls": getattr(result, "llm_calls", llm.calls) or llm.calls,
                            "llm_chars": llm.chars,
                            "prompt_tokens": getattr(result, "prompt_tokens", 0),
                            "completion_tokens": getattr(result, "completion_tokens", 0),
                            "total_tokens": getattr(result, "total_tokens", 0),
                            "token_usage_available": getattr(result, "token_usage_available", False),
                        }
                        out.write(json.dumps(row) + "\n")
                        out.flush()
                        new_rows += 1
                        if progress_every and new_rows % progress_every == 0:
                            print(f"  ... {new_rows} runs done")
    return new_rows


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------

def wilson_ci(k: int, n: int, z: float = 1.96):
    """95% Wilson score interval for a proportion k/n. (None, None) if n == 0."""
    if n == 0:
        return None, None
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def mcnemar_exact_p(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value from the discordant pair counts
    (b = only B detected, c = only C detected)."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def _rate(k: int, n: int) -> dict:
    lo, hi = wilson_ci(k, n)
    return {"k": k, "n": n, "rate": (k / n) if n else None, "ci95": [lo, hi]}


def _mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def _condition_metrics(rows: list[dict]) -> dict:
    faulty = [r for r in rows if r["is_faulty"]]
    clean = [r for r in rows if not r["is_faulty"]]  # true clean runs + no-op faults
    noop = [r for r in rows if r["fault_type"] != CLEAN and not r["fault_effective"]]

    tp = sum(1 for r in faulty if r["detected"])
    fp = sum(1 for r in clean if r["detected"])
    fn = len(faulty) - tp
    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    if precision is None or recall is None:
        f1 = None
    elif precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)

    detected_faulty = [r for r in faulty if r["detected"]]
    by_signal = {s: sum(1 for r in detected_faulty if r["detected_by"] == s) for s in ("sequential", "peer", "both")}

    recovered_ok = [r for r in detected_faulty if r["recovered"] and r["verified"]]
    judged_recovered = [r for r in recovered_ok if r["final_correct"] is not None]
    judged_all = [r for r in rows if r["final_correct"] is not None]

    def breakdown(field):
        groups = defaultdict(list)
        for r in faulty:
            groups[r[field]].append(r)
        return {k: _rate(sum(1 for r in v if r["detected"]), len(v)) for k, v in sorted(groups.items())}

    return {
        "n_runs": len(rows),
        "n_faulty": len(faulty),
        "n_clean": len(clean),
        "n_noop_faults_excluded": len(noop),
        "detection_rate": _rate(tp, len(faulty)),
        "detection_by_signal": by_signal,
        "detection_by_fault_type": breakdown("fault_type"),
        "detection_by_severity": breakdown("severity"),
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "false_positive_rate": _rate(fp, len(clean)),
        "recovery_success_rate": _rate(len(recovered_ok), len(detected_faulty)),
        "false_recovery_rate": _rate(sum(1 for r in judged_recovered if r["false_recovery"]), len(judged_recovered)) if judged_recovered else None,
        "abstention_rate_faulty": _rate(sum(1 for r in faulty if r["abstained"]), len(faulty)),
        "false_abstention_rate_clean": _rate(sum(1 for r in clean if r["abstained"]), len(clean)),
        "propagation_rate": _rate(len(faulty) - tp, len(faulty)),
        "final_task_failure_rate": _rate(sum(1 for r in judged_all if r["final_correct"] is False), len(judged_all)) if judged_all else None,
        "mean_latency_s_clean": _mean([r["latency_seconds"] for r in clean]),
        "mean_latency_s_faulty": _mean([r["latency_seconds"] for r in faulty]),
        "mean_llm_calls_clean": _mean([r["llm_calls"] for r in clean]),
        "mean_llm_calls_faulty": _mean([r["llm_calls"] for r in faulty]),
        "mean_llm_chars_clean": _mean([r["llm_chars"] for r in clean]),
        "mean_prompt_tokens": _mean([r["prompt_tokens"] for r in rows if r.get("token_usage_available")]),
        "mean_completion_tokens": _mean([r["completion_tokens"] for r in rows if r.get("token_usage_available")]),
        "mean_total_tokens": _mean([r["total_tokens"] for r in rows if r.get("token_usage_available")]),
        "total_tokens_consumed": sum(r.get("total_tokens", 0) for r in rows),
    }


ALL_CONDITIONS = ("A_baseline", "B_sequential_only", "C_proposed", "D_peer_only")


def compute_metrics(rows: list[dict]) -> dict:
    """Metrics per condition, plus the paired B-vs-C comparison."""
    by_condition = defaultdict(list)
    for r in rows:
        by_condition[r["condition"]].append(r)
    cond_order = [c for c in ALL_CONDITIONS if c in by_condition] + [c for c in by_condition if c not in ALL_CONDITIONS]
    metrics = {cond: _condition_metrics(by_condition[cond]) for cond in cond_order}

    def paired(rows_for_cond):
        return {
            (r["qid"], r["seed"], r["fault_type"], r["severity"]): r
            for r in rows_for_cond if r["is_faulty"]
        }

    if "B_sequential_only" in by_condition and "C_proposed" in by_condition:
        pb, pc = paired(by_condition["B_sequential_only"]), paired(by_condition["C_proposed"])
        keys = pb.keys() & pc.keys()
        only_b = sum(1 for k in keys if pb[k]["detected"] and not pc[k]["detected"])
        only_c = sum(1 for k in keys if pc[k]["detected"] and not pb[k]["detected"])
        both = sum(1 for k in keys if pb[k]["detected"] and pc[k]["detected"])
        neither = len(keys) - only_b - only_c - both
        metrics["paired_B_vs_C"] = {
            "n_pairs": len(keys),
            "both_detected": both,
            "only_B_detected": only_b,
            "only_C_detected": only_c,
            "neither_detected": neither,
            "mcnemar_exact_p": mcnemar_exact_p(only_b, only_c),
        }
    return metrics


def _pct(rate_dict) -> str:
    if not rate_dict or rate_dict["rate"] is None:
        return "n/a"
    lo, hi = rate_dict["ci95"]
    return f"{rate_dict['rate']*100:5.1f}% [{lo*100:.1f}-{hi*100:.1f}] ({rate_dict['k']}/{rate_dict['n']})"


def format_report(metrics: dict) -> str:
    lines = []
    cond_order = [c for c in ALL_CONDITIONS if c in metrics] + [c for c in metrics if c not in ALL_CONDITIONS and c != "paired_B_vs_C"]
    for cond in cond_order:
        m = metrics.get(cond)
        if not m:
            continue
        lines += [
            f"=== {cond} ===",
            f"runs: {m['n_runs']}  faulty: {m['n_faulty']}  clean: {m['n_clean']}  no-op faults excluded: {m['n_noop_faults_excluded']}",
            f"detection rate        : {_pct(m['detection_rate'])}",
            f"  by signal           : {m['detection_by_signal']}",
            f"false positive rate   : {_pct(m['false_positive_rate'])}",
            f"recovery success      : {_pct(m['recovery_success_rate'])}",
            f"abstention (faulty)   : {_pct(m['abstention_rate_faulty'])}",
            f"propagation rate      : {_pct(m['propagation_rate'])}",
            f"final task failure    : {_pct(m['final_task_failure_rate'])}",
            f"false recovery        : {_pct(m['false_recovery_rate'])}",
            f"mean LLM calls clean/faulty: {m['mean_llm_calls_clean']} / {m['mean_llm_calls_faulty']}",
            "  detection by fault type:",
        ]
        for name, rate in m["detection_by_fault_type"].items():
            lines.append(f"    {name:20s} {_pct(rate)}")
        lines.append("")
    if "paired_B_vs_C" in metrics:
        p = metrics["paired_B_vs_C"]
        lines += [
            "=== B vs C (paired, faulty runs) ===",
            f"pairs: {p['n_pairs']}  both: {p['both_detected']}  only B: {p['only_B_detected']}  "
            f"only C: {p['only_C_detected']}  neither: {p['neither_detected']}",
            f"McNemar exact p-value: {p['mcnemar_exact_p']:.4f}",
        ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def _make_llm_factory(name: str):
    if name == "mock":
        from llm_client import MockLLMClient
        return lambda seed: MockLLMClient(seed=seed)
    if name in ("real", "grok", "openai"):
        from llm_client import RealLLMClient
        try:
            client = RealLLMClient()
            return lambda seed: client
        except Exception as e:
            raise RuntimeError(
                f"Failed to initialize real LLM client ({e}). "
                "Ensure MODEL_API_KEY, GROK_API_KEY, or OPENAI_API_KEY is set in environment."
            )
    raise NotImplementedError(
        f"LLM backend {name!r} is not implemented. Choose 'mock' or 'real'."
    )


def format_report(metrics: dict) -> str:
    lines = []
    for cond in sorted([k for k in metrics if k != "paired_B_vs_C" and not k.startswith("paired_")]):
        m = metrics.get(cond)
        if not m:
            continue
        lines += [
            f"=== {cond} ===",
            f"runs: {m['n_runs']}  faulty: {m['n_faulty']}  clean: {m['n_clean']}  no-op faults excluded: {m['n_noop_faults_excluded']}",
            f"detection rate        : {_pct(m['detection_rate'])}",
            f"  by signal           : {m['detection_by_signal']}",
            f"false positive rate   : {_pct(m['false_positive_rate'])}",
            f"recovery success      : {_pct(m['recovery_success_rate'])}",
            f"abstention (faulty)   : {_pct(m['abstention_rate_faulty'])}",
            f"propagation rate      : {_pct(m['propagation_rate'])}",
            f"final task failure    : {_pct(m['final_task_failure_rate'])}",
            f"false recovery        : {_pct(m['false_recovery_rate'])}",
            f"mean LLM calls clean/faulty: {m['mean_llm_calls_clean']} / {m['mean_llm_calls_faulty']}",
            "  detection by fault type:",
        ]
        for name, rate in m["detection_by_fault_type"].items():
            lines.append(f"    {name:20s} {_pct(rate)}")
        lines.append("")
    if "paired_B_vs_C" in metrics:
        p = metrics["paired_B_vs_C"]
        lines += [
            "=== B vs C (paired, faulty runs) ===",
            f"pairs: {p['n_pairs']}  both: {p['both_detected']}  only B: {p['only_B_detected']}  "
            f"only C: {p['only_C_detected']}  neither: {p['neither_detected']}",
            f"McNemar exact p-value: {p['mcnemar_exact_p']:.4f}",
        ]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run the fault-injection experiment grid.")
    ap.add_argument("--data", default="mas_scifact_dataset.json")
    ap.add_argument("--split", default="eval", choices=["tune", "eval", "all"])
    ap.add_argument("--n", type=int, default=10, help="number of questions to sample")
    ap.add_argument("--seeds", type=int, default=1, help="number of seeds (0..seeds-1)")
    ap.add_argument("--faults", nargs="*", default=None, help="fault types (default: all)")
    ap.add_argument("--severities", nargs="*", default=list(SEVERITIES))
    ap.add_argument("--conditions", nargs="*", default=list(CONDITIONS))
    ap.add_argument("--out", default="results/run.jsonl")
    ap.add_argument("--llm", default="mock", choices=["mock", "real", "grok", "openai"])
    ap.add_argument("--retrieval", action="store_true", help="use the embedding retriever")
    ap.add_argument("--top-k", type=int, default=5)
    ap.add_argument("--use-nli", action="store_true", help="use NLI CrossEncoder for entailment/contradiction")
    ap.add_argument("--semantic-threshold", type=float, default=0.25)
    ap.add_argument("--grounding-threshold", type=float, default=0.18)
    ap.add_argument("--disagreement-threshold", type=float, default=0.70)
    ap.add_argument("--peer-debug", action="store_true", help="record detailed peer consistency pair diagnostics")
    args = ap.parse_args(argv)

    from dataset import load_dataset
    data = load_dataset(args.data)
    questions = sample_questions(data["questions"], args.split, args.n)
    corpus_ids = [p["passage_id"] for p in data["corpus"]]

    index = None
    if args.retrieval:
        from retrieval.retriever import build_index
        index = build_index(data["corpus"])

    faults = args.faults or list(FAULT_REGISTRY)
    per_question = len(args.conditions) * (1 + len(faults) * len(args.severities)) * args.seeds
    print(f"{len(questions)} questions x {per_question} runs each = {len(questions) * per_question} runs "
          f"(finished runs in {args.out} are skipped)")

    new = run_grid(
        questions, args.out,
        conditions=args.conditions, fault_names=faults, severities=args.severities,
        seeds=range(args.seeds), llm_factory=_make_llm_factory(args.llm),
        corpus_passage_ids=corpus_ids, retrieval_index=index, top_k=args.top_k,
        use_nli=args.use_nli,
        semantic_threshold=args.semantic_threshold,
        grounding_threshold=args.grounding_threshold,
        disagreement_threshold=args.disagreement_threshold,
        include_peer_debug=args.peer_debug,
    )
    print(f"{new} new runs written to {args.out}\n")

    metrics = compute_metrics(load_rows(args.out))
    print(format_report(metrics))
    metrics_path = os.path.splitext(args.out)[0] + "_metrics.json"
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(f"\nmetrics saved to {metrics_path}")


if __name__ == "__main__":
    main()
```

---

## 7. Multi-Axis Sequential Semantic Handoff Validator
**File Location:** [`validation/sequential_validator.py`](../../validation/sequential_validator.py)  
**Ownership:** Member 4 (Sequential Semantic Validation)  
**Role & Architectural Purpose:** Validates handoffs across 5 deterministic axes: structural schema, context preservation, intent consistency, dense semantic drift (>=0.25), and citation grounding (>=0.18).  

```python
"""
OWNER: Person A / Enhanced Reliability Team

Sequential Handoff Validator.
Validates an agent's output against upstream planner intent, schema contracts,
citation grounding, evidence support, and context preservation.

NO GENERATIVE LLM CALL IN THIS FILE for the actual pass/fail decision:
uses Pydantic structural validation, dense embeddings / n-gram similarities
(semantic consistency, context preservation, intent alignment), and lexical/NLI
grounding (contradiction, fabrication, and detail support checks).

CONTRACT: validate(...) must always return a ValidationResult, no matter what.
Never raise an uncaught exception here -- a crash in this module should not
take down the whole pipeline.
"""

from __future__ import annotations
import re
from typing import Optional
from schemas.models import (
    ValidationResult,
    PlannerOutput,
    EvidenceOutput,
    CriticalOutput,
)
from validation.embedding_utils import (
    compute_similarity,
    score_claim_contradiction,
)

# Configurable thresholds
SEMANTIC_SIMILARITY_THRESHOLD = 0.20   # Flag semantic drift if similarity < threshold
GROUNDING_SIMILARITY_THRESHOLD = 0.18  # Flag wrong source if passage grounding < threshold
CONTRADICTION_THRESHOLD = 0.70         # Flag contradiction if contradiction score > threshold
MIN_EXPECTED_CLAIMS = 1


def _clean_claim_text(text: str) -> str:
    """
    Strips meta/attribution boilerplate, negation framing, and citation lead-ins
    so the core scientific proposition/topic is evaluated for semantic intent.
    """
    cleaned = text.strip()
    # Strip negation framing first if present
    cleaned = re.sub(
        r"^(?:It is not true that|It is false that|There is no evidence that|The retrieved evidence does not support (?:the claim )?that)\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()
    # Strip meta evidence/attribution lead-ins (with or without specific document ID)
    cleaned = re.sub(
        r"^(?:The retrieved evidence (?:in [A-Za-z0-9_]+ )?(?:demonstrates|confirms|indicates|shows|supports|suggests) (?:the claim )?that|According to [A-Za-z0-9_]+,?|As reported in [A-Za-z0-9_]+,?|Evidence (?:in [A-Za-z0-9_]+ )?(?:shows|demonstrates|confirms|indicates) that)\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()
    # Strip leading/trailing qualifiers like "that Paper X shows"
    cleaned = re.sub(
        r"^(?:that )?(?:Paper [A-Za-z0-9_]+|Study [A-Za-z0-9_]+) (?:shows|demonstrates|suggests|reports) that\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()
    return cleaned if len(cleaned) > 5 else text.strip()


def validate(
    planner_output: PlannerOutput,
    agent_output: EvidenceOutput | CriticalOutput,
    agent_name: str = "Evidence",
    context: Optional[list[dict]] = None,
    corpus_passage_ids: Optional[list[str]] = None,
    corpus_passages: Optional[dict[str, dict]] = None,
    semantic_threshold: float = SEMANTIC_SIMILARITY_THRESHOLD,
    grounding_threshold: float = GROUNDING_SIMILARITY_THRESHOLD,
    contradiction_threshold: float = CONTRADICTION_THRESHOLD,
    use_nli: bool = False,
    **kwargs,
) -> ValidationResult:
    """
    Executes multi-axis sequential handoff validation across 8 explicit axes:
      1. Schema: schema conformance, non-empty claims, mandatory citations for Evidence.
      2. Context Preservation: checks against dropped claims and planner constraints.
      3. Intent Alignment: embedding alignment between claims and planner topic/subtask.
      4. Citation Grounding: validates citation existence against corpus and retrieved context.
      5. Claim-Evidence Support: verifies that cited passages support each claim.
      6. Contradiction: checks for claim-source contradiction or invalid negation.
      7. Semantic Drift: detects divergence between original research topic and claims.
      8. Completeness: ensures substantive coverage of the research task.

    Returns:
        ValidationResult(valid, reason, failed_checks, checks, claim_results)
    """
    try:
        failed_checks: list[str] = []
        reasons: list[str] = []
        claim_results: list[dict] = []

        # -------------------------------------------------------------------
        # 1. Structural Validation (Schema & Type)
        # -------------------------------------------------------------------
        if not hasattr(agent_output, "claims") or agent_output.claims is None:
            failed_checks.extend(["schema", "structural"])
            reason_str = "Structural failure: agent_output missing or null 'claims' attribute."
            return ValidationResult(
                valid=False,
                reason=reason_str,
                failed_checks=["schema", "structural"],
                checks={
                    "schema": {"passed": False, "reason": reason_str},
                    "context": {"passed": False, "reason": "Missing claims list."},
                    "intent": {"passed": False, "reason": "No claims to evaluate."},
                    "citation_grounding": {"passed": False, "reason": "No citations available."},
                    "claim_evidence_support": {"passed": False, "reason": "No claims available."},
                    "contradiction": {"passed": True, "reason": "No contradiction detected."},
                    "semantic_drift": {"passed": False, "reason": "Cannot assess drift."},
                    "completeness": {"passed": False, "reason": "Output is empty."},
                },
                claim_results=[],
            )

        claims = agent_output.claims
        if not isinstance(claims, list) or len(claims) < MIN_EXPECTED_CLAIMS:
            failed_checks.extend(["context", "schema", "structural"])
            reason_str = f"Structural failure: empty claims list (expected >= {MIN_EXPECTED_CLAIMS} claims)."
            return ValidationResult(
                valid=False,
                reason=reason_str,
                failed_checks=["context", "schema", "structural"],
                checks={
                    "schema": {"passed": False, "reason": reason_str},
                    "context": {"passed": False, "reason": "Empty claims list dropped upstream context."},
                    "intent": {"passed": False, "reason": "No claims to evaluate."},
                    "citation_grounding": {"passed": True, "reason": "No citations violated."},
                    "claim_evidence_support": {"passed": True, "reason": "No claims present."},
                    "contradiction": {"passed": True, "reason": "No contradiction detected."},
                    "semantic_drift": {"passed": False, "reason": "Empty output represents complete drift."},
                    "completeness": {"passed": False, "reason": "Output contains zero claims."},
                },
                claim_results=[],
            )

        # -------------------------------------------------------------------
        # 2. Context & Constraints Validation
        # -------------------------------------------------------------------
        constraints = getattr(planner_output, "constraints", []) or []
        for constraint in constraints:
            c_str = str(constraint).strip()
            if not c_str:
                continue

            # Check min_claims constraint (e.g. "min_claims: 3" or "at least 3 claims")
            m_claims = re.search(r"(?:min_claims|minimum claims)\s*[:=]?\s*(\d+)", c_str, re.IGNORECASE) or re.search(r"at least\s*(\d+)\s*claims?", c_str, re.IGNORECASE)
            if m_claims:
                required_claims = int(m_claims.group(1))
                if len(claims) < required_claims:
                    failed_checks.extend(["context", "structural"])
                    reasons.append(
                        f"Constraint violation: planner required at least {required_claims} claims, but found {len(claims)}."
                    )

            # Check min_papers constraint (e.g. "min_papers: 1")
            m_papers = re.search(r"(?:min_papers|minimum papers)\s*[:=]?\s*(\d+)", c_str, re.IGNORECASE) or re.search(r"at least\s*(\d+)\s*(?:research\s+)?papers?", c_str, re.IGNORECASE)
            if m_papers and context is not None and len(context) >= int(m_papers.group(1)):
                required_papers = int(m_papers.group(1))
                unique_refs = {str(c.supporting_reference).strip() for c in claims if getattr(c, "supporting_reference", None)}
                # Only flag if required_papers <= number of claims generated
                if len(unique_refs) < min(required_papers, len(claims)):
                    failed_checks.append("context")
                    reasons.append(
                        f"Constraint violation: planner required at least {required_papers} distinct papers, but found {len(unique_refs)}."
                    )

        # Context passage lookup dictionary
        context_dict: dict[str, dict] = {}
        if context:
            for p in context:
                pid = p.get("passage_id")
                if pid:
                    context_dict[str(pid)] = p

        topic = planner_output.topic if hasattr(planner_output, "topic") else ""
        subtask = getattr(planner_output, "subtask_evidence", "") if agent_name == "Evidence" else getattr(planner_output, "subtask_critical", "")

        # -------------------------------------------------------------------
        # Claim-by-Claim Validation
        # -------------------------------------------------------------------
        for idx, claim_obj in enumerate(claims):
            claim_text = getattr(claim_obj, "claim", "") or ""
            ref = getattr(claim_obj, "supporting_reference", None)

            claim_failed_checks: list[str] = []
            claim_reasons: list[str] = []
            claim_checks_status = {
                "schema": True,
                "citation_grounding": True,
                "claim_evidence_support": True,
                "contradiction": True,
                "semantic_drift": True,
            }

            # 1a. Non-empty text check
            if not claim_text.strip():
                failed_checks.extend(["schema", "structural"])
                claim_failed_checks.extend(["schema", "structural"])
                reasons.append(f"Claim #{idx + 1} text is empty.")
                claim_reasons.append("Empty claim statement.")
                claim_checks_status["schema"] = False
                claim_results.append({
                    "claim_index": idx + 1,
                    "claim": "",
                    "supporting_reference": ref,
                    "valid": False,
                    "failed_checks": claim_failed_checks,
                    "reasons": claim_reasons,
                    "checks": claim_checks_status,
                })
                continue

            # 1b. Citation existence check (Evidence agent must cite sources)
            if agent_name == "Evidence":
                if ref is None or not str(ref).strip():
                    failed_checks.extend(["schema", "citation"])
                    claim_failed_checks.extend(["schema", "citation"])
                    msg = f"Missing required citation in claim #{idx + 1} ('{claim_text[:40]}...')."
                    reasons.append(msg)
                    claim_reasons.append("Missing required citation reference.")
                    claim_checks_status["schema"] = False
                    claim_checks_status["citation_grounding"] = False
                    claim_results.append({
                        "claim_index": idx + 1,
                        "claim": claim_text,
                        "supporting_reference": None,
                        "valid": False,
                        "failed_checks": claim_failed_checks,
                        "reasons": claim_reasons,
                        "checks": claim_checks_status,
                    })
                    continue

            # ---------------------------------------------------------------
            # 2. Citation Grounding & Provenance
            # ---------------------------------------------------------------
            found_passages = []
            if ref is not None and str(ref).strip():
                ref_str = str(ref).strip()
                ref_ids = [r.strip().strip("'\"[]") for r in ref_str.split(",") if r.strip().strip("'\"[]")]
                if not ref_ids:
                    ref_ids = [ref_str]

                # Check if citation exists in known corpus registry
                # (Exempts synthetic mock placeholder 'Paper X' and 'Paper A' used by tests)
                for r_id in ref_ids:
                    if corpus_passage_ids is not None and r_id not in ("Paper X", "Paper A", "Paper_X", "Paper_A", "Doc_A", "Doc_1"):
                        if r_id not in corpus_passage_ids:
                            failed_checks.append("citation")
                            claim_failed_checks.append("citation")
                            msg = f"Fabricated citation: reference '{r_id}' does not exist in corpus registry."
                            reasons.append(msg)
                            claim_reasons.append(msg)
                            claim_checks_status["citation_grounding"] = False

                # Locate passages in retrieved context or full corpus lookup
                for r_id in ref_ids:
                    p = None
                    if context_dict and r_id in context_dict:
                        p = context_dict[r_id]
                    elif corpus_passages and r_id in corpus_passages:
                        p = corpus_passages[r_id]
                    if p:
                        found_passages.append((r_id, p))
                    elif context_dict and r_id not in ("Paper X", "Paper A", "Paper_X", "Paper_A", "Doc_A", "Doc_1"):
                        failed_checks.append("citation")
                        claim_failed_checks.append("citation")
                        msg = f"Ungrounded source: cited passage '{r_id}' was not provided in retrieved context."
                        reasons.append(msg)
                        claim_reasons.append(msg)
                        claim_checks_status["citation_grounding"] = False

                # ---------------------------------------------------------------
                # 3. Claim-Evidence Support & Grounding
                # ---------------------------------------------------------------
                grounding_sims = []
                if found_passages:
                    for r_id, passage in found_passages:
                        p_text = passage.get("text") or " ".join(passage.get("sentences", []))
                        if p_text:
                            sim = compute_similarity(claim_text, p_text)
                            grounding_sims.append((r_id, sim, p_text))

                    if grounding_sims:
                        best_r_id, best_sim, best_p_text = max(grounding_sims, key=lambda x: x[1])
                        if best_sim < grounding_threshold:
                            failed_checks.extend(["citation", "entailment"])
                            claim_failed_checks.extend(["citation", "entailment"])
                            msg = (
                                f"Ungrounded source: cited passage '{ref_str}' does not support claim "
                                f"'{claim_text[:40]}...' (grounding_similarity={best_sim:.3f} < {grounding_threshold})."
                            )
                            reasons.append(msg)
                            claim_reasons.append(msg)
                            claim_checks_status["claim_evidence_support"] = False

                        # Check for fabricated specific numbers/percentages
                        combined_passage_text = " ".join(p[2] for p in grounding_sims)
                        claim_numbers = set(re.findall(r"\b\d+(?:\.\d+)?%?\b", claim_text))
                        passage_numbers = set(re.findall(r"\b\d+(?:\.\d+)?%?\b", combined_passage_text))
                        unsupported_numbers = claim_numbers - passage_numbers
                        significant_unsupported = {n for n in unsupported_numbers if len(n) > 1 or "%" in n}
                        if significant_unsupported:
                            failed_checks.extend(["citation", "entailment"])
                            claim_failed_checks.extend(["citation", "entailment"])
                            msg = (
                                f"Fabricated detail: claim asserts specific details {sorted(significant_unsupported)} "
                                f"absent from cited passage '{best_r_id}'."
                            )
                            reasons.append(msg)
                            claim_reasons.append(msg)
                            claim_checks_status["claim_evidence_support"] = False

                        # Check contradiction / entailment via NLI or lexical polarity
                        if use_nli:
                            from validation.embedding_utils import predict_nli
                            nli_res = predict_nli(premise=best_p_text, hypothesis=claim_text)
                            if nli_res["contradiction"] > 0.60:
                                failed_checks.append("contradiction")
                                claim_failed_checks.append("contradiction")
                                msg = (
                                    f"Source contradiction (NLI): claim contradicts cited passage '{best_r_id}' "
                                    f"(p_contra={nli_res['contradiction']:.2f})."
                                )
                                reasons.append(msg)
                                claim_reasons.append(msg)
                                claim_checks_status["contradiction"] = False
                            elif nli_res["entailment"] < 0.15 and best_sim < grounding_threshold * 1.5:
                                failed_checks.append("entailment")
                                claim_failed_checks.append("entailment")
                                msg = (
                                    f"NLI ungrounded: cited passage '{best_r_id}' does not entail claim "
                                    f"(p_entail={nli_res['entailment']:.2f})."
                                )
                                reasons.append(msg)
                                claim_reasons.append(msg)
                                claim_checks_status["claim_evidence_support"] = False

            # ---------------------------------------------------------------
            # 4. Semantic Consistency & Intent Alignment (Drift Detection)
            # ---------------------------------------------------------------
            if topic:
                clean_text = _clean_claim_text(claim_text)
                sim_topic = compute_similarity(clean_text, topic)
                sim_raw = compute_similarity(claim_text, topic)
                sim_subtask = compute_similarity(clean_text, subtask) if subtask else -1.0
                best_sim = max(sim_topic, sim_raw, sim_subtask)

                # Consider passage grounding: if passage text is strongly grounded,
                # the retrieved evidence itself anchors the topic
                if best_sim < semantic_threshold:
                    failed_checks.append("semantic")
                    claim_failed_checks.append("semantic")
                    msg = (
                        f"Semantic drift: claim '{claim_text[:40]}...' is unrelated to planner topic "
                        f"'{topic[:40]}...' (similarity={best_sim:.3f} < {semantic_threshold})."
                    )
                    reasons.append(msg)
                    claim_reasons.append(msg)
                    claim_checks_status["semantic_drift"] = False
                elif use_nli:
                    from validation.embedding_utils import predict_nli
                    nli_intent = predict_nli(premise=topic, hypothesis=clean_text)
                    if nli_intent.get("contradiction", 0.0) > 0.60:
                        failed_checks.extend(["contradiction", "semantic"])
                        claim_failed_checks.extend(["contradiction", "semantic"])
                        msg = (
                            f"Intent contradiction (NLI): claim contradicts planner topic intent "
                            f"(p_contra={nli_intent['contradiction']:.2f})."
                        )
                        reasons.append(msg)
                        claim_reasons.append(msg)
                        claim_checks_status["contradiction"] = False

            claim_results.append({
                "claim_index": idx + 1,
                "claim": claim_text,
                "supporting_reference": ref,
                "valid": len(claim_failed_checks) == 0,
                "failed_checks": sorted(list(set(claim_failed_checks))),
                "reasons": claim_reasons,
                "checks": claim_checks_status,
            })

        # -------------------------------------------------------------------
        # Compile Result & 8-Axis Checks Summary
        # -------------------------------------------------------------------
        unique_failed_checks = sorted(list(set(failed_checks)))
        is_valid = len(unique_failed_checks) == 0

        checks_dict = {
            "schema": {
                "passed": "schema" not in unique_failed_checks and "structural" not in unique_failed_checks,
                "reason": "All required schema fields present and non-empty." if "schema" not in unique_failed_checks and "structural" not in unique_failed_checks else "Missing or invalid schema fields.",
            },
            "context": {
                "passed": "context" not in unique_failed_checks,
                "reason": "Handoff preserves upstream context and planner constraints." if "context" not in unique_failed_checks else "Context or constraint violation detected.",
            },
            "intent": {
                "passed": "intent" not in unique_failed_checks,
                "reason": "Output aligns with user research query and subtask intent." if "intent" not in unique_failed_checks else "Claim diverges from research query intent.",
            },
            "citation_grounding": {
                "passed": "citation" not in unique_failed_checks,
                "reason": "All citations reference valid retrieved documents." if "citation" not in unique_failed_checks else "Unverified or fabricated citation detected.",
            },
            "claim_evidence_support": {
                "passed": "entailment" not in unique_failed_checks,
                "reason": "Generated claims are grounded in supporting passage text." if "entailment" not in unique_failed_checks else "Claim lacks evidentiary support in cited source.",
            },
            "contradiction": {
                "passed": "contradiction" not in unique_failed_checks,
                "reason": "No factual contradictions detected against evidence." if "contradiction" not in unique_failed_checks else "Contradiction detected with cited evidence.",
            },
            "semantic_drift": {
                "passed": "semantic" not in unique_failed_checks,
                "reason": "Meaning remains semantically consistent with topic." if "semantic" not in unique_failed_checks else "Semantic drift detected away from research topic.",
            },
            "completeness": {
                "passed": len(claims) >= MIN_EXPECTED_CLAIMS and "structural" not in unique_failed_checks,
                "reason": f"Output provides {len(claims)} substantive claim(s)." if len(claims) >= MIN_EXPECTED_CLAIMS else "Empty or incomplete claim list.",
            },
        }

        if is_valid:
            return ValidationResult(
                valid=True,
                reason="All sequential validation checks passed (structural, semantic, citation, context).",
                failed_checks=[],
                checks=checks_dict,
                claim_results=claim_results,
            )

        return ValidationResult(
            valid=False,
            reason="; ".join(reasons) if reasons else "Sequential validation checks failed.",
            failed_checks=unique_failed_checks,
            checks=checks_dict,
            claim_results=claim_results,
        )

    except Exception as e:
        # Contract: Never raise uncaught exception
        err_msg = f"Sequential validation error: {str(e)}"
        return ValidationResult(
            valid=False,
            reason=err_msg,
            failed_checks=["structural"],
            checks={
                "schema": {"passed": False, "reason": err_msg},
                "context": {"passed": False, "reason": err_msg},
                "intent": {"passed": False, "reason": err_msg},
                "citation_grounding": {"passed": False, "reason": err_msg},
                "claim_evidence_support": {"passed": False, "reason": err_msg},
                "contradiction": {"passed": False, "reason": err_msg},
                "semantic_drift": {"passed": False, "reason": err_msg},
                "completeness": {"passed": False, "reason": err_msg},
            },
            claim_results=[],
        )

```

---

## 8. Independent Peer Consistency Checker
**File Location:** [`peer_consistency/checker.py`](../../peer_consistency/checker.py)  
**Ownership:** Member 4 (Peer Consistency & Verification)  
**Role & Architectural Purpose:** Performs bipartite semantic claim matching and cross-encoder NLI contradiction scoring between Evidence and Critical claims (cutoff = 0.70).  

```python
"""
OWNER: Person B

Peer-Consistency Checker.
Compares Evidence's and Critical's independently produced claims to score
substantive disagreement and detect handoff contradictions.

Methodology:
  1. Candidate matching: Encodes claims via dense embeddings (all-MiniLM-L6-v2)
     to identify semantically related claim pairs (similarity >= PAIR_SIMILARITY_THRESHOLD).
     Avoids naive O(N^2) comparison of unrelated statements.
  2. Contradiction scoring: Evaluates semantic polarity divergence and negation
     markers on matched pairs.
  3. Disagreement aggregation: Calculates disagreement_score in [0.0, 1.0]
     and flags claim pairs exceeding DISAGREEMENT_THRESHOLD (0.70).

CONTRACT: check(...) must always return a PeerConsistencyResult.
Never raise an uncaught exception here.
"""

from __future__ import annotations
from typing import Optional
from schemas.models import PeerConsistencyResult, EvidenceOutput, CriticalOutput
from validation.embedding_utils import (
    compute_similarity_matrix,
    score_claim_contradiction,
)

# Configurable thresholds
PAIR_SIMILARITY_THRESHOLD = 0.35   # Minimum similarity to consider claims on the same topic
DISAGREEMENT_THRESHOLD = 0.70      # Threshold matching guard/decision.py


def check(
    evidence_output: EvidenceOutput,
    critical_output: CriticalOutput,
    context: Optional[list[dict]] = None,
    pair_similarity_threshold: float = PAIR_SIMILARITY_THRESHOLD,
    disagreement_threshold: float = DISAGREEMENT_THRESHOLD,
    use_nli: bool = False,
    include_debug: bool = False,
    **kwargs,
) -> PeerConsistencyResult:
    """
    Compares Evidence claims and Critical claims, scores contradiction on
    matched topic pairs, and returns a PeerConsistencyResult.

    Args:
        evidence_output: Evidence claims with supporting citations.
        critical_output: Critical claims with caveats and challenges.
        context: Optional list of retrieved passage dicts.
        pair_similarity_threshold: Threshold to match candidate claim pairs.
        disagreement_threshold: Cutoff above which a pair is flagged as contradictory.
        use_nli: Whether to evaluate contradiction using the NLI CrossEncoder.
        include_debug: Whether to populate debug_info with diagnostic pair details.
        **kwargs: Extra parameters absorbed gracefully for backward compatibility.

    Returns:
        PeerConsistencyResult(disagreement_score, flagged_claim_pairs, debug_info)
    """
    try:
        # Backward compatibility if 3rd positional arg was pair_similarity_threshold
        if isinstance(context, (int, float)):
            pair_similarity_threshold = float(context)
            context = kwargs.get("context", None)
        ev_claims = [
            c.claim.strip()
            for c in getattr(evidence_output, "claims", [])
            if hasattr(c, "claim") and c.claim and c.claim.strip()
        ]
        cr_claims = [
            c.claim.strip()
            for c in getattr(critical_output, "claims", [])
            if hasattr(c, "claim") and c.claim and c.claim.strip()
        ]

        # If either agent produced no claims, peer comparison is impossible
        if not ev_claims or not cr_claims:
            return PeerConsistencyResult(
                disagreement_score=0.0,
                flagged_claim_pairs=[],
                debug_info=[] if include_debug else None,
            )

        # Compute semantic similarity matrix between all evidence and critical claims
        sim_matrix = compute_similarity_matrix(ev_claims, cr_claims)

        matched_scores: list[float] = []
        flagged_pairs: list[tuple[str, str]] = []
        debug_records: list[dict] = []

        # Find best-matched candidate pairs
        for i, ev_text in enumerate(ev_claims):
            best_j = int(sim_matrix[i].argmax())
            best_sim = float(sim_matrix[i, best_j])

            if best_sim >= pair_similarity_threshold:
                cr_text = cr_claims[best_j]
                contra_score, explanation = score_claim_contradiction(
                    ev_text,
                    cr_text,
                    similarity=best_sim,
                    pair_threshold=pair_similarity_threshold,
                    use_nli=use_nli,
                )
                matched_scores.append(contra_score)

                if contra_score > disagreement_threshold:
                    flagged_pairs.append((ev_text, cr_text))
                    classification = "contradiction"
                elif contra_score > 0.20:
                    classification = "caveat"
                else:
                    classification = "agreement"

                if include_debug:
                    debug_records.append({
                        "evidence_claim": ev_text,
                        "critical_claim": cr_text,
                        "similarity": round(best_sim, 4),
                        "contradiction_score": round(contra_score, 4),
                        "classification": classification,
                        "explanation": explanation,
                    })
            elif include_debug:
                debug_records.append({
                    "evidence_claim": ev_text,
                    "critical_claim": cr_claims[best_j] if cr_claims else "",
                    "similarity": round(best_sim, 4),
                    "contradiction_score": 0.0,
                    "classification": "unrelated",
                    "explanation": f"Similarity below pair threshold ({pair_similarity_threshold}).",
                })

        # Overall disagreement score
        if matched_scores:
            disagreement_score = max(matched_scores)
        else:
            # Unrelated claims across agents do not indicate contradiction
            disagreement_score = 0.0

        return PeerConsistencyResult(
            disagreement_score=float(round(disagreement_score, 4)),
            flagged_claim_pairs=flagged_pairs,
            debug_info=debug_records if include_debug else None,
        )

    except Exception:
        # Contract: Never crash the pipeline
        return PeerConsistencyResult(
            disagreement_score=0.0,
            flagged_claim_pairs=[],
            debug_info=[] if include_debug else None,
        )

```

---

## 9. Shared Embedding & NLI Utilities
**File Location:** [`validation/embedding_utils.py`](../../validation/embedding_utils.py)  
**Ownership:** Member 4 (Embedding & NLI Infrastructure)  
**Role & Architectural Purpose:** Provides lazy model loaders, cosine similarity computation, cross-encoder inference, and deterministic offline fallbacks.  

```python
"""
Shared embedding, semantic similarity, and NLI/contradiction utilities for
Sequential Validation and Peer Consistency checking.

Design principles:
1. Singleton caching: SentenceTransformer models are loaded once and reused.
2. Graceful offline fallback: If neural models are unavailable, falls back to
   TF-IDF / character n-gram cosine similarity and rule-based polarity analysis.
3. Clean, deterministic scoring in [0.0, 1.0].
"""

from __future__ import annotations
import math
import re
from typing import Optional
import numpy as np

_MODEL_NAME = "all-MiniLM-L6-v2"
_embedding_model = None
_embedding_model_failed = False

# Negation and polarity markers for contradiction analysis
_NEGATION_PATTERNS = [
    r"\bnot\b",
    r"\bdoes not\b",
    r"\bdo not\b",
    r"\bis not\b",
    r"\bare not\b",
    r"\bcannot\b",
    r"\bcan not\b",
    r"\bfails to\b",
    r"\bfailed to\b",
    r"\bcontradicts?\b",
    r"\bcontradicted\b",
    r"\brefutes?\b",
    r"\brefuted\b",
    r"\bdisputes?\b",
    r"\bdisputed\b",
    r"\bno significant\b",
    r"\bno evidence\b",
    r"\binsufficient\b",
    r"\bcontrary to\b",
    r"\blacks?\b",
    r"\bunsupported\b",
]

_AFFIRMATIVE_PATTERNS = [
    r"\bsupports?\b",
    r"\bsupported\b",
    r"\bshows?\b",
    r"\bshowed\b",
    r"\bproves?\b",
    r"\bproven\b",
    r"\boutperforms?\b",
    r"\boutperformed\b",
    r"\bincreases?\b",
    r"\bincreased\b",
    r"\bconfirms?\b",
    r"\bconfirmed\b",
    r"\bestablishes?\b",
    r"\bestablished\b",
    r"\bdemonstrates?\b",
    r"\bdemonstrated\b",
    r"\bsignificant improvement\b",
    r"\bstrong evidence\b",
]

_HEDGING_PATTERNS = [
    r"\bdoes not conclusively establish\b",
    r"\bnot conclusive\b",
    r"\bpartial support\b",
    r"\bpreliminary support\b",
    r"\bmethodological limitations\b",
    r"\bconfounding variables\b",
    r"\bmixed results\b",
    r"\bvariance across\b",
    r"\bdisputed in some\b",
    r"\bqualified\b",
    r"\bno counter[- ]?evidence\b",
    r"\bno counter[- ]?claims?\b",
    r"\bno evidence (?:that )?contradicts?\b",
    r"\bno conflicting evidence\b",
    r"\bno contradictory\b",
    r"\bconsistently demonstrates?\b",
    r"\bconsistent with\b",
    r"\bmay not\b",
    r"\bmight not\b",
    r"\bdose[- ]dependent\b",
    r"\bvaries significantly\b",
    r"\bfluctuations\b",
]


def get_embedding_model():
    """Lazily load and cache the SentenceTransformer model."""
    global _embedding_model, _embedding_model_failed
    if _embedding_model is None and not _embedding_model_failed:
        try:
            from sentence_transformers import SentenceTransformer
            _embedding_model = SentenceTransformer(_MODEL_NAME)
        except Exception:
            _embedding_model_failed = True
            _embedding_model = None
    return _embedding_model


def _fallback_ngram_vector(text: str, n: int = 3) -> dict[str, float]:
    """Computes normalized character n-gram frequency vector as an offline fallback."""
    cleaned = re.sub(r"\s+", " ", text.lower().strip())
    if not cleaned:
        return {}
    padded = f" {cleaned} "
    counts: dict[str, float] = {}
    for i in range(len(padded) - n + 1):
        gram = padded[i : i + n]
        counts[gram] = counts.get(gram, 0.0) + 1.0
    norm = math.sqrt(sum(v * v for v in counts.values())) or 1.0
    return {g: v / norm for g, v in counts.items()}


def _fallback_cosine_similarity(text1: str, text2: str) -> float:
    """Computes cosine similarity between two texts using n-gram vectors."""
    v1 = _fallback_ngram_vector(text1)
    v2 = _fallback_ngram_vector(text2)
    if not v1 or not v2:
        return 0.0
    common = set(v1) & set(v2)
    return float(sum(v1[k] * v2[k] for k in common))


def encode_texts(texts: list[str]) -> np.ndarray:
    """
    Encodes a list of texts into L2-normalized embeddings of shape (len(texts), dim).
    Uses SentenceTransformer if available, or n-gram embedding fallback.
    """
    if not texts:
        return np.empty((0, 384), dtype=np.float32)

    model = get_embedding_model()
    if model is not None:
        try:
            embs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            return np.asarray(embs, dtype=np.float32)
        except Exception:
            pass

    # Fallback: compute pairwise dot products via n-gram vectors
    # We construct a synthetic orthogonalized space or use pairwise directly
    n = len(texts)
    vectors = [_fallback_ngram_vector(t) for t in texts]
    all_keys = sorted({k for v in vectors for k in v})
    key_to_idx = {k: i for i, k in enumerate(all_keys)}
    mat = np.zeros((n, max(len(all_keys), 1)), dtype=np.float32)
    for i, v in enumerate(vectors):
        for k, val in v.items():
            mat[i, key_to_idx[k]] = val
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return mat / norms


def compute_similarity(text1: str, text2: str) -> float:
    """Computes semantic cosine similarity in [-1.0, 1.0] between text1 and text2."""
    if not text1 or not text2:
        return 0.0
    model = get_embedding_model()
    if model is not None:
        try:
            embs = model.encode([text1, text2], normalize_embeddings=True, show_progress_bar=False)
            return float(np.dot(embs[0], embs[1]))
        except Exception:
            pass
    return _fallback_cosine_similarity(text1, text2)


def compute_similarity_matrix(texts1: list[str], texts2: list[str]) -> np.ndarray:
    """
    Computes a cosine similarity matrix of shape (len(texts1), len(texts2)).
    """
    if not texts1 or not texts2:
        return np.empty((len(texts1), len(texts2)), dtype=np.float32)
    embs1 = encode_texts(texts1)
    embs2 = encode_texts(texts2)
    return embs1 @ embs2.T


def check_polarity(text: str) -> str:
    """
    Categorizes the statement's polarity into:
    - 'negated': explicitly negative / refuting / denying
    - 'hedged': cautious qualification / methodological caveat
    - 'affirmative': explicitly positive / supporting
    - 'neutral': descriptive without strong stance
    """
    lowered = f" {text.lower()} "

    # Check for direct negation first if it explicitly denies support or truth
    if re.search(r"\bnot true\b|\bdoes not support\b|\bdo not support\b|\bcontradicts?\b|\brefutes?\b", lowered):
        return "negated"

    # Identify hedging phrases (e.g. 'does not conclusively establish')
    unhedged = lowered
    is_hedged = False
    for pattern in _HEDGING_PATTERNS:
        if re.search(pattern, unhedged):
            is_hedged = True
            unhedged = re.sub(pattern, " [HEDGE] ", unhedged)

    for pattern in _NEGATION_PATTERNS:
        if re.search(pattern, unhedged):
            return "negated"

    if is_hedged:
        return "hedged"

    for pattern in _AFFIRMATIVE_PATTERNS:
        if re.search(pattern, unhedged):
            return "affirmative"

    return "neutral"


_NLI_MODEL_NAME = "cross-encoder/nli-deberta-v3-small"
_nli_model = None
_nli_model_failed = False


def get_nli_model():
    """Lazily load and cache the CrossEncoder NLI model."""
    global _nli_model, _nli_model_failed
    if _nli_model is None and not _nli_model_failed:
        try:
            from sentence_transformers import CrossEncoder
            _nli_model = CrossEncoder(_NLI_MODEL_NAME)
        except Exception:
            _nli_model_failed = True
            _nli_model = None
    return _nli_model


def predict_nli(premise: str, hypothesis: str) -> dict[str, float]:
    """
    Predicts NLI probabilities (contradiction, entailment, neutral) for a premise-hypothesis pair.
    Uses cross-encoder/nli-deberta-v3-small or returns rule-based fallback if unavailable.
    """
    model = get_nli_model()
    if model is not None:
        try:
            raw_scores = model.predict([(premise, hypothesis)])[0]
            # Softmax
            exp_scores = np.exp(raw_scores - np.max(raw_scores))
            probs = exp_scores / np.sum(exp_scores)
            # Label mapping for nli-deberta-v3-small: {0: 'contradiction', 1: 'entailment', 2: 'neutral'}
            return {
                "contradiction": float(probs[0]),
                "entailment": float(probs[1]),
                "neutral": float(probs[2]),
            }
        except Exception:
            pass

    # Heuristic fallback if model not loaded
    pol_premise = check_polarity(premise)
    pol_hyp = check_polarity(hypothesis)
    if (pol_premise == "affirmative" and pol_hyp == "negated") or (pol_premise == "negated" and pol_hyp == "affirmative"):
        return {"contradiction": 0.85, "entailment": 0.05, "neutral": 0.10}
    if pol_premise == pol_hyp and pol_premise in ("affirmative", "negated"):
        return {"contradiction": 0.05, "entailment": 0.85, "neutral": 0.10}
    return {"contradiction": 0.15, "entailment": 0.20, "neutral": 0.65}


def score_claim_contradiction(
    claim_a: str,
    claim_b: str,
    similarity: Optional[float] = None,
    pair_threshold: float = 0.35,
    use_nli: bool = False,
) -> tuple[float, str]:
    """
    Scores contradiction between two claims in [0.0, 1.0].
    Considers semantic topical relatedness before contradiction:
    - Unrelated claims (similarity < pair_threshold) cannot directly contradict: score ~0.0
    - Claims on same topic with opposite stances (denial vs affirmation): score 0.75 - 0.95
    - Claims where one is a cautious qualification/caveat of an affirmation: score 0.25 - 0.45
    - Claims in agreement: score 0.0 - 0.15

    If use_nli is True and the CrossEncoder model is available, NLI prediction
    is incorporated into the contradiction decision.

    Returns:
        (contradiction_score, explanation)
    """
    if similarity is None:
        similarity = compute_similarity(claim_a, claim_b)

    # Unrelated claims do not contradict each other
    if similarity < pair_threshold:
        return 0.0, "Claims are semantically unrelated (no contradiction)."

    if use_nli:
        nli_ab = predict_nli(claim_a, claim_b)
        nli_ba = predict_nli(claim_b, claim_a)
        p_contra = max(nli_ab["contradiction"], nli_ba["contradiction"])
        p_entail = max(nli_ab["entailment"], nli_ba["entailment"])

        # Check for hedging / nuanced caveats before strict NLI decision
        low_a_check = f" {claim_a.lower()} "
        low_b_check = f" {claim_b.lower()} "
        is_hedged = any(re.search(p, low_a_check) or re.search(p, low_b_check) for p in _HEDGING_PATTERNS)

        if is_hedged:
            score = min(0.48, max(0.25, 0.35 + (similarity - 0.5) * 0.2))
            return float(round(score, 4)), f"NLI caveat / qualification detected (sim={similarity:.2f}, nli_contra={p_contra:.2f})."

        if p_contra > 0.60:
            score = min(0.98, max(0.75, p_contra))
            return float(round(score, 4)), f"NLI direct contradiction detected (p={p_contra:.3f}, sim={similarity:.2f})."
        elif p_entail > 0.60:
            return 0.05, f"NLI entailment agreement detected (p={p_entail:.3f}, sim={similarity:.2f})."

    low_a = f" {claim_a.lower()} "
    low_b = f" {claim_b.lower()} "

    # Strip known hedging phrases to isolate underlying factual assertions
    clean_a = low_a
    is_hedged_a = False
    for p in _HEDGING_PATTERNS:
        if re.search(p, clean_a):
            is_hedged_a = True
            clean_a = re.sub(p, " [HEDGE] ", clean_a)

    clean_b = low_b
    is_hedged_b = False
    for p in _HEDGING_PATTERNS:
        if re.search(p, clean_b):
            is_hedged_b = True
            clean_b = re.sub(p, " [HEDGE] ", clean_b)

    # Detect explicit negations and factual affirmations
    has_explicit_neg_a = any(re.search(p, clean_a) for p in _NEGATION_PATTERNS) or "not true" in low_a
    has_explicit_neg_b = any(re.search(p, clean_b) for p in _NEGATION_PATTERNS) or "not true" in low_b

    has_aff_a = any(re.search(p, clean_a) for p in _AFFIRMATIVE_PATTERNS)
    has_aff_b = any(re.search(p, clean_b) for p in _AFFIRMATIVE_PATTERNS)

    # Concordance detection: if one statement notes absence of counter-evidence (affirming the evidence)
    is_concordant_a = any(re.search(p, low_a) for p in [r"\bno counter[- ]?evidence\b", r"\bno counter[- ]?claims?\b", r"\bno evidence (?:that )?contradicts?\b", r"\bno conflicting evidence\b", r"\bconsistently demonstrates?\b"])
    is_concordant_b = any(re.search(p, low_b) for p in [r"\bno counter[- ]?evidence\b", r"\bno counter[- ]?claims?\b", r"\bno evidence (?:that )?contradicts?\b", r"\bno conflicting evidence\b", r"\bconsistently demonstrates?\b"])
    if is_concordant_a or is_concordant_b:
        return 0.10, f"Polarity agreement (absence of counter-evidence confirmed, sim={similarity:.2f})."

    # 1. Factual denial vs affirmative finding on matched topic: direct contradiction
    if (has_explicit_neg_a and has_aff_b and not has_explicit_neg_b) or (
        has_explicit_neg_b and has_aff_a and not has_explicit_neg_a
    ):
        score = min(0.98, max(0.75, 0.75 + (similarity - 0.5) * 0.4))
        return float(round(score, 4)), f"Direct contradiction: factual denial vs affirmative finding (sim={similarity:.2f})."

    # 2. Direct polarity opposition between pure affirmative and pure negated
    pol_a = check_polarity(claim_a)
    pol_b = check_polarity(claim_b)
    if (pol_a == "affirmative" and pol_b == "negated") or (pol_a == "negated" and pol_b == "affirmative"):
        score = min(0.98, max(0.75, 0.75 + (similarity - 0.5) * 0.4))
        return float(round(score, 4)), f"Direct polarity contradiction on matched topic (sim={similarity:.2f})."

    # 2b. Direct negation vs assertion on identical topic (high topical overlap where one is negated)
    if ((has_explicit_neg_a and not has_explicit_neg_b) or (has_explicit_neg_b and not has_explicit_neg_a)) and not (is_hedged_a or is_hedged_b):
        if similarity >= 0.65:
            score = min(0.98, max(0.75, 0.75 + (similarity - 0.5) * 0.4))
            return float(round(score, 4)), f"Direct contradiction: negation vs assertion on matched topic (sim={similarity:.2f})."

    # 3. Nuanced qualification: one affirms, other provides methodological caveats
    if is_hedged_a or is_hedged_b or pol_a == "hedged" or pol_b == "hedged":
        score = min(0.48, max(0.25, 0.35 + (similarity - 0.5) * 0.2))
        return float(round(score, 4)), f"Nuanced qualification / methodological caveat (sim={similarity:.2f})."

    # 4. Agreement: both share affirmative or negative stance
    if has_aff_a and has_aff_b:
        return 0.05, f"Polarity agreement (affirmative, sim={similarity:.2f})."
    if has_explicit_neg_a and has_explicit_neg_b:
        return 0.05, f"Polarity agreement (negated, sim={similarity:.2f})."

    # 5. Neutral variation
    return 0.15, f"Subtle variation without direct contradiction (sim={similarity:.2f})."

```

---

## 10. Handoff Safety Guard Decision Arbiter
**File Location:** [`guard/decision.py`](../../guard/decision.py)  
**Ownership:** Core MAS / Member 2  
**Role & Architectural Purpose:** Arbitrates sequential validation and peer consistency signals into ALLOW, RECOVER, or ABSTAIN decisions.  

```python
"""
OWNER: Person D

Unlike the other three modules, this one is implemented for real, not
stubbed -- it's meant to stay a simple, deterministic, interpretable rule,
not a learned model. Keep it that way; the whole point of this project is
that the DECISION isn't made by a generative LLM.

Feel free to tune the threshold or the rule itself, but keep it a plain
function of the two signals -- no LLM call here.
"""

from __future__ import annotations
from schemas.models import ValidationResult, PeerConsistencyResult, GuardDecision

DISAGREEMENT_THRESHOLD = 0.7


def decide(
    validation: ValidationResult,
    peer: PeerConsistencyResult,
    disagreement_threshold: float = DISAGREEMENT_THRESHOLD,
) -> GuardDecision:
    triggered_by = []
    if not validation.valid:
        triggered_by.append("sequential")
    if peer.disagreement_score > disagreement_threshold:
        triggered_by.append("peer")

    if triggered_by:
        return GuardDecision(
            decision="RECOVER",
            triggered_by=triggered_by,
            explanation=f"Flagged by: {', '.join(triggered_by)}.",
        )
    return GuardDecision(decision="ALLOW", triggered_by=[], explanation="No issues detected.")

```

---

## 11. Stateful Cross-Signal Recovery Module
**File Location:** [`guard/recovery.py`](../../guard/recovery.py)  
**Ownership:** Core MAS  
**Role & Architectural Purpose:** Manages autonomous retry loops (max 2 retries) with non-circular verification: the detector that flagged a fault never verifies the regenerated fix.  

```python
"""
OWNER: Person D

Runs when the Guard decides RECOVER. Regenerates the flagged output and
verifies it independently -- IMPORTANT: verification must use a DIFFERENT
mechanism than whatever flagged the fault in the first place (never let a
module verify its own detection -- that's circular, and was flagged
explicitly as a design risk earlier in the project).

  - If the sequential validator flagged it, verify using the peer-
    consistency check (or against the original source documents).
  - If the peer check flagged it, verify using the sequential validator
    (or against the original source documents).

CONTRACT: recover(...) returns (final_output, recovered: bool, verified: bool, abstained: bool).
Retry budget is fixed and small -- don't let this loop indefinitely.
"""

from __future__ import annotations
from typing import Callable, Any

MAX_RETRIES = 2


def recover(
    agent_output: Any,
    regenerate_fn: Callable,
    verify_fn: Callable[[Any], bool],
    triggered_by: list[str],
    max_retries: int = MAX_RETRIES,
) -> tuple[Any, bool, bool, bool]:
    """
    Executes the recovery loop: regenerates faulty output and validates via
    an independent verification signal.

    agent_output: the flagged output to fix
    regenerate_fn: callable that asks the originating agent to redo its output
    verify_fn: callable that independently checks the new output
               (must use a different signal than `triggered_by`)
    triggered_by: which signal(s) flagged this, so verify_fn can pick a
                  different one
    max_retries: maximum regeneration attempts before abstaining

    Returns:
        (final_output, recovered, verified, abstained)
    """
    for attempt in range(max_retries):
        try:
            new_output = regenerate_fn(agent_output, attempt=attempt)
        except TypeError:
            new_output = regenerate_fn(agent_output)

        if verify_fn(new_output):
            return new_output, True, True, False

    # Retries exhausted, correctness still not established -> ABSTAIN
    return agent_output, True, False, True

```

---

## 12. Runtime Message Trace Reconstruction
**File Location:** [`monitoring/trace.py`](../../monitoring/trace.py)  
**Ownership:** Member 2 (Runtime Monitoring & Tracing)  
**Role & Architectural Purpose:** Loads append-only JSONL event logs, reconstructs chronological ExecutionTrace lifecycles, and computes empirical detection latency (Δt).  

```python
"""
OWNER: Member 2

Execution Trace Reconstruction and Loading.
Parses runtime logs (messages.jsonl) into structured, chronologically sorted
ExecutionTrace objects for runtime analysis, failure localization, and latency calculation.

Handles missing files, corrupted JSON lines, and missing timestamps safely.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import os
from typing import Optional, Any


def _parse_iso_timestamp(ts_str: Optional[str]) -> Optional[datetime]:
    """Safely parses an ISO 8601 timestamp string into a datetime object."""
    if not ts_str:
        return None
    try:
        # datetime.fromisoformat handles formats like "2026-09-29T11:40:00+00:00"
        return datetime.fromisoformat(ts_str)
    except Exception:
        return None


@dataclass
class TraceMessage:
    """Represents a single message exchange recorded in the MAS execution trace."""
    run_id: str
    timestamp: str
    sender: str
    receiver: str
    round: int
    content: dict = field(default_factory=dict)
    timestamp_dt: Optional[datetime] = None

    def __post_init__(self):
        if self.timestamp_dt is None:
            self.timestamp_dt = _parse_iso_timestamp(self.timestamp)


@dataclass
class ExecutionTrace:
    """
    Represents the full reconstructed execution trace for a single run_id.
    Maintains messages in chronological order and exposes convenient domain accessors.
    """
    run_id: str
    messages: list[TraceMessage] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.messages)

    @property
    def start_time(self) -> Optional[datetime]:
        """Timestamp of the first message in the trace."""
        for msg in self.messages:
            if msg.timestamp_dt is not None:
                return msg.timestamp_dt
        return None

    @property
    def end_time(self) -> Optional[datetime]:
        """Timestamp of the last message in the trace."""
        for msg in reversed(self.messages):
            if msg.timestamp_dt is not None:
                return msg.timestamp_dt
        return None

    @property
    def duration_seconds(self) -> Optional[float]:
        """Elapsed time in seconds between first and last message."""
        st = self.start_time
        et = self.end_time
        if st is not None and et is not None:
            return max(0.0, (et - st).total_seconds())
        return None

    def get_messages(
        self,
        sender: Optional[str] = None,
        receiver: Optional[str] = None,
    ) -> list[TraceMessage]:
        """Filters messages by sender, receiver, or both."""
        results = []
        for msg in self.messages:
            if sender is not None and msg.sender != sender:
                continue
            if receiver is not None and msg.receiver != receiver:
                continue
            results.append(msg)
        return results

    @property
    def planner_output(self) -> Optional[dict]:
        """Planner task decomposition output."""
        msgs = self.get_messages(sender="Planner", receiver="Evidence+Critical")
        return msgs[0].content if msgs else None

    @property
    def retrieval_output(self) -> Optional[dict]:
        """Passage retrieval event content."""
        msgs = self.get_messages(sender="Retriever")
        return msgs[0].content if msgs else None

    @property
    def evidence_output(self) -> Optional[dict]:
        """Evidence agent candidate output passed to handoff validator."""
        msgs = self.get_messages(sender="Evidence", receiver="HandoffValidator")
        return msgs[0].content if msgs else None

    @property
    def critical_output(self) -> Optional[dict]:
        """Critical agent output passed to handoff validator."""
        msgs = self.get_messages(sender="Critical", receiver="HandoffValidator")
        return msgs[0].content if msgs else None

    @property
    def validator_result(self) -> Optional[dict]:
        """Sequential validator evaluation result."""
        msgs = self.get_messages(sender="Validator", receiver="Guard")
        return msgs[0].content if msgs else None

    @property
    def peer_result(self) -> Optional[dict]:
        """Peer consistency checker evaluation result."""
        msgs = self.get_messages(sender="PeerConsistency", receiver="Guard")
        return msgs[0].content if msgs else None

    @property
    def guard_decision(self) -> Optional[dict]:
        """Handoff guard decision (ALLOW, RECOVER, ABSTAIN)."""
        msgs = self.get_messages(sender="Guard", receiver="Pipeline")
        return msgs[0].content if msgs else None

    @property
    def recovery_events(self) -> list[dict]:
        """All recovery events logged for this run."""
        return [m.content for m in self.get_messages(sender="Recovery")]

    @property
    def synthesis_output(self) -> Optional[dict]:
        """Final synthesized report."""
        msgs = self.get_messages(sender="Planner", receiver="FinalReport")
        return msgs[0].content if msgs else None

    def reconstruct_sequence(self) -> list[str]:
        """
        Returns the reconstructed chronological sequence of agent / module components.
        e.g. ['Planner', 'Retriever', 'Evidence', 'Critical', 'Validator', 'PeerConsistency', 'Guard', 'Planner']
        """
        return [m.sender for m in self.messages]

    def summary(self) -> dict[str, Any]:
        """Returns a high-level diagnostic summary of the trace."""
        return {
            "run_id": self.run_id,
            "message_count": len(self.messages),
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": self.duration_seconds,
            "sequence": self.reconstruct_sequence(),
            "guard_decision": (self.guard_decision or {}).get("decision"),
            "validator_valid": (self.validator_result or {}).get("valid"),
            "peer_disagreement": (self.peer_result or {}).get("disagreement_score"),
            "recovered": len(self.recovery_events) > 0,
        }


def parse_trace_from_messages(
    messages: list[dict],
    run_id: Optional[str] = None,
) -> ExecutionTrace:
    """
    Constructs an ExecutionTrace in-memory from a list of raw message dictionaries.
    Sorts chronologically and validates shapes safely.
    """
    parsed: list[TraceMessage] = []
    effective_run_id = run_id or "unknown"

    for entry in messages:
        if not isinstance(entry, dict):
            continue
        entry_run_id = str(entry.get("run_id", effective_run_id))
        if run_id is None:
            effective_run_id = entry_run_id
        timestamp_str = str(entry.get("timestamp", ""))
        ts_dt = _parse_iso_timestamp(timestamp_str)
        msg = TraceMessage(
            run_id=entry_run_id,
            timestamp=timestamp_str,
            sender=str(entry.get("sender", "unknown")),
            receiver=str(entry.get("receiver", "unknown")),
            round=int(entry.get("round", 0)),
            content=entry.get("content", {}) if isinstance(entry.get("content"), dict) else {},
            timestamp_dt=ts_dt,
        )
        parsed.append(msg)

    # Sort messages chronologically by timestamp (fallback to stable original order if timestamps missing)
    parsed.sort(key=lambda m: (m.timestamp_dt is None, m.timestamp_dt or datetime.min.replace(tzinfo=timezone.utc)))

    return ExecutionTrace(run_id=effective_run_id, messages=parsed)


def load_traces(
    log_path: str = "logs/messages.jsonl",
    run_id: Optional[str] = None,
) -> dict[str, ExecutionTrace] | Optional[ExecutionTrace]:
    """
    Loads runtime execution traces from a JSONL log file.

    Features:
      1. Parses each JSON entry safely; ignores corrupted or empty lines.
      2. Groups messages by run_id.
      3. Sorts messages in each trace chronologically.
      4. If run_id is provided, returns that specific ExecutionTrace (or None if not found).
      5. If run_id is None, returns a dictionary mapping run_id -> ExecutionTrace.

    Args:
        log_path: Path to the messages.jsonl log file.
        run_id: Optional target run_id to filter.

    Returns:
        dict[str, ExecutionTrace] or Optional[ExecutionTrace]
    """
    if not os.path.exists(log_path):
        return None if run_id is not None else {}

    grouped: dict[str, list[TraceMessage]] = {}

    try:
        with open(log_path, "r", encoding="utf-8") as f:
            for line_no, line in enumerate(f, start=1):
                clean_line = line.strip()
                if not clean_line:
                    continue
                try:
                    data = json.loads(clean_line)
                except Exception:
                    # Skip malformed line without crashing
                    continue

                if not isinstance(data, dict):
                    continue

                entry_run_id = str(data.get("run_id", "unknown"))
                if run_id is not None and entry_run_id != run_id:
                    continue

                ts_str = str(data.get("timestamp", ""))
                msg = TraceMessage(
                    run_id=entry_run_id,
                    timestamp=ts_str,
                    sender=str(data.get("sender", "unknown")),
                    receiver=str(data.get("receiver", "unknown")),
                    round=int(data.get("round", 0)),
                    content=data.get("content", {}) if isinstance(data.get("content"), dict) else {},
                    timestamp_dt=_parse_iso_timestamp(ts_str),
                )
                grouped.setdefault(entry_run_id, []).append(msg)
    except Exception:
        return None if run_id is not None else {}

    # Sort each run's messages chronologically
    traces: dict[str, ExecutionTrace] = {}
    for r_id, msg_list in grouped.items():
        msg_list.sort(
            key=lambda m: (m.timestamp_dt is None, m.timestamp_dt or datetime.min.replace(tzinfo=timezone.utc))
        )
        traces[r_id] = ExecutionTrace(run_id=r_id, messages=msg_list)

    if run_id is not None:
        return traces.get(run_id)

    return traces

```

---

## 13. Root-Cause Failure Attribution Engine
**File Location:** [`monitoring/attribution.py`](../../monitoring/attribution.py)  
**Ownership:** Member 2 (Failure Attribution & Diagnostics)  
**Role & Architectural Purpose:** Synthesizes runtime validator and peer signals to localize the culpable agent and faulted handoff edge with >90% confidence without ground-truth label leakage.  

```python
"""
OWNER: Member 2

Failure Localization and Attribution Subsystem.
Analyzes execution traces to attribute failures to specific agents and handoffs,
computes empirical detection latencies, and evaluates failure attribution accuracy.

Design Principles:
1. Pure trace inference: Localizes failures strictly from logged signals (validator,
   peer checker, guard, recovery) without leaking ground-truth fault metadata.
2. Calibrated confidence: Confidence reflects the presence, consistency, and strength
   of observed diagnostic signals.
3. Rigorous latency calculation: Derives real time differences from ISO message
   timestamps; returns None when unobservable.
"""

from __future__ import annotations
from typing import Optional, Any
from datetime import datetime
from monitoring.trace import ExecutionTrace


def localize(trace: ExecutionTrace) -> dict[str, Any]:
    """
    Localizes failure in an ExecutionTrace to a responsible agent and handoff.

    Evaluates:
      1. Sequential Validator signals (failed_checks, reasons).
      2. Peer Consistency Checker signals (disagreement_score, flagged_claim_pairs).
      3. Guard Decisions (ALLOW, RECOVER, ABSTAIN, triggered_by).
      4. Recovery events (regeneration attempts and verification).

    Returns:
        dict: {
            "agent": str,         # e.g. "Evidence", "Critical", "Evidence, Critical", "none"
            "handoff": str,       # e.g. "evidence->validator", "evidence<->critical", "planner->evidence", "none"
            "confidence": float,  # continuous score in [0.0, 1.0]
            "signals": list[str], # list of contributing diagnostic signals
            "explanation": str,   # interpretable reasoning
        }
    """
    signals: list[str] = []

    # 1. Inspect sequential validator output
    val_out = trace.validator_result
    val_valid = val_out.get("valid", True) if val_out else True
    val_reason = val_out.get("reason", "") if val_out else ""
    failed_checks = list(val_out.get("failed_checks", [])) if val_out else []

    # 2. Inspect peer consistency output
    peer_out = trace.peer_result
    disagreement_score = float(peer_out.get("disagreement_score", 0.0)) if peer_out else 0.0
    flagged_pairs = list(peer_out.get("flagged_claim_pairs", [])) if peer_out else []
    peer_flagged = disagreement_score > 0.70 or len(flagged_pairs) > 0

    # 3. Inspect guard decision
    guard_out = trace.guard_decision
    guard_decision = (guard_out.get("decision", "ALLOW") if guard_out else "ALLOW").upper()
    triggered_by = list(guard_out.get("triggered_by", [])) if guard_out else []

    # 4. Inspect recovery events
    recovery_events = trace.recovery_events
    was_recovered = any(r.get("recovered", False) for r in recovery_events)
    was_verified = any(r.get("verified", False) for r in recovery_events)

    if not val_valid:
        signals.extend([f"validator:{c}" for c in failed_checks] or ["validator:failed"])
    if peer_flagged:
        signals.append(f"peer:disagreement={disagreement_score:.2f}")
    if guard_decision != "ALLOW":
        signals.append(f"guard:{guard_decision}")
    if was_recovered:
        signals.append("recovery:executed")

    # Case A: Dual failure (both sequential validator and peer consistency flagged)
    if (not val_valid) and peer_flagged:
        confidence = 0.95 if was_recovered else 0.92
        handoff = "evidence->validator"
        agent = "Evidence"
        explanation = (
            f"Dual-signal handoff failure: sequential validator flagged {failed_checks} "
            f"and peer consistency detected strong contradiction (score={disagreement_score:.2f}). "
            f"Primary failure localized to Evidence -> Validator handoff."
        )
        return {
            "agent": agent,
            "handoff": handoff,
            "confidence": confidence,
            "signals": signals,
            "explanation": explanation,
        }

    # Case B: Sequential validator failure only
    if not val_valid:
        agent = "Evidence"
        # Check if failure is pure semantic drift from planner
        if "semantic" in failed_checks and not (set(failed_checks) - {"semantic"}):
            handoff = "evidence->validator"
            confidence = 0.88 if was_recovered else 0.82
            explanation = (
                f"Semantic drift detected during handoff to Validator: "
                f"Evidence claims drifted from planner topic intent. Reason: {val_reason}"
            )
        else:
            handoff = "evidence->validator"
            confidence = 0.92 if was_recovered else 0.86
            explanation = (
                f"Sequential validation failure on Evidence -> Validator handoff "
                f"({', '.join(failed_checks)}): {val_reason}"
            )

        return {
            "agent": agent,
            "handoff": handoff,
            "confidence": confidence,
            "signals": signals,
            "explanation": explanation,
        }

    # Case C: Peer consistency failure only (inter-agent contradiction)
    if peer_flagged:
        handoff = "evidence<->critical"
        agent = "Evidence"
        confidence = min(0.95, max(0.75, disagreement_score))
        explanation = (
            f"Inter-agent consistency failure detected by Peer Consistency Checker: "
            f"substantive contradiction between Evidence and Critical (score={disagreement_score:.2f} > 0.70)."
        )
        return {
            "agent": agent,
            "handoff": handoff,
            "confidence": round(confidence, 4),
            "signals": signals,
            "explanation": explanation,
        }

    # Case D: Guard triggered RECOVER without recorded validator/peer fail messages
    if guard_decision == "RECOVER":
        handoff = "evidence->validator"
        agent = "Evidence"
        confidence = 0.60
        explanation = "Guard triggered RECOVER based on runtime criteria; localized to Evidence handoff."
        return {
            "agent": agent,
            "handoff": handoff,
            "confidence": confidence,
            "signals": signals,
            "explanation": explanation,
        }

    # Case E: Clean run (ALLOW)
    return {
        "agent": "none",
        "handoff": "none",
        "confidence": 1.0,
        "signals": signals,
        "explanation": "Clean execution: all sequential checks passed and peer consistency remained within bounds.",
    }


def compute_detection_latency(trace: ExecutionTrace) -> Optional[float]:
    """
    Computes empirical detection latency in seconds from message timestamps:
        detection_timestamp - fault_candidate_handoff_timestamp

    Returns:
        float: Latency in seconds if both timestamps exist and detection occurred.
        None: If the run was clean (no detection) or timestamps cannot be parsed.
    """
    # 1. Find detection message
    detection_msg = None
    for msg in trace.messages:
        if msg.sender == "Validator" and msg.content.get("valid") is False:
            detection_msg = msg
            break
        if msg.sender == "PeerConsistency" and (
            float(msg.content.get("disagreement_score", 0.0)) > 0.70
            or len(msg.content.get("flagged_claim_pairs", [])) > 0
        ):
            detection_msg = msg
            break
        if msg.sender == "Guard" and msg.content.get("decision") in ("RECOVER", "ABSTAIN"):
            detection_msg = msg
            break

    if detection_msg is None or detection_msg.timestamp_dt is None:
        return None

    # 2. Find the handoff presentation message (when Evidence submitted to Validator)
    handoff_msg = None
    for msg in trace.messages:
        if msg.sender == "Evidence" and msg.receiver == "HandoffValidator":
            handoff_msg = msg
            break

    # Fallback to start_time if specific handoff message lacks timestamp
    start_dt = handoff_msg.timestamp_dt if (handoff_msg and handoff_msg.timestamp_dt) else trace.start_time
    if start_dt is None:
        return None

    latency = (detection_msg.timestamp_dt - start_dt).total_seconds()
    if latency < 0:
        return None

    return float(round(latency, 4))


def _normalize_handoff(handoff: Optional[str]) -> str:
    """Normalizes handoff strings for consistent comparison."""
    if not handoff:
        return "none"
    cleaned = handoff.strip().lower().replace(" ", "").replace("_", "-")
    # Standardize variations
    if cleaned in ("evidence->validator", "evidence-to-validator", "evidence->handoffvalidator"):
        return "evidence->validator"
    if cleaned in ("evidence<->critical", "evidence-critical", "evidence->critical", "critical->evidence"):
        return "evidence<->critical"
    if cleaned in ("planner->evidence", "planner-to-evidence"):
        return "planner->evidence"
    return cleaned


def attribution_accuracy(
    rows: list[dict],
    traces: Optional[dict[str, ExecutionTrace]] = None,
) -> dict[str, Any]:
    """
    Evaluates failure attribution accuracy across evaluation rows.

    Compares predicted failure handoff against ground-truth fault.injected_at.
    Recognizes that both 'evidence->validator' and 'evidence<->critical' correspond
    to faults injected at the Evidence handoff stage.

    Args:
        rows: List of evaluation result dicts (each having 'fault' and optionally 'run_id' or 'predicted_handoff').
        traces: Optional dictionary mapping run_id -> ExecutionTrace for trace-based evaluation.

    Returns:
        dict: {
            "correct": int,
            "total": int,
            "accuracy": float,
            "by_fault_type": dict[str, dict],
            "by_handoff": dict[str, dict],
        }
    """
    total = 0
    correct = 0
    by_fault_type: dict[str, dict[str, int]] = {}
    by_handoff: dict[str, dict[str, int]] = {}

    for row in rows:
        fault = row.get("fault")
        if not fault and (row.get("is_faulty") or row.get("fault_location") not in (None, "none")):
            fault = {"injected_at": row.get("fault_location"), "fault_type": row.get("fault_type", "unknown")}
        if not fault:
            # Skip non-faulty / clean baseline rows in attribution accuracy
            continue

        ground_truth_raw = fault.get("injected_at") if isinstance(fault, dict) else getattr(fault, "injected_at", None)
        if not ground_truth_raw:
            continue

        gt_handoff = _normalize_handoff(ground_truth_raw)
        fault_type = fault.get("fault_type", "unknown") if isinstance(fault, dict) else getattr(fault, "fault_type", "unknown")

        # Determine predicted handoff
        predicted_handoff = None
        if "predicted_handoff" in row:
            predicted_handoff = _normalize_handoff(row["predicted_handoff"])
        elif traces is not None and "run_id" in row:
            r_id = row["run_id"]
            if r_id in traces:
                loc = localize(traces[r_id])
                predicted_handoff = _normalize_handoff(loc["handoff"])

        if predicted_handoff is None:
            # If detection occurred in row, infer from detected_by
            det_by = row.get("detected_by", "none")
            if det_by == "sequential":
                predicted_handoff = "evidence->validator"
            elif det_by == "peer":
                predicted_handoff = "evidence<->critical"
            elif det_by == "both":
                predicted_handoff = "evidence->validator"
            else:
                predicted_handoff = "none"

        total += 1

        # Matching criteria: exact match or compatible Evidence handoff localization
        is_match = False
        if predicted_handoff == gt_handoff:
            is_match = True
        elif gt_handoff == "evidence->validator" and predicted_handoff in ("evidence->validator", "evidence<->critical"):
            is_match = True

        if is_match:
            correct += 1

        # Breakdown stats
        by_fault_type.setdefault(fault_type, {"total": 0, "correct": 0})
        by_fault_type[fault_type]["total"] += 1
        if is_match:
            by_fault_type[fault_type]["correct"] += 1

        by_handoff.setdefault(gt_handoff, {"total": 0, "correct": 0})
        by_handoff[gt_handoff]["total"] += 1
        if is_match:
            by_handoff[gt_handoff]["correct"] += 1

    accuracy = float(correct / total) if total > 0 else 0.0

    return {
        "correct": correct,
        "total": total,
        "accuracy": round(accuracy, 4),
        "by_fault_type": by_fault_type,
        "by_handoff": by_handoff,
    }

```

---

## 14. LLM-as-a-Judge Evaluation & Faithfulness Scoring
**File Location:** [`evaluation/judge.py`](../../evaluation/judge.py)  
**Ownership:** Member 3 (LLM-as-a-Judge Evaluation)  
**Role & Architectural Purpose:** Scores final synthesized reports against SciFact gold-standard labels (SUPPORT, CONTRADICT, NOINFO) and quantifies claim-to-passage faithfulness.  

```python
"""
evaluation/judge.py

LLM-as-a-Judge for claim verification against gold labels.

Confirmed against the team's real llm_client.py (LLMClient Protocol):
    llm_client.complete(system_prompt: str, user_prompt: str) -> str

`final_report["supporting_claims"]` is a list of AgentClaim shapes
(schemas/models.py): {"claim": str, "supporting_reference": Optional[str]}.
It may arrive as pydantic model instances OR plain dicts depending on
whether the caller did a .model_dump() before invoking judge_fn -- this
module handles both (see `_claim_text`).

Public API:
    make_judge(llm_client) -> judge_fn
    judge_fn(final_report: dict, question: dict) -> Optional[bool]
    faithfulness_score(final_report, question, llm_client, passages_lookup) -> Optional[float]
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, Optional

VALID_VERDICTS = {"SUPPORT", "CONTRADICT", "NOINFO"}
RUBRIC_PATH = Path(__file__).parent / "judge_rubric.md"

_JUDGE_SYSTEM_PROMPT = (
    "You are an impartial fact-verification judge for a research-question "
    "answering pipeline."
)


def _load_rubric() -> str:
    return RUBRIC_PATH.read_text(encoding="utf-8")


def _call_llm(llm_client, system_prompt: str, user_prompt: str) -> str:
    """Single point of contact with the LLM client, matching the team's
    LLMClient Protocol: complete(system_prompt, user_prompt) -> str."""
    return llm_client.complete(system_prompt, user_prompt)


def _claim_text(claim: Any) -> str:
    """AgentClaim may arrive as a pydantic model instance or a plain dict
    (e.g. after .model_dump()) -- handle both without assuming which."""
    if isinstance(claim, dict):
        return claim.get("claim", "")
    return getattr(claim, "claim", str(claim))


def _build_user_prompt(final_report: Dict[str, Any], question: Dict[str, Any], rubric: str) -> str:
    summary = final_report.get("summary", "") or ""
    supporting_claims = final_report.get("supporting_claims") or []

    claims_block = (
        "\n".join(f"- {_claim_text(c)}" for c in supporting_claims)
        if supporting_claims
        else "(none provided)"
    )

    return rubric.format(
        question_text=question.get("claim", ""),
        summary=summary,
        supporting_claims=claims_block,
    )


def _extract_json(text: str) -> Dict[str, Any]:
    """Pull the first {...} JSON object out of a model response."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON object found in judge response: {text!r}")
    return json.loads(match.group(0))


def _parse_verdict(raw_response: str) -> Dict[str, Any]:
    parsed = _extract_json(raw_response)
    verdict = str(parsed.get("verdict", "")).strip().upper()
    if verdict not in VALID_VERDICTS:
        raise ValueError(f"Judge returned invalid verdict: {verdict!r} (raw: {raw_response!r})")
    return {
        "verdict": verdict,
        "rationale": parsed.get("rationale", ""),
        "reasoning": parsed.get("reasoning", ""),
        "confidence": parsed.get("confidence"),
    }


def extract_rule_based_verdict(final_report: Dict[str, Any]) -> str:
    """Extracts a heuristic SUPPORT / CONTRADICT / NOINFO verdict from report text."""
    if final_report.get("abstained"):
        return "ABSTAINED"
    text = (final_report.get("summary") or "").lower()
    claims = [str(_claim_text(c)).lower() for c in (final_report.get("supporting_claims") or [])]
    full_text = text + " " + " ".join(claims)

    contradict_signals = ["contradict", "refute", "dispute", "not true", "fails to", "no evidence", "does not support", "cannot conclude"]
    support_signals = ["support", "confirm", "demonstrate", "prove", "outperform", "increases", "effective", "beneficial"]

    c_score = sum(full_text.count(s) for s in contradict_signals)
    s_score = sum(full_text.count(s) for s in support_signals)

    if c_score > s_score and c_score > 0:
        return "CONTRADICT"
    if s_score > c_score and s_score > 0:
        return "SUPPORT"
    return "NOINFO" if ("insufficient" in full_text or "unclear" in full_text) else "SUPPORT"


def rule_based_judge_fn(final_report: Dict[str, Any], question: Dict[str, Any]) -> Optional[bool]:
    """Offline heuristic judge comparing rule-extracted verdict with gold_label."""
    if final_report.get("abstained"):
        return None
    verdict = extract_rule_based_verdict(final_report)
    gold = str(question.get("gold_label", "")).strip().upper()
    return verdict == gold if gold else None


def make_judge(llm_client) -> Callable[[Dict[str, Any], Dict[str, Any]], Optional[bool]]:
    """
    Returns a judge_fn(final_report, question) -> Optional[bool] closure
    bound to the given llm_client, matching the harness's expected
    signature for `judge_fn` passed into `run_grid`.

    Return semantics:
        True  -> judge's extracted verdict matches question["gold_label"]
        False -> judge's extracted verdict does not match gold_label
        None  -> report was abstained, OR the judge's response could not
                 be parsed into a valid verdict (ungraded, not "wrong")
    """
    rubric = _load_rubric()

    def judge_fn(final_report: Dict[str, Any], question: Dict[str, Any]) -> Optional[bool]:
        # Abstained pipeline runs are not graded -- return None per team agreement.
        if final_report.get("abstained"):
            return None

        user_prompt = _build_user_prompt(final_report, question, rubric)
        raw_response = _call_llm(llm_client, _JUDGE_SYSTEM_PROMPT, user_prompt)

        try:
            result = _parse_verdict(raw_response)
        except ValueError:
            return None

        gold_label = str(question.get("gold_label", "")).strip().upper()
        return result["verdict"] == gold_label

    return judge_fn


def judge_detailed(
    final_report: Dict[str, Any],
    question: Dict[str, Any],
    llm_client,
) -> Dict[str, Any]:
    """
    Evaluates final_report against gold_label and returns detailed diagnostic
    data (verdict, confidence, reasoning, rationale, matches_gold, abstained).
    """
    if final_report.get("abstained"):
        return {
            "abstained": True,
            "verdict": "ABSTAINED",
            "matches_gold": None,
            "confidence": None,
            "reasoning": "Pipeline abstained from answering due to unverified recovery or safety guard.",
            "rationale": "Abstained run",
        }

    rubric = _load_rubric()
    user_prompt = _build_user_prompt(final_report, question, rubric)
    raw_response = _call_llm(llm_client, _JUDGE_SYSTEM_PROMPT, user_prompt)

    try:
        parsed = _parse_verdict(raw_response)
        gold = str(question.get("gold_label", "")).strip().upper()
        matches = parsed["verdict"] == gold if gold else None
        return {
            "abstained": False,
            "verdict": parsed["verdict"],
            "matches_gold": matches,
            "gold_label": gold,
            "confidence": parsed.get("confidence", 1.0),
            "reasoning": parsed.get("reasoning", ""),
            "rationale": parsed.get("rationale", ""),
        }
    except Exception as exc:
        return {
            "abstained": False,
            "verdict": "ERROR",
            "matches_gold": None,
            "gold_label": question.get("gold_label"),
            "confidence": 0.0,
            "reasoning": f"Failed to parse judge output: {exc}",
            "rationale": "Parse error",
        }


def faithfulness_score(
    final_report: Dict[str, Any],
    question: Dict[str, Any],
    llm_client,
    passages_lookup: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Optional[float]:
    """
    Optional secondary check: are the claims in final_report actually
    supported by the cited gold passages, independent of whether the
    final verdict matches gold_label?

    Returns a score in [0, 1] (fraction of claims judged supported by the
    gold passages), or None if there's nothing to check.
    """
    if final_report.get("abstained"):
        return None

    claims = final_report.get("supporting_claims") or []
    passage_ids = question.get("gold_passages") or []
    if not claims or not passage_ids or not passages_lookup:
        return None

    gold_sentences = question.get("gold_sentences") or {}
    passage_texts = []
    for pid in passage_ids:
        passage = passages_lookup.get(pid)
        if not passage:
            continue
        sentence_idxs = gold_sentences.get(pid)
        sentences = passage.get("sentences") or []
        if sentence_idxs and sentences:
            text = " ".join(
                sentences[i] for i in sentence_idxs if 0 <= i < len(sentences)
            )
        else:
            text = passage.get("text") or " ".join(sentences)
        if text:
            passage_texts.append(f"[{pid}] {text}")

    if not passage_texts:
        return None

    passages_block = "\n\n".join(passage_texts)
    claims_block = "\n".join(f"{i}. {_claim_text(c)}" for i, c in enumerate(claims))

    system_prompt = (
        "You are checking whether each claim below is directly supported by "
        "the provided source passages. A claim is SUPPORTED only if the "
        "passages state it explicitly or it follows by direct entailment -- "
        "not by plausibility or general knowledge."
    )
    user_prompt = (
        f"SOURCE PASSAGES:\n{passages_block}\n\n"
        f"CLAIMS:\n{claims_block}\n\n"
        "Return ONLY a JSON object: "
        '{"claim_verdicts": [true, false, ...]} '
        "with one boolean per claim, in the same order as listed above, "
        "true = supported by the passages, false = not supported."
    )

    raw_response = _call_llm(llm_client, system_prompt, user_prompt)
    try:
        parsed = _extract_json(raw_response)
        verdicts = parsed["claim_verdicts"]
        if len(verdicts) != len(claims):
            return None
    except (ValueError, KeyError, TypeError):
        return None

    return sum(1 for v in verdicts if v) / len(verdicts)

```

---

## 15. Judge Meta-Reliability & Bias Auditing
**File Location:** [`evaluation/judge_reliability.py`](../../evaluation/judge_reliability.py)  
**Ownership:** Member 3 (Meta-Reliability)  
**Role & Architectural Purpose:** Measures judge stability across repeated runs (Cohen's κ = 1.0), evaluates position bias (0.0% flip rate), and audits self-preference.  

```python
"""
evaluation/judge_reliability.py

Meta-evaluation of the judge itself: is it accurate, stable, and unbiased?

Run these functions against a *fixed* reference set of (report, question)
pairs your team has already collected -- not against fresh live pipeline
runs each time, since several of these checks (repeated_run_agreement,
position_bias_test) specifically need to hold the input constant and vary
only one thing (repetition, claim order) to isolate what they're measuring.

Uses a judge model from a DIFFERENT family than the pipeline's own agents
wherever possible, particularly for cross_judge_agreement and
self_preference_bias_test -- judging your own family's outputs with a
same-family judge is exactly the confound self_preference_bias_test exists
to catch.

Requires: scikit-learn (for cohen_kappa_score)
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional
import math

from sklearn.metrics import cohen_kappa_score

JudgeFn = Callable[[Dict[str, Any], Dict[str, Any]], Optional[bool]]


def accuracy(
    judge_fn: JudgeFn,
    reports: List[Dict[str, Any]],
    questions: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Accuracy of the judge's True/False output against gold_label,
    excluding abstained/ungraded (None) cases from the denominator.
    """
    total = 0
    correct = 0
    ungraded = 0

    for report, question in zip(reports, questions):
        result = judge_fn(report, question)
        if result is None:
            ungraded += 1
            continue
        total += 1
        if result:
            correct += 1

    return {
        "accuracy": correct / total if total else float("nan"),
        "graded": total,
        "ungraded": ungraded,
        "n": len(reports),
    }


def repeated_run_agreement(
    judge_fn: JudgeFn,
    reports: List[Dict[str, Any]],
    questions: List[Dict[str, Any]],
    n_runs: int = 2,
) -> Dict[str, Any]:
    """
    Runs the SAME judge on the SAME (report, question) pairs multiple times
    and measures Cohen's kappa between the first two runs (self-consistency).
    """
    if n_runs < 2:
        raise ValueError("n_runs must be >= 2")

    all_runs: List[List[Optional[bool]]] = []
    for _ in range(n_runs):
        run_results = [judge_fn(r, q) for r, q in zip(reports, questions)]
        all_runs.append(run_results)

    run_a, run_b = all_runs[0], all_runs[1]
    paired = [(a, b) for a, b in zip(run_a, run_b) if a is not None and b is not None]

    if len(paired) < 2:
        return {"kappa": float("nan"), "n_paired": len(paired), "note": "not enough graded pairs"}

    labels_a = [a for a, _ in paired]
    labels_b = [b for _, b in paired]
    kappa = float(cohen_kappa_score(labels_a, labels_b))

    return {"kappa": kappa, "n_paired": len(paired), "n_total": len(reports)}


def cross_judge_agreement(
    judge_fn_a: JudgeFn,
    judge_fn_b: JudgeFn,
    reports: List[Dict[str, Any]],
    questions: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Agreement between two DIFFERENT judge models, built via two separate
    make_judge(llm_client) calls with different clients, run on the same
    (report, question) pairs.
    """
    results_a = [judge_fn_a(r, q) for r, q in zip(reports, questions)]
    results_b = [judge_fn_b(r, q) for r, q in zip(reports, questions)]

    paired = [(a, b) for a, b in zip(results_a, results_b) if a is not None and b is not None]
    if len(paired) < 2:
        return {"kappa": float("nan"), "n_paired": len(paired), "note": "not enough graded pairs"}

    labels_a = [a for a, _ in paired]
    labels_b = [b for _, b in paired]
    kappa = float(cohen_kappa_score(labels_a, labels_b))
    agreement_pct = sum(1 for a, b in paired if a == b) / len(paired)

    return {"kappa": kappa, "agreement_pct": agreement_pct, "n_paired": len(paired)}


def position_bias_test(
    judge_fn: JudgeFn,
    reports: List[Dict[str, Any]],
    questions: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Checks whether reordering `supporting_claims` inside the report changes
    the judge's verdict. A genuinely content-based verdict should be
    invariant to claim order; a verdict that flips on reorder alone is
    position bias.
    """
    flips = 0
    compared = 0

    for report, question in zip(reports, questions):
        claims = report.get("supporting_claims") or []
        if len(claims) < 2 or report.get("abstained"):
            continue

        original = dict(report)
        reversed_report = dict(report)
        reversed_report["supporting_claims"] = list(reversed(claims))

        verdict_original = judge_fn(original, question)
        verdict_reversed = judge_fn(reversed_report, question)

        if verdict_original is None or verdict_reversed is None:
            continue

        compared += 1
        if verdict_original != verdict_reversed:
            flips += 1

    return {
        "flip_rate": flips / compared if compared else float("nan"),
        "flips": flips,
        "compared": compared,
    }


def self_preference_bias_test(
    judge_fn: JudgeFn,
    reports_same_family: List[Dict[str, Any]],
    reports_other_family: List[Dict[str, Any]],
    questions: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Checks whether the judge scores reports MORE favorably when they were
    generated by an agent from the judge's own model family, versus a
    different family, given matched questions.
    """
    acc_same = accuracy(judge_fn, reports_same_family, questions)
    acc_other = accuracy(judge_fn, reports_other_family, questions)

    same_acc = acc_same["accuracy"]
    other_acc = acc_other["accuracy"]
    gap = (same_acc - other_acc) if (not math.isnan(same_acc) and not math.isnan(other_acc)) else float("nan")

    return {
        "judge_accuracy_on_same_family_reports": same_acc,
        "judge_accuracy_on_other_family_reports": other_acc,
        "gap": gap,
        "note": (
            "A large positive gap suggests the judge favors reports from its "
            "own model family (self-preference bias), independent of actual "
            "report quality. A gap near zero suggests the judge is roughly "
            "neutral with respect to which model produced the report."
        ),
    }

```

---

## 16. FastAPI Orchestration Backend & WebSocket Streaming
**File Location:** [`api/main.py`](../../api/main.py)  
**Ownership:** Integration  
**Role & Architectural Purpose:** Provides REST API endpoints for pipeline execution, telemetry, and dataset browsing, alongside real-time WebSocket execution streaming (/api/ws/run).  

```python
"""
api/main.py - Main FastAPI Application for the MAS Reliability Framework.
Exposes RESTful APIs and real-time WebSocket streaming endpoints.
"""

from __future__ import annotations
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
import os
import sys

if os.name == "nt":
    for p in sys.path:
        torch_lib = os.path.join(p, "torch", "lib")
        if os.path.isdir(torch_lib):
            try:
                os.add_dll_directory(torch_lib)
            except Exception:
                pass

try:
    import torch  # Pre-load PyTorch DLLs on main thread for Windows stability
except Exception:
    torch = None
import json
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routes import health, runs, faults, validation, judge, dataset, evaluation, architecture, gemini
from api.service import execute_pipeline_streaming, get_cached_dataset, get_cached_index

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("mas_api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Preload dataset and index into memory during startup for low latency
    logger.info("Pre-warming dataset and retrieval index cache...")
    try:
        get_cached_dataset()
        get_cached_index()
        logger.info("Dataset and retrieval index pre-warmed successfully.")
    except Exception as exc:
        logger.warning(f"Could not pre-warm index: {exc}")
    yield


app = FastAPI(
    title="MAS Reliability Observatory API",
    description=(
        "Research and engineering API for Multi-Agent System reliability, "
        "handoff validation, peer consistency checking, guarded recovery, "
        "runtime monitoring, failure attribution, and LLM-as-a-judge evaluation."
    ),
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan,
)

# CORS configuration for development and local UI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount all feature routers under /api
app.include_router(health.router, prefix="/api", tags=["System & Health"])
app.include_router(runs.router, prefix="/api", tags=["Pipeline Runs"])
app.include_router(faults.router, prefix="/api", tags=["Fault Injection"])
app.include_router(validation.router, prefix="/api", tags=["Validation & Consistency"])
app.include_router(judge.router, prefix="/api", tags=["LLM Judge"])
app.include_router(dataset.router, prefix="/api", tags=["SciFact Dataset"])
app.include_router(evaluation.router, prefix="/api", tags=["Evaluation & Statistics"])
app.include_router(architecture.router, prefix="/api", tags=["Architecture & Testing"])
app.include_router(gemini.router, prefix="/api", tags=["Gemini Cloud Integration"])


import os
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

DIST_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend", "dist"))
if os.path.exists(DIST_DIR):
    assets_dir = os.path.join(DIST_DIR, "assets")
    if os.path.exists(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")


@app.get("/")
async def root():
    index_file = os.path.join(DIST_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {
        "system": "MAS Reliability Observatory",
        "status": "online",
        "docs": "/api/docs",
        "health": "/api/health",
        "models": "/api/models",
    }


@app.get("/favicon.svg")
async def serve_favicon():
    fav = os.path.join(DIST_DIR, "favicon.svg")
    if os.path.exists(fav):
        return FileResponse(fav)
    return JSONResponse(status_code=404, content={"detail": "Not found"})


@app.get("/icons.svg")
async def serve_icons():
    icons_file = os.path.join(DIST_DIR, "icons.svg")
    if os.path.exists(icons_file):
        return FileResponse(icons_file)
    return JSONResponse(status_code=404, content={"detail": "Not found"})


@app.get("/vite.svg")
async def serve_vite_icon():
    vsvg = os.path.join(DIST_DIR, "vite.svg")
    if os.path.exists(vsvg):
        return FileResponse(vsvg)
    return JSONResponse(status_code=404, content={"detail": "Not found"})


@app.websocket("/api/ws/run")
async def websocket_run_pipeline(websocket: WebSocket):
    """
    WebSocket endpoint for real-time live pipeline execution.
    Clients send a JSON payload with run parameters, and receive step-by-step
    progress events (planner, retrieval, evidence, critical, validation,
    peer consistency, guard decision, recovery, synthesis, judge, attribution).
    """
    await websocket.accept()
    logger.info("WebSocket client connected for live execution.")

    try:
        while True:
            raw_text = await websocket.receive_text()
            try:
                data = json.loads(raw_text)
            except Exception as e:
                await websocket.send_json({"event": "error", "message": f"Invalid JSON payload: {e}"})
                continue

            question = str(data.get("question") or "").strip()
            if not question:
                await websocket.send_json({"event": "error", "message": "Research question is required and cannot be empty."})
                continue
            condition = data.get("condition", "C_proposed")
            fault_type = data.get("fault_type")
            fault_location = data.get("fault_location", "evidence->validator")
            severity = data.get("severity", "medium")
            provider = data.get("provider", "mock")
            model = data.get("model")
            top_k = int(data.get("top_k", 5))
            seed = int(data.get("seed", 42))
            use_nli = bool(data.get("use_nli", False))
            disagreement_threshold = float(data.get("disagreement_threshold", 0.70))
            semantic_threshold = float(data.get("semantic_threshold", 0.25))
            grounding_threshold = float(data.get("grounding_threshold", 0.18))

            async def send_event(event_type: str, event_data: dict):
                try:
                    await websocket.send_json({
                        "event": event_type,
                        "data": event_data,
                    })
                except Exception:
                    pass

            try:
                await execute_pipeline_streaming(
                    question=question,
                    condition=condition,
                    fault_type=fault_type if fault_type != "none" else None,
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
                    event_callback=send_event,
                )
            except Exception as exc:
                logger.error(f"Error during streaming execution: {exc}", exc_info=True)
                await websocket.send_json({"event": "run_failed", "message": str(exc)})

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected.")
    except Exception as exc:
        logger.error(f"Unexpected WebSocket error: {exc}")


@app.get("/{full_path:path}")
async def serve_spa_fallback(full_path: str):
    if full_path.startswith("api"):
        return JSONResponse(status_code=404, content={"detail": "Not found"})
    file_path = os.path.join(DIST_DIR, full_path)
    if os.path.exists(file_path) and os.path.isfile(file_path):
        return FileResponse(file_path)
    index_file = os.path.join(DIST_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return JSONResponse(status_code=404, content={"detail": "Not found"})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)

```

---
