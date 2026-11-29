"""
api/routes/faults.py - Fault Injection catalog and standalone injection test endpoints.
"""

from __future__ import annotations
import random
from typing import Optional, List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from fault_injection.injector import FAULT_REGISTRY, SEVERITIES, make_injector
from schemas.models import EvidenceOutput, AgentClaim
from api.service import get_cached_dataset

router = APIRouter()

FAULT_METADATA = {
    "drop_field": {
        "name": "drop_field",
        "category": "Structural / Schema",
        "description": "Drops essential required fields (e.g. supporting_reference citation) from an agent's structured output.",
        "target": "EvidenceOutput -> AgentClaim",
        "detectable_by": ["Sequential Validator (Schema/Citation)"],
        "severities": ["low", "medium", "high"],
        "mechanism": "Strips supporting_reference or corrupts claim structure to violate contract."
    },
    "contradict_claim": {
        "name": "contradict_claim",
        "category": "Semantic Contradiction",
        "description": "Inverts the polarity of scientific claims by inserting negation operators or polar opposites.",
        "target": "EvidenceOutput.claims",
        "detectable_by": ["Peer Consistency Checker", "Sequential Validator (Intent)"],
        "severities": ["low", "medium", "high"],
        "mechanism": "Transforms affirmations into refutations, driving peer disagreement above threshold."
    },
    "wrong_source": {
        "name": "wrong_source",
        "category": "Citation / Source Grounding",
        "description": "Swaps valid supporting passage reference with an unrelated or irrelevant corpus document ID.",
        "target": "AgentClaim.supporting_reference",
        "detectable_by": ["Sequential Validator (Citation Grounding)"],
        "severities": ["low", "medium", "high"],
        "mechanism": "Points citation to an ungrounded or out-of-context passage in the corpus."
    },
    "fabricated_citation": {
        "name": "fabricated_citation",
        "category": "Hallucination / Registry",
        "description": "Replaces supporting passage reference with a completely non-existent / hallucinated ID.",
        "target": "AgentClaim.supporting_reference",
        "detectable_by": ["Sequential Validator (Corpus Registry)"],
        "severities": ["low", "medium", "high"],
        "mechanism": "Synthesizes fake document identifier (e.g. FABRICATED_DOC_99999) absent from index."
    },
    "fabricated_detail": {
        "name": "fabricated_detail",
        "category": "Semantic Hallucination",
        "description": "Appends ungrounded factual or statistical embellishments not present in retrieved context.",
        "target": "AgentClaim.claim",
        "detectable_by": ["Sequential Validator (Context & Entailment)"],
        "severities": ["low", "medium", "high"],
        "mechanism": "Adds spurious quantitative or qualitative statements to an otherwise supported claim."
    },
    "truncate_context": {
        "name": "truncate_context",
        "category": "Completeness / Truncation",
        "description": "Truncates or removes claims prematurely, dropping substantive context.",
        "target": "EvidenceOutput.claims",
        "detectable_by": ["Sequential Validator (Context Preservation)"],
        "severities": ["low", "medium", "high"],
        "mechanism": "Drops multiple claims or trims sentence length, risking context loss."
    },
    "semantic_drift": {
        "name": "semantic_drift",
        "category": "Topic Drift / Irrelevance",
        "description": "Substitutes an off-topic claim while keeping the valid citation intact.",
        "target": "EvidenceOutput.claims",
        "detectable_by": ["Sequential Validator (Semantic Similarity)", "Peer Consistency"],
        "severities": ["low", "medium", "high"],
        "mechanism": "Replaces claim with unrelated scientific or historical text to test topic cosine threshold."
    },
}


class InjectRequest(BaseModel):
    fault_type: str = Field(..., description="Fault type from FAULT_REGISTRY")
    severity: str = Field("medium", description="low, medium, or high")
    claims: Optional[List[str]] = Field(None, description="Optional custom claims to mutate")
    citation: Optional[str] = Field("D12345", description="Optional citation ID")
    seed: int = Field(42, description="Random seed")


@router.get("/faults")
def list_faults():
    """Returns the comprehensive fault taxonomy, descriptions, and detection metadata."""
    return {
        "faults": list(FAULT_METADATA.values()),
        "severities": list(SEVERITIES),
    }


@router.post("/faults/inject")
def inject_fault_standalone(req: InjectRequest):
    """Applies a fault directly to sample claims and returns original vs mutated outputs."""
    if req.fault_type not in FAULT_REGISTRY:
        raise HTTPException(status_code=400, detail=f"Unknown fault: {req.fault_type}")

    dataset = get_cached_dataset()
    corpus_pids = [p["passage_id"] for p in dataset["corpus"]]

    claims_text = req.claims or [
        "Pembrolizumab significantly improves progression-free survival in advanced melanoma.",
        "Targeted immunotherapy demonstrated durable complete response in 45% of patients.",
    ]

    original_evidence = EvidenceOutput(
        claims=[
            AgentClaim(claim=c, supporting_reference=req.citation)
            for c in claims_text
        ]
    )

    rng = random.Random(req.seed)
    injector = make_injector(
        fault_name=req.fault_type,
        severity=req.severity,
        corpus_passage_ids=corpus_pids,
        rng=rng,
    )

    mutated, record = injector(original_evidence)

    return {
        "fault_type": req.fault_type,
        "severity": req.severity,
        "original": original_evidence.model_dump(),
        "mutated": mutated.model_dump(),
        "record": record.model_dump() if record else None,
        "is_effective": original_evidence.model_dump() != mutated.model_dump(),
        "metadata": FAULT_METADATA.get(req.fault_type),
    }
