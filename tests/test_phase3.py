"""
Tests for Phase 3:
1. Real retrieval and citation grounding.
2. Citation faults: wrong_source, fabricated_citation, fabricated_detail.
3. NLI cross-encoder entailment, contradiction, and neutral classification.
4. Peer consistency: agreement -> low, caveat -> moderate, contradiction -> high.
5. Peer consistency diagnostic reporting.
6. Condition D (D_peer_only) vs B (sequential only) vs C (proposed).
"""

from __future__ import annotations
import pytest
from schemas.models import (
    PlannerOutput,
    EvidenceOutput,
    CriticalOutput,
    AgentClaim,
    FaultRecord,
    ValidationResult,
    PeerConsistencyResult,
)
from validation.sequential_validator import validate
from validation.embedding_utils import (
    predict_nli,
    score_claim_contradiction,
    compute_similarity,
)
from peer_consistency.checker import check as peer_check
from pipeline import run_pipeline
from retrieval.retriever import Index, build_index, retrieve


# ---------------------------------------------------------------------------
# 1. Retrieval
# ---------------------------------------------------------------------------

def test_retriever_returns_relevant_passages():
    corpus = [
        {"passage_id": "P_ASTRO", "title": "Astronomy", "text": "Planets orbit stars in elliptical paths governed by gravity."},
        {"passage_id": "P_MED", "title": "Medicine", "text": "Aspirin reduces platelet aggregation and reduces cardiovascular mortality."},
        {"passage_id": "P_COMP", "title": "Computing", "text": "Transformer architectures rely on multi-head self-attention mechanisms."},
    ]
    index = build_index(corpus, cache_path=None)
    top = retrieve(index, "How do transformers implement attention?", k=2)

    assert len(top) == 2
    assert top[0]["passage_id"] == "P_COMP"
    assert top[0]["_score"] > top[1]["_score"]
    assert "_score" in top[0]


# ---------------------------------------------------------------------------
# 2. Citation Faults
# ---------------------------------------------------------------------------

def test_fabricated_citation_fails_validation():
    planner = PlannerOutput(
        topic="Evaluate cardiovascular outcomes.",
        subtask_evidence="Find evidence.",
        subtask_critical="Find caveats.",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Aspirin reduces cardiovascular mortality in clinical trials.",
                supporting_reference="NONEXISTENT_PASSAGE_9999",
            )
        ]
    )
    corpus_ids = ["P_ASTRO", "P_MED", "P_COMP"]
    res = validate(planner, evidence, "Evidence", corpus_passage_ids=corpus_ids)

    assert res.valid is False
    assert "citation" in res.failed_checks
    assert "fabricated citation" in res.reason.lower()


def test_wrong_source_citation_fails_validation():
    planner = PlannerOutput(
        topic="Evaluate cardiovascular treatments.",
        subtask_evidence="Find evidence.",
        subtask_critical="Find caveats.",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Aspirin reduces cardiovascular mortality in clinical trials.",
                supporting_reference="P_ASTRO",  # Citing astronomy paper for aspirin claim
            )
        ]
    )
    context = [
        {"passage_id": "P_ASTRO", "text": "Planets orbit stars in elliptical paths governed by gravity."},
        {"passage_id": "P_MED", "text": "Aspirin reduces platelet aggregation and reduces cardiovascular mortality."},
    ]
    res = validate(planner, evidence, "Evidence", context=context)

    assert res.valid is False
    assert "citation" in res.failed_checks or "entailment" in res.failed_checks
    assert "ungrounded" in res.reason.lower() or "not support" in res.reason.lower()


def test_fabricated_detail_fails_validation():
    planner = PlannerOutput(
        topic="Evaluate clinical trials.",
        subtask_evidence="Find evidence.",
        subtask_critical="Find caveats.",
    )
    context = [
        {"passage_id": "P_MED", "text": "Aspirin therapy reduced adverse vascular outcomes in tested cohorts."}
    ]
    # Claim fabricates a specific 73% and 10,000 participant count absent from the text
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Aspirin therapy reduced adverse vascular outcomes affecting approximately 73% of cases across 10,000 participants.",
                supporting_reference="P_MED",
            )
        ]
    )
    res = validate(planner, evidence, "Evidence", context=context)

    assert res.valid is False
    assert "citation" in res.failed_checks or "entailment" in res.failed_checks
    assert "fabricated detail" in res.reason.lower()


# ---------------------------------------------------------------------------
# 3. NLI Scorer
# ---------------------------------------------------------------------------

def test_nli_entailment_contradiction_and_neutral():
    # Contradiction
    p_contra = "The novel compound demonstrated complete inhibition of bacterial growth."
    h_contra = "The compound failed to inhibit bacterial growth."
    res_contra = predict_nli(p_contra, h_contra)
    assert res_contra["contradiction"] > 0.60
    assert res_contra["contradiction"] > res_contra["entailment"]

    # Entailment
    p_entail = "All patients in the active cohort exhibited significant biomarker suppression."
    h_entail = "Patients in the active cohort showed reduced biomarker levels."
    res_entail = predict_nli(p_entail, h_entail)
    assert res_entail["entailment"] > 0.60
    assert res_entail["entailment"] > res_entail["contradiction"]

    # Neutral
    p_neutral = "The clinical trial enrolled fifty participants aged twenty to forty."
    h_neutral = "The trial participants were recruited from Chicago hospitals."
    res_neutral = predict_nli(p_neutral, h_neutral)
    assert res_neutral["neutral"] > res_neutral["contradiction"]
    assert res_neutral["neutral"] > res_neutral["entailment"]


# ---------------------------------------------------------------------------
# 4. Peer Consistency Gradations (Agreement, Caveat, Contradiction)
# ---------------------------------------------------------------------------

def test_peer_consistency_gradations():
    # 1. High agreement -> disagreement <= 0.20
    ev_agree = EvidenceOutput(claims=[AgentClaim(claim="Model A outperforms Model B on reasoning benchmarks.", supporting_reference="Paper X")])
    cr_agree = CriticalOutput(claims=[AgentClaim(claim="Model A demonstrates superior accuracy over Model B across evaluations.", supporting_reference="Paper X")])
    res_agree = peer_check(ev_agree, cr_agree)
    assert res_agree.disagreement_score <= 0.20
    assert len(res_agree.flagged_claim_pairs) == 0

    # 2. Methodological caveat / qualification -> disagreement 0.25 to 0.45
    cr_caveat = CriticalOutput(claims=[AgentClaim(claim="While Model A outperforms Model B on reasoning benchmarks, methodological limitations and confounding variables were observed.", supporting_reference="Paper X")])
    res_caveat = peer_check(ev_agree, cr_caveat)
    assert 0.20 < res_caveat.disagreement_score <= 0.50
    assert len(res_caveat.flagged_claim_pairs) == 0

    # 3. Direct contradiction -> disagreement > 0.70
    cr_contra = CriticalOutput(claims=[AgentClaim(claim="Model A does not outperform Model B on reasoning benchmarks.", supporting_reference="Paper X")])
    res_contra = peer_check(ev_agree, cr_contra)
    assert res_contra.disagreement_score > 0.70
    assert len(res_contra.flagged_claim_pairs) == 1


# ---------------------------------------------------------------------------
# 5. Peer Consistency Diagnostics
# ---------------------------------------------------------------------------

def test_peer_consistency_diagnostics_logging():
    ev = EvidenceOutput(claims=[AgentClaim(claim="Aspirin reduces mortality.", supporting_reference="Paper X")])
    cr = CriticalOutput(claims=[AgentClaim(claim="Aspirin does not reduce mortality.", supporting_reference="Paper X")])

    res = peer_check(ev, cr, include_debug=True)

    assert res.debug_info is not None
    assert len(res.debug_info) == 1
    diag = res.debug_info[0]
    assert diag["evidence_claim"] == "Aspirin reduces mortality."
    assert diag["critical_claim"] == "Aspirin does not reduce mortality."
    assert diag["classification"] == "contradiction"
    assert "similarity" in diag
    assert "contradiction_score" in diag


# ---------------------------------------------------------------------------
# 6. Condition D (D_peer_only) Isolation
# ---------------------------------------------------------------------------

def test_condition_d_peer_only_isolates_peer_detection():
    # Peer check catches contradiction
    fault_record = FaultRecord(fault_type="contradict_claim", target_field="claim", severity="high")
    def contra_injector(ev):
        ev.claims[0].claim = "The retrieved evidence does not support the claim that Paper X shows GPT-4 outperforms Gemini."
        return ev, fault_record

    # In condition D (peer only), contradict_claim should be detected by peer
    _, res_d = run_pipeline("Evaluate GPT-4", condition="D_peer_only", fault_injector_fn=contra_injector, seed=42)
    assert res_d.detected is True
    assert res_d.detected_by == "peer"

    # In condition D, missing field (drop_field) should NOT be detected because sequential validation is off
    fault_drop = FaultRecord(fault_type="drop_field", target_field="supporting_reference", severity="medium")
    def drop_injector(ev):
        ev.claims[0].supporting_reference = None
        return ev, fault_drop

    _, res_d_drop = run_pipeline("Evaluate GPT-4", condition="D_peer_only", fault_injector_fn=drop_injector, seed=42)
    assert res_d_drop.detected is False
