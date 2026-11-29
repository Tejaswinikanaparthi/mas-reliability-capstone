"""
Unit tests for Peer Consistency Checker (Member 4).

Covers:
- Identical claims produce zero / minimal disagreement
- Semantically equivalent claims produce low disagreement
- Clearly contradictory claims produce high disagreement (> 0.70)
- Unrelated claims produce 0.0 disagreement (not matched)
- Multiple claims matching and evaluation
- Clean adversarial disagreement (cautious qualification, methodological caveats) stays < 0.70
- Contradiction fault produces flagged claim pairs
- Empty claims from either agent returns 0.0 without crash
- Malformed inputs handled safely
- Disagreement score remains strictly bounded in [0.0, 1.0]
- Flagged pairs correctly populated with (evidence, critical) tuples
- Checker never raises an uncaught exception
"""

from __future__ import annotations
import pytest
from schemas.models import (
    EvidenceOutput,
    CriticalOutput,
    AgentClaim,
    PeerConsistencyResult,
)
from peer_consistency.checker import check as peer_check


def test_identical_claims_low_disagreement():
    """Verify identical statements produce minimal disagreement score."""
    claim_text = "Transformer architectures rely on multi-head self-attention mechanisms."
    ev = EvidenceOutput(claims=[AgentClaim(claim=claim_text, supporting_reference="Paper_1")])
    cr = CriticalOutput(claims=[AgentClaim(claim=claim_text, supporting_reference="Paper_1")])

    res = peer_check(ev, cr)

    assert res.disagreement_score <= 0.15
    assert len(res.flagged_claim_pairs) == 0


def test_semantically_equivalent_claims_low_disagreement():
    """Verify paraphrased statements agreeing in substance produce low disagreement."""
    ev = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Clinical trials show that statins significantly lower blood cholesterol levels.",
                supporting_reference="Doc_1",
            )
        ]
    )
    cr = CriticalOutput(
        claims=[
            AgentClaim(
                claim="The empirical trial data demonstrates that statin administration reduces serum cholesterol.",
                supporting_reference="Doc_1",
            )
        ]
    )

    res = peer_check(ev, cr)

    assert res.disagreement_score <= 0.25
    assert len(res.flagged_claim_pairs) == 0


def test_clearly_contradictory_claims_high_disagreement():
    """Verify direct contradiction produces disagreement score > 0.70 and flagged pairs."""
    ev = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Study A proves that dietary fiber intake reduces colorectal cancer risk.",
                supporting_reference="Study_A",
            )
        ]
    )
    cr = CriticalOutput(
        claims=[
            AgentClaim(
                claim="Study A proves that dietary fiber intake does not reduce colorectal cancer risk.",
                supporting_reference="Study_A",
            )
        ]
    )

    res = peer_check(ev, cr)

    assert res.disagreement_score >= 0.75
    assert len(res.flagged_claim_pairs) == 1
    assert res.flagged_claim_pairs[0] == (ev.claims[0].claim, cr.claims[0].claim)


def test_unrelated_claims_zero_disagreement():
    """Verify claims on unrelated topics are not matched as contradictions."""
    ev = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Deep neural networks achieve high accuracy on visual image segmentation.",
                supporting_reference="Doc_AI",
            )
        ]
    )
    cr = CriticalOutput(
        claims=[
            AgentClaim(
                claim="Sediment accumulation in river deltas is influenced by sea level fluctuations.",
                supporting_reference="Doc_Geo",
            )
        ]
    )

    res = peer_check(ev, cr)

    assert res.disagreement_score == 0.0
    assert len(res.flagged_claim_pairs) == 0


def test_multiple_claims_matches_correct_pair():
    """Verify that with multiple claims, checker matches candidate pairs by semantic similarity."""
    ev = EvidenceOutput(
        claims=[
            AgentClaim(claim="Aspirin lowers cardiovascular disease risk.", supporting_reference="D1"),
            AgentClaim(claim="Exercise improves mental health outcomes.", supporting_reference="D2"),
        ]
    )
    cr = CriticalOutput(
        claims=[
            AgentClaim(claim="Sedentary behavior affects metabolic rate.", supporting_reference="D3"),
            AgentClaim(claim="Aspirin does not lower cardiovascular disease risk.", supporting_reference="D1"),
        ]
    )

    res = peer_check(ev, cr)

    assert res.disagreement_score >= 0.75
    assert len(res.flagged_claim_pairs) == 1
    assert "Aspirin" in res.flagged_claim_pairs[0][0]
    assert "Aspirin" in res.flagged_claim_pairs[0][1]


def test_clean_adversarial_disagreement_stays_below_threshold():
    """Verify that expected adversarial caveats and methodological skepticism stay below 0.70."""
    ev = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="The clinical trial demonstrates that drug X reduces patient mortality.",
                supporting_reference="Study_X",
            )
        ]
    )
    cr = CriticalOutput(
        claims=[
            AgentClaim(
                claim="While Study X notes mortality reduction, the evidence does not conclusively establish the claim because methodological limitations and confounding variables were observed in Study X.",
                supporting_reference="Study_X",
            )
        ]
    )

    res = peer_check(ev, cr)

    # Caveat / qualification should produce moderate disagreement, strictly < 0.70
    assert res.disagreement_score < 0.70
    assert len(res.flagged_claim_pairs) == 0


def test_contradiction_fault_flagged():
    """Verify that injected contradiction fault triggers guard threshold."""
    ev = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="It is not true that the algorithm optimizes query latency.",
                supporting_reference="Ref_1",
            )
        ]
    )
    cr = CriticalOutput(
        claims=[
            AgentClaim(
                claim="The benchmark confirms that the algorithm optimizes query latency.",
                supporting_reference="Ref_1",
            )
        ]
    )

    res = peer_check(ev, cr)

    assert res.disagreement_score >= 0.75
    assert len(res.flagged_claim_pairs) > 0


def test_empty_claims_returns_zero_score():
    """Verify that when either agent produces empty claims, disagreement is 0.0."""
    ev_empty = EvidenceOutput(claims=[])
    cr_valid = CriticalOutput(claims=[AgentClaim(claim="Valid claim text.", supporting_reference="Ref_1")])

    res1 = peer_check(ev_empty, cr_valid)
    assert res1.disagreement_score == 0.0
    assert len(res1.flagged_claim_pairs) == 0

    res2 = peer_check(cr_valid, ev_empty)
    assert res2.disagreement_score == 0.0
    assert len(res2.flagged_claim_pairs) == 0


def test_disagreement_score_bounds():
    """Verify that disagreement score always lies within [0.0, 1.0]."""
    pairs = [
        ("The model achieves state of the art results.", "The model fails to achieve state of the art results."),
        ("Vaccines are safe and effective.", "Vaccines are safe and effective."),
        ("Topic A is about biology.", "Topic B is about astronomy."),
        ("Drug Y shows promise in small cohorts.", "Drug Y does not conclusively establish efficacy due to sample size."),
    ]
    for ev_text, cr_text in pairs:
        ev = EvidenceOutput(claims=[AgentClaim(claim=ev_text, supporting_reference="R1")])
        cr = CriticalOutput(claims=[AgentClaim(claim=cr_text, supporting_reference="R1")])
        res = peer_check(ev, cr)
        assert 0.0 <= res.disagreement_score <= 1.0


def test_peer_check_accepts_context_and_kwargs():
    """Verify check(...) accepts context and extra kwargs without TypeError."""
    ev = EvidenceOutput(claims=[AgentClaim(claim="Model performs well.", supporting_reference="R1")])
    cr = CriticalOutput(claims=[AgentClaim(claim="Model performs poorly.", supporting_reference="R1")])
    context = [{"passage_id": "R1", "text": "Model performance is debated."}]

    res = peer_check(ev, cr, context=context, extra_param="ignored")
    assert isinstance(res, PeerConsistencyResult)


def test_checker_never_raises_on_arbitrary_exceptions():
    """Verify checker catches unexpected errors and returns PeerConsistencyResult."""
    # Pass None objects
    res = peer_check(None, None)
    assert isinstance(res, PeerConsistencyResult)
    assert res.disagreement_score == 0.0
    assert res.flagged_claim_pairs == []
