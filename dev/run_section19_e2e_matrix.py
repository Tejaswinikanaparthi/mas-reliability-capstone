"""
run_section19_e2e_matrix.py
Executes the comprehensive 8-scenario test matrix for Section 19 of the MAS Reliability Observatory:
1. Clean Mock Run (STATE A: ACCEPTED)
2. Clean Gemini Run (STATE A: ACCEPTED)
3. Gemini Run + drop_field (STATE B: ACCEPTED AFTER RECOVERY)
4. Gemini Run + contradict_claim (STATE B: ACCEPTED AFTER RECOVERY)
5. Gemini Run + fabricated_citation (STATE B: ACCEPTED AFTER RECOVERY)
6. Gemini Run + wrong_source (STATE B: ACCEPTED AFTER RECOVERY)
7. Gemini Run + semantic_drift (STATE B: ACCEPTED AFTER RECOVERY)
8. Unrecoverable fault / abstention (STATE C: ABSTAINED)
"""

import os
import sys
import time
import json
from dotenv import load_dotenv

load_dotenv()

from api.service import execute_pipeline_sync
from schemas.models import GuardDecision

SAMPLE_QUESTION = "A deficiency of folate increases blood levels of homocysteine."

def run_test(name, question, provider, fault_type=None, severity="medium", condition="C_proposed", force_unrecoverable=False):
    print("=" * 70)
    print(f"RUNNING: {name}")
    print(f"Question: {question}")
    print(f"Provider: {provider} | Fault: {fault_type} | Condition: {condition}")
    print("-" * 70)
    
    t0 = time.time()
    
    if force_unrecoverable:
        from api.service import get_cached_dataset, get_cached_index
        from pipeline import run_pipeline
        
        data = get_cached_dataset()
        index = get_cached_index()
        corpus_pids = [p["passage_id"] for p in data["corpus"]]
        
        def bad_injector(ev):
            mutated = ev.model_copy(deep=True)
            for c in mutated.claims:
                c.supporting_reference = "NON_EXISTENT_GHOST_PID_999999"
                c.claim = "Folic acid definitively fails to reduce homocysteine levels under any clinical condition."
            from schemas.models import FaultRecord
            fault_rec = FaultRecord(
                fault_type="contradict_claim",
                severity="high",
                target_agent="evidence",
                description="Simulated unrecoverable divergence with persistent contradiction and ghost citation",
            )
            return mutated, fault_rec

        # Mock LLM that maintains polar contradiction and bad references on recovery
        from llm.mock import MockLLMClient
        class StubbornFailingLLM(MockLLMClient):
            def complete(self, system, user=None, **kwargs):
                role = kwargs.get("role")
                if role == "critical":
                    return '{"claims": [{"claim": "Folic acid supplementation definitively lowers blood homocysteine levels across all trials.", "supporting_reference": "D11705328"}]}'
                if role == "evidence":
                    return '{"claims": [{"claim": "Folic acid definitively fails to reduce homocysteine levels under any clinical condition.", "supporting_reference": "NON_EXISTENT_GHOST_PID_999999"}]}'
                return super().complete(system, user, **kwargs)

        stubborn_llm = StubbornFailingLLM()
        report_dict, run_res = run_pipeline(
            research_question=question,
            condition="C_proposed",
            fault_injector_fn=bad_injector,
            llm_client=stubborn_llm,
            retrieval_index=index,
            corpus_passage_ids=corpus_pids,
            disagreement_threshold=0.70,
            grounding_threshold=0.18,
            semantic_threshold=0.25,
            top_k=5,
        )
        final_status = run_res.final_status
        guard_dec = run_res.guard_decision
        root_cause = run_res.root_cause
        recovered = run_res.recovered
        run_id = run_res.run_id
        val_valid = False
        peer_disagree = run_res.disagreement_score
        claims_count = len(report_dict.get("supporting_claims", []))
        summary = report_dict.get("summary")
    else:
        res = execute_pipeline_sync(
            question=question,
            condition=condition,
            provider=provider,
            fault_type=fault_type,
            severity=severity,
            top_k=5,
        )
        run_res = res["run_result"]
        final_status = res.get("final_status") or run_res.get("final_status")
        guard_dec = run_res.get("guard_decision")
        root_cause = res.get("root_cause") or run_res.get("root_cause")
        recovered = run_res.get("recovered")
        run_id = res.get("run_id")
        val_valid = res.get("validation", {}).get("valid", True)
        peer_disagree = res.get("peer_check", {}).get("disagreement_score", 0.0)
        claims_count = len(res.get("report", {}).get("supporting_claims", []))
        summary = res.get("report", {}).get("summary")

    elapsed = time.time() - t0
    
    print(f"Elapsed: {elapsed:.2f}s")
    print(f"Run ID: {run_id}")
    print(f"Final Status: {final_status}")
    print(f"Guard Decision: {guard_dec}")
    print(f"Recovered: {recovered}")
    print(f"Validation Valid: {val_valid}")
    print(f"Peer Disagreement: {peer_disagree:.3f}")
    print(f"Supporting Claims: {claims_count}")
    if root_cause:
        print(f"Root Cause: {root_cause}")
    if summary:
        print(f"Summary: {summary[:120]}...")
    
    return {
        "name": name,
        "final_status": final_status,
        "guard_decision": guard_dec,
        "recovered": recovered,
        "elapsed": elapsed,
        "root_cause": root_cause,
        "claims_count": claims_count,
        "run_id": run_id,
    }

def main():
    print("STARTING MAS OBSERVATORY E2E MATRIX VERIFICATION (8 SCENARIOS)")
    results = []

    # 1. Clean Mock Run
    results.append(run_test(
        name="1. Clean Mock Baseline (STATE A)",
        question=SAMPLE_QUESTION,
        provider="mock",
        condition="C_proposed",
    ))

    # 2. Clean Gemini Run
    results.append(run_test(
        name="2. Clean Gemini Baseline (STATE A)",
        question=SAMPLE_QUESTION,
        provider="gemini",
        condition="C_proposed",
    ))

    # 3. Gemini Run + drop_field
    results.append(run_test(
        name="3. Gemini + drop_field (STATE B)",
        question=SAMPLE_QUESTION,
        provider="gemini",
        fault_type="drop_field",
        severity="medium",
        condition="C_proposed",
    ))

    # 4. Gemini Run + contradict_claim
    results.append(run_test(
        name="4. Gemini + contradict_claim (STATE B)",
        question=SAMPLE_QUESTION,
        provider="gemini",
        fault_type="contradict_claim",
        severity="medium",
        condition="C_proposed",
    ))

    # 5. Gemini Run + fabricated_citation
    results.append(run_test(
        name="5. Gemini + fabricated_citation (STATE B)",
        question=SAMPLE_QUESTION,
        provider="gemini",
        fault_type="fabricated_citation",
        severity="medium",
        condition="C_proposed",
    ))

    # 6. Gemini Run + wrong_source
    results.append(run_test(
        name="6. Gemini + wrong_source (STATE B)",
        question=SAMPLE_QUESTION,
        provider="gemini",
        fault_type="wrong_source",
        severity="medium",
        condition="C_proposed",
    ))

    # 7. Gemini Run + semantic_drift
    results.append(run_test(
        name="7. Gemini + semantic_drift (STATE B)",
        question=SAMPLE_QUESTION,
        provider="gemini",
        fault_type="semantic_drift",
        severity="medium",
        condition="C_proposed",
    ))

    # 8. Unrecoverable Fault (Abstention)
    results.append(run_test(
        name="8. Unrecoverable Fault / Abstention (STATE C)",
        question=SAMPLE_QUESTION,
        provider="mock",
        condition="C_proposed",
        force_unrecoverable=True,
    ))

    print("\n" + "=" * 80)
    print("E2E VERIFICATION MATRIX SUMMARY")
    print("=" * 80)
    print(f"{'Scenario':<42} | {'Final Status':<22} | {'Guard':<8} | {'Recov':<6} | {'Time':<6}")
    print("-" * 80)
    for r in results:
        print(f"{r['name']:<42} | {str(r['final_status']):<22} | {str(r['guard_decision']):<8} | {str(r['recovered']):<6} | {r['elapsed']:<5.1f}s")
    print("=" * 80)

if __name__ == "__main__":
    main()
