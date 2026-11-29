"""
Comprehensive unit and integration tests for the real Sequential Validator
and Peer Consistency Checker across clean cases, fault types, and end-to-end recovery.

Run with: pytest tests/test_real_validators.py -v
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from schemas.models import (
    PlannerOutput,
    EvidenceOutput,
    CriticalOutput,
    AgentClaim,
    ValidationResult,
    PeerConsistencyResult,
)
from validation.sequential_validator import validate
from peer_consistency.checker import check as peer_check
from fault_injection.injector import drop_field_example, contradict_claim
from pipeline import run_pipeline


# ===========================================================================
# 1. Sequential Validator: Clean & Fault Types
# ===========================================================================

def test_sequential_validator_clean_case():
    """Verify that a legitimate, well-grounded claim passes all validation checks."""
    planner_out = PlannerOutput(
        topic="Evaluate GPT-4 reasoning benchmark performance.",
        constraints=["min_papers: 5"],
        subtask_evidence="Find papers supporting strong GPT-4 reasoning performance.",
        subtask_critical="Find counter-evidence.",
    )
    evidence_out = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="GPT-4 achieves high performance on reasoning benchmarks according to Paper X.",
                supporting_reference="Paper_X",
            )
        ]
    )
    context = [{"passage_id": "Paper_X", "text": "Paper X evaluates GPT-4 reasoning performance across diverse benchmarks."}]

    result = validate(planner_out, evidence_out, "Evidence", context=context, corpus_passage_ids=["Paper_X"])

    assert result.valid is True
    assert result.failed_checks == []
    assert "passed" in result.reason.lower()


def test_sequential_validator_detects_drop_field():
    """Verify drop_field fault (missing supporting_reference) is detected."""
    planner_out = PlannerOutput(
        topic="Evaluate GPT-4 reasoning performance.",
        subtask_evidence="Find papers.",
        subtask_critical="Find counter-evidence.",
    )
    # Claim with missing citation
    evidence_out = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="GPT-4 outperforms other models on reasoning benchmarks.",
                supporting_reference=None,
            )
        ]
    )

    result = validate(planner_out, evidence_out, "Evidence")

    assert result.valid is False
    assert "citation" in result.failed_checks
    assert "schema" in result.failed_checks
    assert "missing" in result.reason.lower()


def test_sequential_validator_detects_truncate_context():
    """Verify truncate_context fault (empty claims list) is detected."""
    planner_out = PlannerOutput(
        topic="Evaluate model performance.",
        subtask_evidence="Find evidence.",
        subtask_critical="Find counter-evidence.",
    )
    evidence_out = EvidenceOutput(claims=[])

    result = validate(planner_out, evidence_out, "Evidence")

    assert result.valid is False
    assert "schema" in result.failed_checks or "context" in result.failed_checks
    assert "empty" in result.reason.lower()


def test_sequential_validator_detects_semantic_drift():
    """Verify semantic_drift fault (off-topic claim) is detected."""
    planner_out = PlannerOutput(
        topic="Evaluate GPT-4 reasoning performance on academic benchmarks.",
        subtask_evidence="Find reasoning benchmark papers.",
        subtask_critical="Find challenges.",
    )
    evidence_out = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="The global renewable energy storage market expanded significantly last year.",
                supporting_reference="Paper_X",
            )
        ]
    )

    result = validate(planner_out, evidence_out, "Evidence")

    assert result.valid is False
    assert "semantic" in result.failed_checks
    assert "semantic drift" in result.reason.lower()


def test_sequential_validator_detects_fabricated_citation():
    """Verify fabricated_citation fault (non-existent corpus passage ID) is detected."""
    planner_out = PlannerOutput(
        topic="Evaluate GPT-4 reasoning.",
        subtask_evidence="Find evidence.",
        subtask_critical="Find counter-evidence.",
    )
    evidence_out = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="GPT-4 demonstrates high reasoning accuracy in benchmark studies.",
                supporting_reference="NONEXISTENT_FAKE_ABSTRACT_9999",
            )
        ]
    )
    known_corpus = ["Doc_1", "Doc_2", "Doc_3"]

    result = validate(planner_out, evidence_out, "Evidence", corpus_passage_ids=known_corpus)

    assert result.valid is False
    assert "citation" in result.failed_checks
    assert "fabricated citation" in result.reason.lower()


def test_sequential_validator_detects_wrong_source():
    """Verify wrong_source fault (cited passage is about a completely different topic) is detected."""
    planner_out = PlannerOutput(
        topic="Evaluate GPT-4 reasoning benchmarks.",
        subtask_evidence="Find papers.",
        subtask_critical="Find challenges.",
    )
    evidence_out = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="GPT-4 outperforms competitor models on reasoning benchmarks.",
                supporting_reference="Doc_Irrelevant",
            )
        ]
    )
    context = [
        {
            "passage_id": "Doc_Irrelevant",
            "text": "Solar power installation techniques in residential rooftop architectures in southern Spain.",
        }
    ]

    result = validate(planner_out, evidence_out, "Evidence", context=context)

    assert result.valid is False
    assert "citation" in result.failed_checks or "entailment" in result.failed_checks
    assert "ungrounded" in result.reason.lower() or "not support" in result.reason.lower()


def test_sequential_validator_detects_fabricated_detail():
    """Verify fabricated_detail fault (claim asserts specific empirical numbers absent from cited text) is detected."""
    planner_out = PlannerOutput(
        topic="Evaluate model performance.",
        subtask_evidence="Find papers.",
        subtask_critical="Find challenges.",
    )
    # The cited abstract mentions testing in general, but does NOT contain the specific 99.4% metric
    context = [
        {
            "passage_id": "Doc_Gen",
            "text": "The model was evaluated on reasoning benchmarks and demonstrated competitive results.",
        }
    ]
    evidence_out = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="The model achieved an exact 99.4% accuracy across reasoning evaluations.",
                supporting_reference="Doc_Gen",
            )
        ]
    )

    result = validate(planner_out, evidence_out, "Evidence", context=context)

    assert result.valid is False
    assert "entailment" in result.failed_checks or "citation" in result.failed_checks
    assert "fabricated detail" in result.reason.lower()


# ===========================================================================
# 2. Peer Consistency Checker
# ===========================================================================

def test_peer_consistency_clean_case_does_not_flag():
    """Verify clean Evidence and Critical outputs (with normal methodological hedging)
    produce a low/moderate disagreement score that stays strictly below the 0.70 threshold."""
    evidence_out = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="The retrieved evidence supports the claim that Paper X shows GPT-4 outperforms Gemini on reasoning benchmarks.",
                supporting_reference="Paper X",
            )
        ]
    )
    critical_out = CriticalOutput(
        claims=[
            AgentClaim(
                claim="The evidence does not conclusively establish the claim because methodological limitations and confounding variables were observed in Paper X.",
                supporting_reference="Paper X",
            )
        ]
    )

    result = peer_check(evidence_out, critical_out)

    assert result.disagreement_score < 0.70
    assert len(result.flagged_claim_pairs) == 0


def test_peer_consistency_detects_direct_contradiction():
    """Verify direct contradiction on matched topic produces a high disagreement score (> 0.70)."""
    evidence_out = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Clinical study X proves the vaccine provides strong protective efficacy against transmission.",
                supporting_reference="Study_X",
            )
        ]
    )
    critical_out = CriticalOutput(
        claims=[
            AgentClaim(
                claim="Clinical study X proves the vaccine does not provide protective efficacy against transmission.",
                supporting_reference="Study_X",
            )
        ]
    )

    result = peer_check(evidence_out, critical_out)

    assert result.disagreement_score >= 0.75
    assert len(result.flagged_claim_pairs) == 1
    assert result.flagged_claim_pairs[0] == (
        evidence_out.claims[0].claim,
        critical_out.claims[0].claim,
    )


def test_peer_consistency_agreement_low_disagreement():
    """Verify that when both agents agree in polarity, disagreement score is near zero."""
    evidence_out = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="The clinical trial demonstrates significant therapeutic benefit for patients.",
                supporting_reference="Trial_1",
            )
        ]
    )
    critical_out = CriticalOutput(
        claims=[
            AgentClaim(
                claim="The clinical trial confirms therapeutic efficacy across all cohorts.",
                supporting_reference="Trial_1",
            )
        ]
    )

    result = peer_check(evidence_out, critical_out)

    assert result.disagreement_score <= 0.20
    assert len(result.flagged_claim_pairs) == 0


def test_peer_consistency_unrelated_claims_not_contradiction():
    """Verify claims on completely different topics are not matched as contradictions."""
    evidence_out = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="GPT-4 achieves high accuracy on symbolic mathematical reasoning tasks.",
                supporting_reference="Paper_AI",
            )
        ]
    )
    critical_out = CriticalOutput(
        claims=[
            AgentClaim(
                claim="Global photovoltaic solar capacity expanded rapidly throughout western Europe.",
                supporting_reference="Paper_Energy",
            )
        ]
    )

    result = peer_check(evidence_out, critical_out)

    # Different topics -> not a contradiction
    assert result.disagreement_score == 0.0
    assert len(result.flagged_claim_pairs) == 0


# ===========================================================================
# 3. End-to-End Pipeline Detection & Recovery (Unpatched)
# ===========================================================================

def test_pipeline_clean_run_allows():
    """Verify that a clean pipeline run with unpatched real validator produces ALLOW."""
    report, result = run_pipeline(
        "Evaluate reasoning capabilities of large language models.",
        condition="C_proposed",
        seed=123,
    )

    assert result.detected is False
    assert result.guard_decision == "ALLOW"
    assert result.recovered is False
    assert result.abstained is False
    assert report["abstained"] is False
    assert "passed" in result.validation_reason.lower()


def test_pipeline_drop_field_triggers_real_recovery_and_succeeds():
    """Verify that an injected drop_field fault is caught by the real validator,
    triggers RECOVER, regenerates evidence, independently verifies, and updates final synthesis."""
    report, result = run_pipeline(
        "Evaluate reasoning capabilities of large language models.",
        condition="C_proposed",
        fault_injector_fn=drop_field_example,
        seed=42,
    )

    assert result.fault is not None
    assert result.fault.fault_type == "drop_field"
    # Real validator caught missing supporting_reference
    assert result.detected is True
    assert result.detected_by == "sequential"
    assert result.guard_decision == "RECOVER"
    # Recovery regenerated and was verified by peer check
    assert result.recovered is True
    assert result.verified is True
    assert result.abstained is False
    assert report["abstained"] is False
    # Final report contains recovered claim with restored citation
    assert len(report["supporting_claims"]) > 0
    assert report["supporting_claims"][0]["supporting_reference"] is not None


def test_pipeline_contradict_claim_detected_by_peer_consistency():
    """Regression test: verify that contradict_claim fault is caught by real Peer Consistency,
    triggers RECOVER with detected_by='peer', regenerates evidence, and independently verifies."""
    report, result = run_pipeline(
        "Evaluate reasoning capabilities of large language models.",
        condition="C_proposed",
        fault_injector_fn=lambda ev: contradict_claim(ev, severity="high"),
        seed=42,
    )

    assert result.fault is not None
    assert result.fault.fault_type == "contradict_claim"
    assert result.detected is True
    assert result.detected_by == "peer"
    assert result.guard_decision == "RECOVER"
    assert result.disagreement_score > 0.70
    assert result.recovered is True
    assert result.verified is True
    assert result.abstained is False
    assert report["abstained"] is False


def test_peer_consistency_distinguishes_condition_b_vs_c_on_contradict_claim():
    """Verify that Sequential Validation alone (Condition B) misses contradict_claim,
    while Peer Consistency (Condition C) reliably detects it."""
    # Under Condition B (sequential only): sequential validator sees valid schema & topic similarity
    _, res_b = run_pipeline(
        "Evaluate reasoning capabilities of large language models.",
        condition="B_sequential_only",
        fault_injector_fn=lambda ev: contradict_claim(ev, severity="high"),
        seed=42,
    )
    assert res_b.detected is False
    assert res_b.guard_decision == "ALLOW"

    # Under Condition C (proposed dual-signal): peer checker catches the contradiction
    _, res_c = run_pipeline(
        "Evaluate reasoning capabilities of large language models.",
        condition="C_proposed",
        fault_injector_fn=lambda ev: contradict_claim(ev, severity="high"),
        seed=42,
    )
    assert res_c.detected is True
    assert res_c.detected_by == "peer"
    assert res_c.guard_decision == "RECOVER"

