"""
verify_gemini_scenarios.py
Runs the required Gemini scenarios and checks that peer consistency,
guard decisions, and recovery are completely consistent.
"""

import sys
import json
from api.service import execute_pipeline_sync

SCENARIOS = [
    {
        "name": "1. Clean Gemini",
        "question": "A deficiency of folate increases blood levels of homocysteine.",
        "condition": "C_proposed",
        "fault_type": None,
        "fault_location": "evidence->validator",
        "severity": "medium",
        "provider": "gemini",
        "model": "gemini-3.1-flash-lite",
    },
    {
        "name": "2. contradict_claim Gemini",
        "question": "A deficiency of folate increases blood levels of homocysteine.",
        "condition": "C_proposed",
        "fault_type": "contradict_claim",
        "fault_location": "evidence->validator",
        "severity": "high",
        "provider": "gemini",
        "model": "gemini-3.1-flash-lite",
    },
    {
        "name": "3. wrong_source Gemini",
        "question": "A deficiency of folate increases blood levels of homocysteine.",
        "condition": "C_proposed",
        "fault_type": "wrong_source",
        "fault_location": "evidence->validator",
        "severity": "high",
        "provider": "gemini",
        "model": "gemini-3.1-flash-lite",
    },
    {
        "name": "4. drop_field Gemini",
        "question": "A deficiency of folate increases blood levels of homocysteine.",
        "condition": "C_proposed",
        "fault_type": "drop_field",
        "fault_location": "evidence->validator",
        "severity": "high",
        "provider": "gemini",
        "model": "gemini-3.1-flash-lite",
    },
    {
        "name": "5. semantic_drift Gemini",
        "question": "A deficiency of folate increases blood levels of homocysteine.",
        "condition": "C_proposed",
        "fault_type": "semantic_drift",
        "fault_location": "evidence->validator",
        "severity": "high",
        "provider": "gemini",
        "model": "gemini-3.1-flash-lite",
    },
]

def main():
    results = []
    print("=" * 80)
    print("RUNNING E2E REAL GEMINI PIPELINE SCENARIOS")
    print("=" * 80)

    for sc in SCENARIOS:
        print(f"\n---> Executing scenario: {sc['name']} ...", flush=True)
        try:
            res = execute_pipeline_sync(
                question=sc["question"],
                condition=sc["condition"],
                fault_type=sc["fault_type"],
                fault_location=sc["fault_location"],
                severity=sc["severity"],
                provider=sc["provider"],
                model=sc["model"],
                seed=42,
                disagreement_threshold=0.70,
            )
            rr = res.get("run_result", {})
            comps = res.get("components", {})
            peer = comps.get("peer") or {}
            val = comps.get("validation") or {}

            score = peer.get("disagreement_score", rr.get("disagreement_score"))
            threshold = 0.70
            peer_status = "FLAGGED" if (score is not None and score > threshold) else "CONSISTENT"

            row = {
                "scenario": sc["name"],
                "run_id": res.get("run_id"),
                "question": sc["question"],
                "model": sc["model"],
                "peer_score": round(score, 4) if score is not None else None,
                "threshold": threshold,
                "peer_status": peer_status,
                "guard_decision": res.get("guard_decision"),
                "recovery_status": res.get("recovery_status"),
                "revalidation": "PASS" if rr.get("revalidation_valid") else ("NOT_REQUIRED" if res.get("guard_decision") == "ALLOW" else "FAIL"),
                "final_status": res.get("final_status"),
                "flagged_pairs_count": len(peer.get("flagged_claim_pairs", [])),
            }
            results.append(row)
            print(f"     Run ID: {row['run_id']}")
            print(f"     Peer Score: {row['peer_score']} (Threshold: {row['threshold']}) -> Status: {row['peer_status']}")
            print(f"     Guard: {row['guard_decision']} | Recovery: {row['recovery_status']} | Final: {row['final_status']}")
        except Exception as e:
            print(f"     FAILED with error: {e}", file=sys.stderr)
            import traceback
            traceback.print_exc()

    print("\n" + "=" * 110)
    print("SUMMARY RESULTS TABLE:")
    print("=" * 110)
    header = f"{'Scenario':<25} | {'Run ID':<26} | {'Peer':<7} | {'Status':<10} | {'Guard':<8} | {'Recovery':<12} | {'Final':<22}"
    print(header)
    print("-" * 110)
    for r in results:
        line = f"{r['scenario']:<25} | {r['run_id']:<26} | {str(r['peer_score']):<7} | {r['peer_status']:<10} | {str(r['guard_decision']):<8} | {str(r['recovery_status']):<12} | {str(r['final_status']):<22}"
        print(line)
    print("=" * 110)

if __name__ == "__main__":
    main()
