"""
Unit tests for Sequential Handoff Validator (Member 4).

Covers:
- Clean output passes all checks
- Empty claims list fails structural & context
- Empty claim text fails structural
- Missing citation in Evidence output fails citation & structural
- Constraint violations (min_claims, min_papers)
- Semantic drift against planner topic
- Unrelated claims detection
- Fabricated citation (unknown ID in corpus)
- Wrong source (irrelevant passage text)
- Supported citation passes grounding
- Unsupported citation / fabricated detail (invented metrics)
- Context unavailable behavior
- Malformed input (missing claims attribute, non-model objects)
- Robustness: validator never raises an uncaught exception
"""

from __future__ import annotations
import pytest
from schemas.models import (
    PlannerOutput,
    EvidenceOutput,
    CriticalOutput,
    AgentClaim,
    ValidationResult,
)
from validation.sequential_validator import validate


def test_clean_output_passes():
    """Verify well-formed, grounded output passes validation."""
    planner = PlannerOutput(
        topic="Evaluate GPT-4 reasoning capability",
        constraints=["min_papers: 1"],
        subtask_evidence="Find benchmark evidence for GPT-4",
        subtask_critical="Find caveats",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="GPT-4 achieves high performance on reasoning benchmarks according to Paper A.",
                supporting_reference="Doc_A",
            )
        ]
    )
    context = [{"passage_id": "Doc_A", "text": "Paper A evaluates GPT-4 on reasoning benchmarks and reports strong results."}]
    res = validate(planner, evidence, "Evidence", context=context, corpus_passage_ids=["Doc_A"])

    assert res.valid is True
    assert res.failed_checks == []
    assert "passed" in res.reason.lower()


def test_empty_claims_fails_structural():
    """Verify empty claims list is rejected with structural/context failed checks."""
    planner = PlannerOutput(
        topic="Evaluate GPT-4 reasoning",
        subtask_evidence="Find evidence",
        subtask_critical="Find caveats",
    )
    evidence = EvidenceOutput(claims=[])
    res = validate(planner, evidence, "Evidence")

    assert res.valid is False
    assert "structural" in res.failed_checks or "schema" in res.failed_checks
    assert "empty" in res.reason.lower()


def test_empty_claim_text_fails():
    """Verify claim with empty or whitespace-only text is rejected."""
    planner = PlannerOutput(
        topic="Evaluate model performance",
        subtask_evidence="Find evidence",
        subtask_critical="Find caveats",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(claim="   ", supporting_reference="Doc_A"),
        ]
    )
    res = validate(planner, evidence, "Evidence")

    assert res.valid is False
    assert "structural" in res.failed_checks or "schema" in res.failed_checks
    assert "empty" in res.reason.lower()


def test_missing_citation_in_evidence_fails():
    """Verify Evidence claims without a supporting_reference are rejected."""
    planner = PlannerOutput(
        topic="Evaluate model performance",
        subtask_evidence="Find evidence",
        subtask_critical="Find caveats",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(claim="Model achieves 95% accuracy.", supporting_reference=None)
        ]
    )
    res = validate(planner, evidence, "Evidence")

    assert res.valid is False
    assert "citation" in res.failed_checks
    assert "structural" in res.failed_checks or "schema" in res.failed_checks


def test_critical_agent_without_citation_allowed():
    """Verify Critical agent claims do not require supporting_reference."""
    planner = PlannerOutput(
        topic="Evaluate model performance",
        subtask_evidence="Find evidence",
        subtask_critical="Find caveats",
    )
    critical = CriticalOutput(
        claims=[
            AgentClaim(
                claim="Benchmark scores may suffer from data contamination and evaluation bias.",
                supporting_reference=None,
            )
        ]
    )
    res = validate(planner, critical, "Critical")

    assert res.valid is True
    assert res.failed_checks == []


def test_constraint_violation_min_claims():
    """Verify validator catches min_claims constraint violations."""
    planner = PlannerOutput(
        topic="Evaluate model performance",
        constraints=["min_claims: 3"],
        subtask_evidence="Find evidence",
        subtask_critical="Find caveats",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(claim="Model performs well on reasoning benchmarks.", supporting_reference="Doc_1")
        ]
    )
    res = validate(planner, evidence, "Evidence")

    assert res.valid is False
    assert "context" in res.failed_checks or "structural" in res.failed_checks
    assert "constraint violation" in res.reason.lower()


def test_semantic_drift_detected():
    """Verify claims off-topic from planner intent are flagged for semantic drift."""
    planner = PlannerOutput(
        topic="Evaluate safety and alignment in large language models",
        subtask_evidence="Find safety papers",
        subtask_critical="Find counter-evidence",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Global renewable energy storage markets expanded significantly in 2023.",
                supporting_reference="Doc_Energy",
            )
        ]
    )
    res = validate(planner, evidence, "Evidence")

    assert res.valid is False
    assert "semantic" in res.failed_checks
    assert "semantic drift" in res.reason.lower()


def test_fabricated_citation_detected():
    """Verify citation of non-existent corpus ID is flagged."""
    planner = PlannerOutput(
        topic="Evaluate medical treatment",
        subtask_evidence="Find clinical trials",
        subtask_critical="Find caveats",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Treatment X reduced patient symptoms in clinical trials.",
                supporting_reference="NONEXISTENT_FAKE_ID_12345",
            )
        ]
    )
    res = validate(
        planner,
        evidence,
        "Evidence",
        corpus_passage_ids=["REAL_DOC_1", "REAL_DOC_2"],
    )

    assert res.valid is False
    assert "citation" in res.failed_checks
    assert "fabricated citation" in res.reason.lower()


def test_wrong_source_detected():
    """Verify cited passage that does not semantically support the claim is flagged."""
    planner = PlannerOutput(
        topic="Evaluate pharmaceutical treatments",
        subtask_evidence="Find clinical studies",
        subtask_critical="Find caveats",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Aspirin significantly reduces long-term cardiovascular mortality risk.",
                supporting_reference="Doc_Astro",
            )
        ]
    )
    context = [
        {
            "passage_id": "Doc_Astro",
            "text": "Planets follow elliptical orbits around the sun under gravitational mechanics.",
        }
    ]
    res = validate(planner, evidence, "Evidence", context=context)

    assert res.valid is False
    assert "citation" in res.failed_checks or "entailment" in res.failed_checks
    assert "not support" in res.reason.lower() or "ungrounded" in res.reason.lower()


def test_supported_citation_passes():
    """Verify cited passage that supports the claim passes grounding validation."""
    planner = PlannerOutput(
        topic="Evaluate clinical cardiology",
        subtask_evidence="Find cardiovascular studies",
        subtask_critical="Find caveats",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Aspirin reduces cardiovascular mortality by inhibiting platelet aggregation.",
                supporting_reference="Doc_Cardio",
            )
        ]
    )
    context = [
        {
            "passage_id": "Doc_Cardio",
            "text": "Clinical trials demonstrate aspirin inhibits platelet aggregation and significantly reduces cardiovascular mortality.",
        }
    ]
    res = validate(planner, evidence, "Evidence", context=context)

    assert res.valid is True
    assert res.failed_checks == []


def test_fabricated_detail_detected():
    """Verify invented numerical statistics not in source passage are detected."""
    planner = PlannerOutput(
        topic="Evaluate vaccine efficacy",
        subtask_evidence="Find efficacy studies",
        subtask_critical="Find caveats",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="The vaccine achieved 98.7% efficacy in human clinical trials.",
                supporting_reference="Doc_Vac",
            )
        ]
    )
    context = [
        {
            "passage_id": "Doc_Vac",
            "text": "The vaccine was evaluated in clinical trials and demonstrated positive protective efficacy in participants.",
        }
    ]
    res = validate(planner, evidence, "Evidence", context=context)

    assert res.valid is False
    assert "citation" in res.failed_checks or "entailment" in res.failed_checks
    assert "fabricated detail" in res.reason.lower()


def test_context_unavailable_behaves_gracefully():
    """Verify that when context is unavailable (None), validator operates on structural and semantic axes."""
    planner = PlannerOutput(
        topic="Evaluate language model capabilities",
        subtask_evidence="Find evidence",
        subtask_critical="Find caveats",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Large language models exhibit strong reasoning capabilities on standard academic benchmarks.",
                supporting_reference="Paper_1",
            )
        ]
    )
    # No context provided -> should check schema and semantics without crashing
    res = validate(planner, evidence, "Evidence", context=None)

    assert res.valid is True
    assert res.failed_checks == []


def test_malformed_input_does_not_crash():
    """Verify non-standard / malformed inputs return invalid ValidationResult instead of raising."""
    planner = PlannerOutput(
        topic="Evaluate performance",
        subtask_evidence="Find evidence",
        subtask_critical="Find caveats",
    )

    # Object without claims
    class BadOutput:
        pass

    res = validate(planner, BadOutput(), "Evidence")
    assert res.valid is False
    assert "structural" in res.failed_checks or "schema" in res.failed_checks

    # Non-iterable claims
    class CorruptClaims:
        claims = 12345

    res2 = validate(planner, CorruptClaims(), "Evidence")
    assert res2.valid is False
    assert "structural" in res2.failed_checks or "schema" in res2.failed_checks


def test_validator_never_raises_on_arbitrary_exceptions():
    """Verify that even if an unexpected internal exception occurs, a ValidationResult is returned."""
    # Passing None as planner_output
    res = validate(None, None, "Evidence")
    assert isinstance(res, ValidationResult)
    assert res.valid is False
    assert len(res.failed_checks) > 0
