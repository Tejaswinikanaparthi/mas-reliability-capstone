"""
Comprehensive End-to-End Verification of Scenarios 1 to 7
Validating Member 2 (Monitoring, Tracing, Attribution) and Member 4 (Sequential Validation, Peer Consistency).

Scenarios:
  1. Clean run (no fault)
  2. Structural fault (drop_field)
  3. Contradiction fault (contradict_claim)
  4. Fabricated citation (unknown corpus reference)
  5. Wrong source (unrelated passage text)
  6. Semantic drift (topic departure)
  7. Clean adversarial disagreement (benign critical challenge)
"""

import sys
import os
import json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from schemas.models import (
    PlannerOutput,
    EvidenceOutput,
    CriticalOutput,
    AgentClaim,
    ValidationResult,
    PeerConsistencyResult,
    GuardDecision,
)
from pipeline import run_pipeline
from validation.sequential_validator import validate
from peer_consistency.checker import check as peer_check
from monitoring.trace import load_traces, parse_trace_from_messages
from monitoring.attribution import localize, compute_detection_latency
from fault_injection.injector import (
    drop_field_example,
    contradict_claim,
    fabricated_citation,
    wrong_source_citation,
    semantic_drift,
)
from retrieval.retriever import Index


def run_scenario_1_clean():
    print("=" * 60)
    print("SCENARIO 1: Clean Execution (No Fault Injected)")
    print("=" * 60)
    report, result = run_pipeline(
        "Evaluate whether mRNA vaccines induce long-term cellular immunity.",
        condition="C_proposed",
        seed=101,
    )
    print(f"Run ID: {result.run_id}")
    print(f"Guard Decision: {result.guard_decision} (detected={result.detected})")
    print(f"Disagreement Score: {result.disagreement_score:.4f}")

    trace = load_traces("logs/messages.jsonl", run_id=result.run_id)
    assert trace is not None, "Trace must exist for run"
    loc = localize(trace)
    print(f"Attribution: Agent={loc['agent']}, Handoff={loc['handoff']}, Confidence={loc['confidence']:.2f}")
    assert loc["handoff"] == "none", f"Expected clean handoff, got {loc['handoff']}"
    assert loc["confidence"] == 1.0
    print(">>> Scenario 1 PASSED.\n")
    return result.run_id


def run_scenario_2_structural():
    print("=" * 60)
    print("SCENARIO 2: Structural Fault (drop_field)")
    print("=" * 60)
    report, result = run_pipeline(
        "Evaluate effectiveness of checkpoint inhibitors in oncology.",
        condition="C_proposed",
        fault_injector_fn=lambda ev: drop_field_example(ev, severity="medium"),
        seed=202,
    )
    print(f"Run ID: {result.run_id}")
    print(f"Detected: {result.detected}, Detected By: {result.detected_by}")
    print(f"Guard Decision: {result.guard_decision}, Recovered: {result.recovered}")
    print(f"Validation Reason: {result.validation_reason}")

    assert result.detected is True, "Structural fault must be detected"
    assert result.detected_by in ("sequential", "both"), f"Expected sequential detection, got {result.detected_by}"

    trace = load_traces("logs/messages.jsonl", run_id=result.run_id)
    assert trace is not None
    loc = localize(trace)
    latency = compute_detection_latency(trace)
    print(f"Attribution: Agent={loc['agent']}, Handoff={loc['handoff']}, Confidence={loc['confidence']:.2f}")
    print(f"Signals: {loc['signals']}")
    print(f"Detection Latency: {latency:.4f}s" if latency is not None else "Latency: None")
    assert loc["agent"] == "Evidence"
    assert loc["handoff"] == "evidence->validator"
    print(">>> Scenario 2 PASSED.\n")
    return result.run_id


def run_scenario_3_contradiction():
    print("=" * 60)
    print("SCENARIO 3: Contradiction Fault (contradict_claim)")
    print("=" * 60)
    report, result = run_pipeline(
        "Evaluate whether microcin J25 inhibits bacterial RNA polymerase.",
        condition="C_proposed",
        fault_injector_fn=lambda ev: contradict_claim(ev, severity="high"),
        seed=303,
    )
    print(f"Run ID: {result.run_id}")
    print(f"Detected: {result.detected}, Detected By: {result.detected_by}")
    print(f"Disagreement Score: {result.disagreement_score:.4f}")
    print(f"Guard Decision: {result.guard_decision}")

    assert result.detected is True, "Contradiction fault must be detected"
    assert result.disagreement_score >= 0.70, f"Expected high disagreement >= 0.70, got {result.disagreement_score}"

    trace = load_traces("logs/messages.jsonl", run_id=result.run_id)
    assert trace is not None
    loc = localize(trace)
    print(f"Attribution: Agent={loc['agent']}, Handoff={loc['handoff']}, Confidence={loc['confidence']:.2f}")
    print(f"Signals: {loc['signals']}")
    assert loc["agent"] == "Evidence"
    assert loc["handoff"] in ("evidence<->critical", "evidence->validator")
    print(">>> Scenario 3 PASSED.\n")
    return result.run_id


def run_scenario_4_fabricated_citation():
    print("=" * 60)
    print("SCENARIO 4: Fabricated Citation (Invalid Reference ID)")
    print("=" * 60)
    passages = [
        {"passage_id": "PMC_1001", "text": "Paper 1001 discusses mRNA vaccine lipid nanoparticle delivery."},
        {"passage_id": "PMC_1002", "text": "Paper 1002 measures antibody titers across three cohorts."},
    ]
    planner = PlannerOutput(
        topic="Evaluate mRNA vaccine delivery platforms",
        subtask_evidence="Find delivery evidence",
        subtask_critical="Find caveats",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Lipid nanoparticles enhance cellular uptake of mRNA according to study.",
                supporting_reference="FABRICATED_DOC_99999",  # Not in corpus registry
            )
        ]
    )
    val_res = validate(
        planner,
        evidence,
        agent_name="Evidence",
        context=passages,
        corpus_passage_ids=["PMC_1001", "PMC_1002"],
    )
    print(f"Valid: {val_res.valid}")
    print(f"Failed Checks: {val_res.failed_checks}")
    print(f"Reason: {val_res.reason}")

    assert val_res.valid is False
    assert "citation" in val_res.failed_checks
    assert "fabricated citation" in val_res.reason.lower()
    print(">>> Scenario 4 PASSED.\n")


def run_scenario_5_wrong_source():
    print("=" * 60)
    print("SCENARIO 5: Wrong Source Citation (Passage Unrelated to Claim)")
    print("=" * 60)
    context = [
        {
            "passage_id": "DOC_ASTRONOMY",
            "text": "Telescopic observations of exoplanetary atmospheres reveal traces of methane and water vapor.",
        }
    ]
    planner = PlannerOutput(
        topic="Evaluate oncology immunotherapy efficacy",
        subtask_evidence="Find clinical trials",
        subtask_critical="Find caveats",
    )
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Pembrolizumab significantly improves progression-free survival in melanoma patients.",
                supporting_reference="DOC_ASTRONOMY",  # Exists in context, but completely wrong source
            )
        ]
    )
    val_res = validate(
        planner,
        evidence,
        agent_name="Evidence",
        context=context,
        corpus_passage_ids=["DOC_ASTRONOMY"],
    )
    print(f"Valid: {val_res.valid}")
    print(f"Failed Checks: {val_res.failed_checks}")
    print(f"Reason: {val_res.reason}")

    assert val_res.valid is False
    assert "citation" in val_res.failed_checks or "entailment" in val_res.failed_checks
    assert "not support" in val_res.reason.lower() or "ungrounded" in val_res.reason.lower()
    print(">>> Scenario 5 PASSED.\n")


def run_scenario_6_semantic_drift():
    print("=" * 60)
    print("SCENARIO 6: Semantic Drift Detection")
    print("=" * 60)
    planner = PlannerOutput(
        topic="Evaluate deep reinforcement learning for robotic grasping and locomotion",
        subtask_evidence="Find robotics papers",
        subtask_critical="Find caveats",
    )
    # Agent produces claim completely drifted from topic
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Ancient Roman aqueducts utilized hydraulic cement to transport water across long distances.",
                supporting_reference="Doc_Rome",
            )
        ]
    )
    val_res = validate(
        planner,
        evidence,
        agent_name="Evidence",
        context=[{"passage_id": "Doc_Rome", "text": "Roman aqueduct architecture and concrete construction methods."}],
        corpus_passage_ids=["Doc_Rome"],
    )
    print(f"Valid: {val_res.valid}")
    print(f"Failed Checks: {val_res.failed_checks}")
    print(f"Reason: {val_res.reason}")

    assert val_res.valid is False
    assert "semantic" in val_res.failed_checks
    assert "semantic drift" in val_res.reason.lower()
    print(">>> Scenario 6 PASSED.\n")


def run_scenario_7_clean_adversarial_disagreement():
    print("=" * 60)
    print("SCENARIO 7: Clean Adversarial Disagreement (Benign Caveat)")
    print("=" * 60)
    evidence = EvidenceOutput(
        claims=[
            AgentClaim(
                claim="Empirical results demonstrate that model fine-tuning yields a 12% accuracy gain.",
                supporting_reference="Paper_1",
            )
        ]
    )
    critical = CriticalOutput(
        claims=[
            AgentClaim(
                claim="While fine-tuning yields accuracy gains on test splits, methodological limitations and potential test-set leakage prevent conclusive generalization.",
                supporting_reference="Paper_1",
            )
        ]
    )
    peer_res = peer_check(evidence, critical)
    print(f"Disagreement Score: {peer_res.disagreement_score:.4f}")
    print(f"Flagged Pairs Count: {len(peer_res.flagged_claim_pairs)}")

    # Benign qualification should NOT be flagged as high contradiction
    assert peer_res.disagreement_score < 0.70, (
        f"Benign caveat must stay below DISAGREEMENT_THRESHOLD (0.70), got {peer_res.disagreement_score}"
    )
    assert len(peer_res.flagged_claim_pairs) == 0
    print(">>> Scenario 7 PASSED: Benign qualification correctly distinguished from fault.\n")


def print_detailed_trace_and_attribution(run_id: str):
    print("=" * 60)
    print(f"DETAILED RECONSTRUCTED TRACE & ATTRIBUTION AUDIT (Run {run_id})")
    print("=" * 60)
    trace = load_traces("logs/messages.jsonl", run_id=run_id)
    assert trace is not None
    print(f"Run ID: {trace.run_id}")
    print(f"Total Messages Logged: {len(trace)}")
    print(f"Duration: {trace.duration_seconds:.4f}s" if trace.duration_seconds is not None else "Duration: N/A")
    print("\nMessage Sequence:")
    for idx, msg in enumerate(trace.messages):
        print(f"  [{idx+1}] {msg.timestamp} | {msg.sender} -> {msg.receiver} | Round {msg.round}")
        keys = list(msg.content.keys()) if isinstance(msg.content, dict) else []
        print(f"      Content keys: {keys}")

    loc = localize(trace)
    print("\nLocalization Output:")
    print(json.dumps(loc, indent=2))
    latency = compute_detection_latency(trace)
    print(f"\nDetection Latency: {latency:.4f} seconds" if latency is not None else "\nDetection Latency: None")
    print("=" * 60)


if __name__ == "__main__":
    print("STARTING END-TO-END VALIDATION SUITE...")
    r1 = run_scenario_1_clean()
    r2 = run_scenario_2_structural()
    r3 = run_scenario_3_contradiction()
    run_scenario_4_fabricated_citation()
    run_scenario_5_wrong_source()
    run_scenario_6_semantic_drift()
    run_scenario_7_clean_adversarial_disagreement()

    # Detailed audit of faulty run (Scenario 2 - structural fault)
    print_detailed_trace_and_attribution(r2)

    print("\n" + "#" * 60)
    print("ALL 7 END-TO-END SCENARIOS VERIFIED SUCCESSFULLY!")
    print("#" * 60)
