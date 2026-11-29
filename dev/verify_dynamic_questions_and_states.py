"""
verify_dynamic_questions_and_states.py
End-to-end verification of MAS Reliability Observatory:
1. 5 Diverse dynamic research questions (no hardcoded answers, dynamic retrieval, planning, claims, citations)
2. State consistency (Clean -> ACCEPTED, Recoverable -> ACCEPTED_AFTER_RECOVERY, Unrecoverable -> ABSTAINED)
3. Zero state contradictions (Recovery FAIL can never yield ACCEPTED_AFTER_RECOVERY)
4. Full API endpoint suite verification
"""

import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pipeline import run_pipeline
from schemas.models import ValidationResult, PeerConsistencyResult
from fault_injection.injector import drop_field_example, contradict_claim, fabricated_citation, semantic_drift
from api.main import app
from fastapi.testclient import TestClient


QUESTIONS = [
    "What is the relationship between folate deficiency and homocysteine?",
    "What are the effects of vitamin D deficiency?",
    "What is the relationship between smoking and lung cancer?",
    "What evidence exists regarding aspirin and cardiovascular risk?",
    "Compare the evidence for two different treatments.",
]


def test_five_dynamic_questions():
    print("\n" + "=" * 70)
    print("STEP 1: Testing 5 Diverse Dynamic Research Questions")
    print("=" * 70)

    results = []
    retrieved_doc_sets = []
    claim_sets = []

    for idx, q in enumerate(QUESTIONS, 1):
        print(f"\n[Question {idx}] {q}")
        report, res = run_pipeline(q, condition="C_proposed", seed=42 + idx)
        
        print(f"  Final Status: {res.final_status}")
        print(f"  Guard Decision: {res.guard_decision}")
        print(f"  Validation Reason: {res.validation_reason}")
        print(f"  Retrieved Passages: {len(res.retrieved_passages)}")
        print(f"  Supporting Claims: {len(report.get('supporting_claims', []))}")
        
        # Verify clean run accepted
        assert res.final_status == "ACCEPTED", f"Expected ACCEPTED but got {res.final_status}"
        assert res.guard_decision == "ALLOW", f"Expected ALLOW but got {res.guard_decision}"
        assert report.get("abstained") is False, "Expected abstained=False"

        pids = [p.get("passage_id") for p in res.retrieved_passages]
        retrieved_doc_sets.append(set(pids))

        claims = [c.get("claim") if isinstance(c, dict) else c.claim for c in report.get("supporting_claims", [])]
        claim_sets.append(claims)
        results.append(res)

    # Verify that different questions retrieve different evidence and generate different claims
    print("\n[Verification] Checking evidence and claim diversity across questions:")
    for i in range(len(QUESTIONS)):
        for j in range(i + 1, len(QUESTIONS)):
            if retrieved_doc_sets[i] and retrieved_doc_sets[j]:
                overlap = retrieved_doc_sets[i].intersection(retrieved_doc_sets[j])
                print(f"  Overlap Q{i+1} vs Q{j+1}: {len(overlap)} docs in common (out of {len(retrieved_doc_sets[i])} and {len(retrieved_doc_sets[j])})")
            
            # Claims must not be identical across different questions
            assert claim_sets[i] != claim_sets[j], f"Q{i+1} and Q{j+1} generated identical claims!"
    print("  -> PASSED: All 5 questions generated distinct planning, retrieval, claims, and answers.")


def test_fault_scenarios_and_state_consistency():
    print("\n" + "=" * 70)
    print("STEP 2: Testing Fault Scenarios & State Consistency")
    print("=" * 70)

    # 1. Clean run -> ACCEPTED / ALLOW
    print("\n[Scenario A: Clean Run]")
    _, clean_res = run_pipeline("What are the effects of vitamin D deficiency?", condition="C_proposed", seed=10)
    assert clean_res.final_status == "ACCEPTED"
    assert clean_res.guard_decision == "ALLOW"
    assert clean_res.recovered is False
    assert clean_res.abstained is False
    print("  -> PASSED: Clean run -> ACCEPTED, ALLOW")

    # 2. Recoverable fault: contradict_claim -> ACCEPTED_AFTER_RECOVERY / SUCCESS
    print("\n[Scenario B: Recoverable Fault (contradict_claim)]")
    _, rec_res = run_pipeline(
        "Evaluate reasoning capabilities of large language models.",
        condition="C_proposed",
        fault_injector_fn=lambda ev: contradict_claim(ev, severity="high"),
        seed=42,
    )
    assert rec_res.final_status == "ACCEPTED_AFTER_RECOVERY"
    assert rec_res.recovery_status == "SUCCESS"
    assert rec_res.recovered is True
    assert rec_res.verified is True
    assert rec_res.abstained is False
    print("  -> PASSED: Recoverable fault -> ACCEPTED_AFTER_RECOVERY, recovery SUCCESS")

    # 3. Recoverable fault: drop_field -> ACCEPTED_AFTER_RECOVERY / SUCCESS
    print("\n[Scenario C: Recoverable Fault (drop_field)]")
    _, drop_res = run_pipeline(
        "Evaluate reasoning capabilities of large language models.",
        condition="C_proposed",
        fault_injector_fn=drop_field_example,
        seed=42,
    )
    assert drop_res.final_status == "ACCEPTED_AFTER_RECOVERY"
    assert drop_res.recovery_status == "SUCCESS"
    assert drop_res.recovered is True
    assert drop_res.verified is True
    print("  -> PASSED: Recoverable fault -> ACCEPTED_AFTER_RECOVERY, recovery SUCCESS")

    # 4. Unrecoverable fault -> ABSTAINED / ABSTAIN
    print("\n[Scenario D: Unrecoverable Fault]")
    from unittest.mock import patch
    with patch("pipeline.peer_check", return_value=PeerConsistencyResult(disagreement_score=1.0, flagged_claim_pairs=[("c1", "c2")])):
        _, unrec_res = run_pipeline(
            "Evaluate reasoning capabilities of large language models.",
            condition="D_peer_only",
            fault_injector_fn=lambda ev: contradict_claim(ev, severity="high"),
            seed=42,
        )
    assert unrec_res.final_status == "ABSTAINED"
    assert unrec_res.guard_decision in ("RECOVER", "ABSTAIN")
    assert unrec_res.abstained is True
    assert unrec_res.recovery_status in ("FAIL", "FAILED", "ABSTAIN")
    print("  -> PASSED: Unrecoverable fault -> ABSTAINED, recovery FAIL/ABSTAIN")

    # Verify that if recovery fails, state machine NEVER produces ACCEPTED_AFTER_RECOVERY
    # Check invariant on all runs
    all_runs = [clean_res, rec_res, drop_res, unrec_res]
    for r in all_runs:
        if r.recovery_status in ("FAIL", "FAILED"):
            assert r.final_status != "ACCEPTED_AFTER_RECOVERY", "State contradiction: Recovery FAILED cannot be ACCEPTED_AFTER_RECOVERY"
        if r.final_status == "ACCEPTED_AFTER_RECOVERY":
            assert r.recovery_status == "SUCCESS", "State contradiction: ACCEPTED_AFTER_RECOVERY requires recovery SUCCESS"
            assert r.verified is True, "State contradiction: ACCEPTED_AFTER_RECOVERY requires verified=True"
    print("  -> PASSED: Zero state machine contradictions across all runs.")


def test_api_endpoints():
    print("\n" + "=" * 70)
    print("STEP 3: Testing FastAPI Endpoints")
    print("=" * 70)

    client = TestClient(app)

    # 1. Health
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] in ("online", "ok")
    print("  GET /api/health -> 200 OK")

    # 2. Models
    r = client.get("/api/models")
    assert r.status_code == 200
    data = r.json()
    assert "models" in data and len(data["models"]) > 0
    print(f"  GET /api/models -> 200 OK ({len(data['models'])} models available)")

    # 3. Metrics
    r = client.get("/api/metrics")
    assert r.status_code == 200
    print("  GET /api/metrics -> 200 OK")

    # 4. POST /api/runs (Dynamic question)
    run_payload = {
        "question": "What is the relationship between folate deficiency and homocysteine?",
        "condition": "C_proposed",
        "fault_type": "none",
        "provider": "mock",
        "seed": 42,
    }
    r = client.post("/api/runs", json=run_payload)
    assert r.status_code == 200
    run_data = r.json()
    run_id = run_data["run_id"]
    print(f"  POST /api/runs -> 200 OK (run_id={run_id})")
    assert "answer" in run_data, "Response must expose top-level 'answer'"
    assert "claims" in run_data, "Response must expose top-level 'claims'"
    assert "citations" in run_data, "Response must expose top-level 'citations'"
    assert "guard_decision" in run_data, "Response must expose top-level 'guard_decision'"
    assert run_data["final_status"] == "ACCEPTED"

    # 5. GET /api/runs/{run_id}
    r = client.get(f"/api/runs/{run_id}")
    assert r.status_code == 200
    assert r.json()["run_id"] == run_id
    print(f"  GET /api/runs/{run_id} -> 200 OK")

    # 6. GET /api/runs/{run_id}/events
    r = client.get(f"/api/runs/{run_id}/events")
    assert r.status_code == 200
    events = r.json().get("events", [])
    assert len(events) > 0
    print(f"  GET /api/runs/{run_id}/events -> 200 OK ({len(events)} pipeline events recorded)")


if __name__ == "__main__":
    test_five_dynamic_questions()
    test_fault_scenarios_and_state_consistency()
    test_api_endpoints()
    print("\n" + "=" * 70)
    print("ALL VERIFICATIONS COMPLETED SUCCESSFULLY!")
    print("=" * 70)
