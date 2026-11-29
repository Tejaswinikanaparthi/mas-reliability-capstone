"""
tests/test_api.py - Unit and Integration tests for FastAPI backend endpoints.
"""

import os
import sys

if os.name == "nt":
    for p in sys.path:
        torch_lib = os.path.join(p, "torch", "lib")
        if os.path.isdir(torch_lib):
            try:
                os.add_dll_directory(torch_lib)
            except Exception:
                pass

try:
    import torch  # Pre-load PyTorch DLLs on main thread for Windows stability
except Exception:
    torch = None
import pytest
from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert data["backend"] == "online"
    assert data["pipeline"] == "ready"
    assert "retrieval" in data
    assert "dataset" in data
    assert "llm" in data


def test_project_endpoint():
    response = client.get("/api/project")
    assert response.status_code == 200
    data = response.json()
    assert "team" in data
    assert "member1" in data["team"]
    assert "member2" in data["team"]
    assert "member3" in data["team"]
    assert "member4" in data["team"]


def test_models_endpoint():
    response = client.get("/api/models")
    assert response.status_code == 200
    data = response.json()
    assert "providers" in data
    providers = [p["id"] for p in data["providers"]]
    assert "mock" in providers
    assert "gemini" in providers
    assert "grok" in providers


def test_faults_endpoints():
    response = client.get("/api/faults")
    assert response.status_code == 200
    data = response.json()
    assert len(data["faults"]) >= 6
    fault_names = [f["name"] for f in data["faults"]]
    assert "drop_field" in fault_names
    assert "contradict_claim" in fault_names
    assert "fabricated_citation" in fault_names

    # Test standalone injection
    inject_res = client.post(
        "/api/faults/inject",
        json={"fault_type": "contradict_claim", "severity": "high", "seed": 42},
    )
    assert inject_res.status_code == 200
    inj_data = inject_res.json()
    assert inj_data["is_effective"] is True
    assert inj_data["fault_type"] == "contradict_claim"


def test_validation_endpoint():
    res = client.post(
        "/api/validate",
        json={
            "topic": "Compare GPT-4 and Gemini",
            "claims": [
                {
                    "claim": "The retrieved evidence supports that GPT-4 outperforms Gemini.",
                    "supporting_reference": "Paper X",
                }
            ],
            "retrieve_passages": False,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert "valid" in data
    assert "failed_checks" in data


def test_peer_check_endpoint():
    res = client.post(
        "/api/peer-check",
        json={
            "evidence_claims": [
                {
                    "claim": "Pembrolizumab significantly improves survival in metastatic melanoma.",
                    "supporting_reference": "D1",
                }
            ],
            "critical_claims": [
                {
                    "claim": "Pembrolizumab does not improve survival in metastatic melanoma.",
                    "supporting_reference": "D1",
                }
            ],
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert "disagreement_score" in data
    assert data["disagreement_score"] > 0.5


def test_judge_endpoint():
    res = client.post(
        "/api/judge",
        json={
            "summary": "Pembrolizumab improves survival.",
            "supporting_claims": ["Trial indicates 45% complete response."],
            "question": "Does pembrolizumab improve survival?",
            "gold_label": "SUPPORT",
            "provider": "mock",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert "judge_result" in data
    assert data["judge_result"]["verdict"] in ("SUPPORT", "CONTRADICT", "NOINFO")


def test_dataset_endpoints():
    res = client.get("/api/dataset/questions?limit=5")
    assert res.status_code == 200
    data = res.json()
    assert len(data["questions"]) == 5
    assert data["total"] > 0

    qid = data["questions"][0]["qid"]
    q_res = client.get(f"/api/dataset/questions/{qid}")
    assert q_res.status_code == 200
    assert q_res.json()["question"]["qid"] == qid


def test_architecture_endpoint():
    res = client.get("/api/architecture")
    assert res.status_code == 200
    data = res.json()
    assert len(data["nodes"]) >= 10
    assert len(data["edges"]) >= 10


def test_pipeline_smoke_run():
    res = client.post("/api/runs/test")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] in ("completed", "abstained")
    assert "run_id" in data
    assert "attribution" in data
    assert "judge" in data
    assert "propagation" in data
