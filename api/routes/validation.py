"""
api/routes/validation.py - Standalone Semantic Validation and Peer Consistency endpoints.
"""

from __future__ import annotations
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from schemas.models import PlannerOutput, EvidenceOutput, CriticalOutput, AgentClaim
from validation.sequential_validator import validate
from peer_consistency.checker import check as peer_check
from api.service import get_cached_dataset, get_cached_index
from retrieval.retriever import retrieve

router = APIRouter()


class ValidateRequest(BaseModel):
    topic: str = Field(..., description="Planner decomposed topic or research question")
    claims: List[Dict[str, Any]] = Field(..., description="List of dicts with 'claim' and 'supporting_reference'")
    constraints: List[str] = Field(default_factory=list)
    retrieve_passages: bool = Field(True, description="Whether to fetch context from index for grounding check")
    semantic_threshold: float = Field(0.25)
    grounding_threshold: float = Field(0.18)
    use_nli: bool = Field(False)


class PeerCheckRequest(BaseModel):
    evidence_claims: List[Dict[str, Any]] = Field(..., description="Evidence agent claims")
    critical_claims: List[Dict[str, Any]] = Field(..., description="Critical agent claims")
    disagreement_threshold: float = Field(0.70)
    use_nli: bool = Field(False)


@router.post("/validate")
def validate_claims(req: ValidateRequest):
    """Executes the Member 4 sequential validator across structural, context,
    intent, semantic drift, and citation grounding checks."""
    dataset = get_cached_dataset()
    index = get_cached_index()
    corpus_pids = [p["passage_id"] for p in dataset["corpus"]]
    corpus_passages = dataset["passages"]

    planner_out = PlannerOutput(
        topic=req.topic,
        constraints=req.constraints,
        subtask_evidence=f"Find evidence for: {req.topic}",
        subtask_critical=f"Find counter-evidence for: {req.topic}",
    )

    agent_claims = [
        AgentClaim(
            claim=c.get("claim", ""),
            supporting_reference=c.get("supporting_reference"),
        )
        for c in req.claims
    ]
    evidence_out = EvidenceOutput(claims=agent_claims)

    context = None
    if req.retrieve_passages:
        context = retrieve(index, req.topic, k=5)

    result = validate(
        planner_output=planner_out,
        agent_output=evidence_out,
        agent_name="Evidence",
        context=context,
        corpus_passage_ids=corpus_pids,
        corpus_passages=corpus_passages,
        semantic_threshold=req.semantic_threshold,
        grounding_threshold=req.grounding_threshold,
        use_nli=req.use_nli,
    )

    return {
        "valid": result.valid,
        "reason": result.reason,
        "failed_checks": result.failed_checks,
        "context_retrieved": [
            {"passage_id": p["passage_id"], "title": p.get("title"), "score": p.get("_score")}
            for p in (context or [])
        ],
        "claims_evaluated": [c.model_dump() for c in agent_claims],
    }


@router.post("/peer-check")
def peer_consistency_check(req: PeerCheckRequest):
    """Executes the Member 4 cross-agent peer consistency check comparing
    independent Evidence and Critical outputs."""
    evidence_out = EvidenceOutput(
        claims=[
            AgentClaim(
                claim=c.get("claim", ""),
                supporting_reference=c.get("supporting_reference"),
            )
            for c in req.evidence_claims
        ]
    )

    critical_out = CriticalOutput(
        claims=[
            AgentClaim(
                claim=c.get("claim", ""),
                supporting_reference=c.get("supporting_reference"),
            )
            for c in req.critical_claims
        ]
    )

    result = peer_check(
        evidence_output=evidence_out,
        critical_output=critical_out,
        disagreement_threshold=req.disagreement_threshold,
        use_nli=req.use_nli,
        include_debug=True,
    )

    return {
        "disagreement_score": float(result.disagreement_score),
        "is_flagged": result.disagreement_score > req.disagreement_threshold,
        "threshold": req.disagreement_threshold,
        "flagged_claim_pairs": result.flagged_claim_pairs,
        "debug_info": result.debug_info,
    }
