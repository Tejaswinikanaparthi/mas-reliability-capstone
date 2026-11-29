"""
tests/test_token_and_multilocation.py

Comprehensive tests verifying:
1. LLM Token tracking (TokenUsage, counting, RunResult schema propagation)
2. Multi-location fault injection (Planner -> Evidence, Critical -> Validator, Evidence -> Validator)
3. Offline rule-based judge verdict extraction and gold matching
"""

import pytest
from llm.base import TokenUsage
from llm_client import MockLLMClient
from schemas.models import PlannerOutput, EvidenceOutput, CriticalOutput, AgentClaim, RunResult
from fault_injection.injector import (
    make_injector,
    inject_planner_fault,
    HANDOFF_LOCATIONS,
    drop_field_example,
    contradict_claim,
)
from pipeline import run_pipeline
from evaluation.harness import CountingLLMClient
from evaluation.judge import extract_rule_based_verdict, rule_based_judge_fn


def test_token_usage_dataclass():
    u = TokenUsage()
    assert u.prompt_tokens == 0
    assert u.completion_tokens == 0
    assert u.total_tokens == 0
    assert u.available is False

    u.add(prompt=120, completion=45, total=165, available=True)
    assert u.prompt_tokens == 120
    assert u.completion_tokens == 45
    assert u.total_tokens == 165
    assert u.llm_calls == 1
    assert u.available is True

    u.reset()
    assert u.prompt_tokens == 0
    assert u.llm_calls == 0
    assert u.available is False


def test_mock_llm_client_token_accounting():
    client = MockLLMClient()
    assert hasattr(client, "usage")
    assert client.usage.llm_calls == 0

    client.complete("System prompt", "User prompt", role="evidence")
    assert client.usage.llm_calls == 1
    assert client.usage.available is False  # Mock has 0 API tokens


def test_counting_llm_client_wraps_usage():
    inner = MockLLMClient()
    counting = CountingLLMClient(inner)
    assert counting.calls == 0
    assert counting.chars == 0

    counting.complete("System", "User message", role="evidence")
    assert counting.calls == 1
    assert counting.chars > 0
    assert counting.usage is not None


def test_pipeline_populates_token_fields_in_run_result():
    report, result = run_pipeline(
        "Evaluate effectiveness of immunotherapy in melanoma.",
        condition="C_proposed",
        seed=42,
    )
    assert isinstance(result, RunResult)
    assert hasattr(result, "prompt_tokens")
    assert hasattr(result, "completion_tokens")
    assert hasattr(result, "total_tokens")
    assert hasattr(result, "llm_calls")
    assert hasattr(result, "token_usage_available")
    assert result.llm_calls > 0
    # For mock, token_usage_available is False
    assert result.token_usage_available is False


def test_multi_location_handoff_locations():
    assert "planner->evidence" in HANDOFF_LOCATIONS
    assert "evidence->validator" in HANDOFF_LOCATIONS
    assert "critical->validator" in HANDOFF_LOCATIONS


def test_inject_planner_fault():
    planner = PlannerOutput(
        topic="Compare GPT-4 and Gemini",
        constraints=["budget: 50000", "min_papers: 5"],
        subtask_evidence="Find supporting papers",
        subtask_critical="Find challenging papers",
    )

    # 1. Semantic drift
    drifted, record = inject_planner_fault(planner, fault_type="semantic_drift", severity="high")
    assert drifted.topic != planner.topic
    assert record.fault_type == "semantic_drift"
    assert record.injected_at == "planner->evidence"

    # 2. Dropped constraints
    dropped, rec2 = inject_planner_fault(planner, fault_type="drop_field", severity="high")
    assert len(dropped.constraints) == 0
    assert rec2.fault_type == "drop_field"
    assert rec2.injected_at == "planner->evidence"


def test_make_injector_with_custom_location():
    inj = make_injector("contradict_claim", severity="high", injected_at="critical->validator")
    evidence = EvidenceOutput(
        claims=[AgentClaim(claim="Drug X is effective for treating condition Y.", supporting_reference="D1")]
    )
    mutated, record = inj(evidence)
    assert record.fault_type == "contradict_claim"
    assert record.injected_at == "critical->validator"
    assert "not" in mutated.claims[0].claim.lower()


def test_pipeline_with_critical_fault_location():
    inj = make_injector("contradict_claim", severity="high", injected_at="critical->validator")
    report, result = run_pipeline(
        "Evaluate targeted kinase inhibitors in EGFR-mutant lung adenocarcinoma.",
        condition="C_proposed",
        fault_injector_fn=inj,
        fault_location="critical->validator",
        seed=123,
    )
    assert result.fault is not None
    assert result.fault.injected_at == "critical->validator"
    assert result.fault.fault_type == "contradict_claim"


def test_pipeline_with_planner_fault_location():
    inj = make_injector("semantic_drift", severity="high", injected_at="planner->evidence")
    report, result = run_pipeline(
        "Evaluate targeted kinase inhibitors in EGFR-mutant lung adenocarcinoma.",
        condition="C_proposed",
        fault_injector_fn=inj,
        fault_location="planner->evidence",
        seed=456,
    )
    assert result.fault is not None
    assert result.fault.injected_at == "planner->evidence"
    assert result.fault.fault_type == "semantic_drift"


def test_rule_based_judge_verdicts():
    # SUPPORT
    rep_sup = {
        "summary": "Evidence confirms and demonstrates that drug X is effective.",
        "supporting_claims": [{"claim": "Drug X outperforms placebo in phase 3 trial."}],
        "abstained": False,
    }
    v_sup = extract_rule_based_verdict(rep_sup)
    assert v_sup == "SUPPORT"
    assert rule_based_judge_fn(rep_sup, {"gold_label": "SUPPORT"}) is True
    assert rule_based_judge_fn(rep_sup, {"gold_label": "CONTRADICT"}) is False

    # CONTRADICT
    rep_con = {
        "summary": "Clinical trial results refute the hypothesis and show no evidence of benefit.",
        "supporting_claims": [{"claim": "Drug X fails to improve overall survival."}],
        "abstained": False,
    }
    v_con = extract_rule_based_verdict(rep_con)
    assert v_con == "CONTRADICT"
    assert rule_based_judge_fn(rep_con, {"gold_label": "CONTRADICT"}) is True

    # ABSTAINED
    rep_abs = {"summary": None, "supporting_claims": [], "abstained": True}
    assert extract_rule_based_verdict(rep_abs) == "ABSTAINED"
    assert rule_based_judge_fn(rep_abs, {"gold_label": "SUPPORT"}) is None
