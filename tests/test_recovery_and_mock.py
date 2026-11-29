"""
Tests for Task A (Mock LLM divergence & recovery), Task B (Pipeline recovery & abstention),
and Task C (RunResult metadata & seed propagation).

Run with: pytest tests/test_recovery_and_mock.py -v
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from llm_client import MockLLMClient
from agents.agents import EvidenceAgent, CriticalAgent, PlannerAgent
from pipeline import run_pipeline
from schemas.models import ValidationResult, PeerConsistencyResult, EvidenceOutput, AgentClaim
from fault_injection.injector import drop_field_example, contradict_claim


# ===========================================================================
# Task A: Mock LLM Divergence & Role Identification
# ===========================================================================

def test_mock_evidence_and_critical_semantic_divergence():
    """Verify Evidence and Critical do not produce identical or effectively identical outputs.
    Evidence must support the claim; Critical must question or complicate it."""
    llm = MockLLMClient(seed=42)
    ev_agent = EvidenceAgent(llm)
    cr_agent = CriticalAgent(llm)

    ev_out = ev_agent.produce("Investigate benchmark performance of models.")
    cr_out = cr_agent.produce("Investigate benchmark performance of models.")

    ev_claim = ev_out.claims[0].claim
    cr_claim = cr_out.claims[0].claim

    assert ev_claim != cr_claim
    # Verify semantic divergence: evidence supports, critical challenges/qualifies
    assert "supports" in ev_claim.lower()
    assert "does not conclusively establish" in cr_claim.lower() or "limitations" in cr_claim.lower()


def test_mock_role_identification_not_fragile_substring():
    """Verify the mock does not detect roles using naive substring matching
    when one agent's prompt references another agent's name."""
    llm = MockLLMClient()

    # Prompts mentioning the other agent
    prompt_with_both_names = "Compare Evidence Agent output against Critical Agent findings."

    # Explicit role takes precedence
    critical_response = llm.complete(
        system_prompt=prompt_with_both_names,
        user_prompt="Task details",
        role="critical",
    )
    assert "does not conclusively establish" in critical_response

    evidence_response = llm.complete(
        system_prompt=prompt_with_both_names,
        user_prompt="Task details",
        role="evidence",
    )
    assert "supports the claim" in evidence_response


def test_mock_recovery_regeneration_diverges_from_original_and_faulty():
    """Verify that when recovery asks Evidence to regenerate, the response is capable
    of being different from the original and faulty responses."""
    llm = MockLLMClient(seed=10)
    ev_agent = EvidenceAgent(llm)

    # 1. Original generation
    original = ev_agent.produce("Subtask")
    orig_claim = original.claims[0].claim
    assert "supports the claim" in orig_claim

    # 2. Fault injected (contradict_claim flips it)
    faulty, record = contradict_claim(original, severity="high")
    faulty_claim = faulty.claims[0].claim
    assert orig_claim != faulty_claim

    # 3. Recovery regeneration
    recovered = ev_agent.produce("Subtask", is_recovery=True)
    recovered_claim = recovered.claims[0].claim

    # Recovered claim must differ from both original and faulty
    assert recovered_claim != orig_claim
    assert recovered_claim != faulty_claim
    assert "insufficient" in recovered_claim.lower() or "partial" in recovered_claim.lower() or "variance" in recovered_claim.lower()


# ===========================================================================
# Task B: Wire Recovery & Abstention into pipeline.py
# ===========================================================================

def test_recovery_triggered_and_causes_regeneration(monkeypatch):
    """Verify that a RECOVER guard decision causes regeneration of Evidence."""
    # Force sequential validator to fail on initial validation
    call_count = {"validate": 0}

    def mock_validate(planner_output, agent_output, agent_name):
        call_count["validate"] += 1
        if call_count["validate"] == 1:
            return ValidationResult(valid=False, reason="initial check failed", failed_checks=["structural"])
        return ValidationResult(valid=True, reason="recovery passed", failed_checks=[])

    monkeypatch.setattr("pipeline.validate", mock_validate)

    report, result = run_pipeline("Test claim", condition="B_sequential_only")

    assert result.detected is True
    assert result.guard_decision == "RECOVER"
    assert result.recovered is True
    assert result.verified is True
    assert result.abstained is False


def test_successful_recovery_updates_final_report(monkeypatch):
    """Verify that successful recovery replaces the faulty output with the recovered output
    in the final synthesis report."""
    monkeypatch.setattr(
        "pipeline.validate",
        lambda planner_output, agent_output, agent_name: ValidationResult(
            valid=False, reason="fault injected", failed_checks=["context"]
        ),
    )
    # In condition B_sequential_only, guard decision is RECOVER (triggered by sequential).
    # Verification checks peer consistency (disagreement_score <= 0.7).
    # Since peer checker returns 0.0 <= 0.7, verification succeeds.
    report, result = run_pipeline("Test claim", condition="B_sequential_only", seed=42)

    assert result.recovered is True
    assert result.verified is True
    assert result.abstained is False

    # Check that final report contains recovered claims, not empty or unrecovered
    assert report["abstained"] is False
    assert len(report["supporting_claims"]) > 0
    recovered_claim_text = report["supporting_claims"][0]["claim"]
    # The recovered claim should reflect the recovery variant, not the original "supports the claim"
    assert "insufficient" in recovered_claim_text.lower() or "partial" in recovered_claim_text.lower()
    assert "Synthesis of findings:" in report["summary"]


def test_failed_recovery_leads_to_abstain(monkeypatch):
    """Verify that if recovery cannot establish validity after retries,
    the pipeline returns ABSTAIN and does NOT produce a confident final report."""
    # Force sequential validator to always fail
    monkeypatch.setattr(
        "pipeline.validate",
        lambda planner_output, agent_output, agent_name: ValidationResult(
            valid=False, reason="persistent failure", failed_checks=["intent"]
        ),
    )
    # Also force peer check to flag contradiction (disagreement_score = 1.0 > 0.7)
    monkeypatch.setattr(
        "pipeline.peer_check",
        lambda ev, cr: PeerConsistencyResult(disagreement_score=1.0, flagged_claim_pairs=[("claim1", "claim2")]),
    )

    report, result = run_pipeline("Test claim", condition="C_proposed")

    assert result.detected is True
    assert result.guard_decision == "RECOVER"
    assert result.recovered is True
    assert result.verified is False
    assert result.abstained is True

    # Final report must clearly indicate abstention
    assert report["abstained"] is True
    assert report["summary"] is None
    assert report["supporting_claims"] == []


# ===========================================================================
# Task C: RunResult Metadata & Seed Propagation
# ===========================================================================

def test_run_result_fields_populated_correctly():
    """Verify disagreement_score, validation_reason, model, and seed propagate to RunResult."""
    test_seed = 8888
    report, result = run_pipeline(
        "Compare GPT-4 and Gemini under constraints",
        condition="C_proposed",
        seed=test_seed,
    )

    assert result.seed == test_seed
    assert result.model == "MockLLMClient"
    assert isinstance(result.disagreement_score, float)
    assert 0.0 <= result.disagreement_score <= 1.0
    assert isinstance(result.validation_reason, str)
    assert "passed" in result.validation_reason.lower() or "valid" in result.validation_reason.lower()
    assert result.run_id is not None and len(result.run_id) > 0


def test_baseline_validation_reason_and_disagreement():
    """Verify baseline condition records expected disabled validation reason."""
    report, result = run_pipeline("Baseline test", condition="A_baseline", seed=101)

    assert result.condition == "A_baseline"
    assert result.seed == 101
    assert result.guard_decision == "ALLOW"
    assert result.validation_reason == "validation disabled (baseline)"
    assert result.disagreement_score == 0.0


def test_seed_determinism():
    """Run with the same seed twice and verify deterministic behavior."""
    seed = 4242
    report1, result1 = run_pipeline("Deterministic test question", condition="C_proposed", seed=seed)
    report2, result2 = run_pipeline("Deterministic test question", condition="C_proposed", seed=seed)

    assert report1 == report2
    assert result1.disagreement_score == result2.disagreement_score
    assert result1.validation_reason == result2.validation_reason
    assert result1.model == result2.model
    assert result1.seed == result2.seed == seed
