"""
api/routes/architecture.py - Architecture topology, source code explorer, and test suite runner.
"""

from __future__ import annotations
import os
import subprocess
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter()

SYSTEM_NODES = [
    {
        "id": "frontend",
        "label": "React Research Explorer",
        "category": "interface",
        "role": "Interactive visual control center, real-time telemetry, and research exploration.",
        "source_file": "frontend/src/App.tsx",
        "owner": "Integration",
        "inputs": ["User parameters, questions, fault selections"],
        "outputs": ["Visualizations, REST calls, WebSocket streams"],
    },
    {
        "id": "api",
        "label": "FastAPI Orchestrator",
        "category": "backend",
        "role": "REST and WebSocket endpoints for execution, monitoring, judge, and evaluation.",
        "source_file": "api/main.py",
        "owner": "Integration",
        "inputs": ["HTTP / WS requests"],
        "outputs": ["JSON telemetry, live event streams"],
    },
    {
        "id": "planner",
        "label": "Planner Agent",
        "category": "agent",
        "role": "Decomposes research questions into subtasks for Evidence and Critical agents, and performs final synthesis.",
        "source_file": "agents/agents.py",
        "owner": "Core MAS",
        "inputs": ["Research question / claim"],
        "outputs": ["PlannerOutput (topic, constraints, subtasks)", "FinalReport (synthesis)"],
    },
    {
        "id": "retriever",
        "label": "Passage Retriever",
        "category": "retrieval",
        "role": "Retrieves top-k scientific abstracts from SciFact corpus using normalized sentence-transformer embeddings.",
        "source_file": "retrieval/retriever.py",
        "owner": "Core MAS / Member 1",
        "inputs": ["Claim / Topic query"],
        "outputs": ["List of top-k passages with cosine similarity scores"],
    },
    {
        "id": "evidence",
        "label": "Evidence Agent",
        "category": "agent",
        "role": "Generates supporting scientific claims and references based on retrieved context.",
        "source_file": "agents/agents.py",
        "owner": "Core MAS",
        "inputs": ["Subtask, retrieved passages"],
        "outputs": ["EvidenceOutput (claims, citations)"],
    },
    {
        "id": "critical",
        "label": "Critical Agent",
        "category": "agent",
        "role": "Generates counter-evidence and critiques independently (without seeing Evidence output).",
        "source_file": "agents/agents.py",
        "owner": "Core MAS",
        "inputs": ["Subtask, retrieved passages"],
        "outputs": ["CriticalOutput (claims, citations)"],
    },
    {
        "id": "injector",
        "label": "Fault Injector",
        "category": "reliability",
        "role": "Injects controlled synthetic errors into agent outputs to evaluate system robustness.",
        "source_file": "fault_injection/injector.py",
        "owner": "Member 1",
        "inputs": ["Agent candidate output"],
        "outputs": ["Mutated output, FaultRecord"],
    },
    {
        "id": "validator",
        "label": "Sequential Validator",
        "category": "validation",
        "role": "Performs structural, context preservation, intent, semantic drift, and citation grounding checks on agent output.",
        "source_file": "validation/sequential_validator.py",
        "owner": "Member 4",
        "inputs": ["PlannerOutput, EvidenceOutput, Retrieved context"],
        "outputs": ["ValidationResult (valid: bool, reason, failed_checks)"],
    },
    {
        "id": "peer",
        "label": "Peer Consistency Checker",
        "category": "validation",
        "role": "Compares independently produced Evidence and Critical claims via embedding matching and NLI contradiction detection.",
        "source_file": "peer_consistency/checker.py",
        "owner": "Member 4",
        "inputs": ["EvidenceOutput, CriticalOutput"],
        "outputs": ["PeerConsistencyResult (disagreement_score, flagged_pairs)"],
    },
    {
        "id": "guard",
        "label": "Handoff Safety Guard",
        "category": "guard",
        "role": "Arbitrates between sequential and peer consistency signals to trigger ALLOW, RECOVER, or ABSTAIN.",
        "source_file": "guard/decision.py",
        "owner": "Core MAS / Member 2",
        "inputs": ["ValidationResult, PeerConsistencyResult"],
        "outputs": ["GuardDecision (decision, triggered_by, explanation)"],
    },
    {
        "id": "recovery",
        "label": "Recovery Module",
        "category": "guard",
        "role": "Executes stateful regeneration and cross-signal verification (signal that flagged is not the one verifying).",
        "source_file": "guard/recovery.py",
        "owner": "Core MAS",
        "inputs": ["Faulty output, regenerate_fn, verify_fn"],
        "outputs": ["Recovered output, status flags (recovered, verified, abstained)"],
    },
    {
        "id": "judge",
        "label": "LLM-as-a-Judge",
        "category": "evaluation",
        "role": "Evaluates correctness of final synthesized report against SciFact gold standard labels and tests faithfulness.",
        "source_file": "evaluation/judge.py",
        "owner": "Member 3",
        "inputs": ["FinalReport, Question dict, Gold passages"],
        "outputs": ["Judge verdict (SUPPORT/CONTRADICT/NOINFO), confidence, faithfulness score"],
    },
    {
        "id": "monitoring",
        "label": "Runtime Monitoring",
        "category": "observability",
        "role": "Reconstructs chronological execution traces from runtime logs, tracking all message handoffs and durations.",
        "source_file": "monitoring/trace.py",
        "owner": "Member 2",
        "inputs": ["Runtime messages (messages.jsonl)"],
        "outputs": ["ExecutionTrace, timeline sequence, latency stats"],
    },
    {
        "id": "attribution",
        "label": "Failure Attribution",
        "category": "observability",
        "role": "Localizes failure origins to specific agent and handoff edge with confidence and composite diagnostic signals.",
        "source_file": "monitoring/attribution.py",
        "owner": "Member 2",
        "inputs": ["ExecutionTrace"],
        "outputs": ["AttributionResult (agent, handoff, confidence, signals, explanation)"],
    },
]

SYSTEM_EDGES = [
    {"source": "frontend", "target": "api", "label": "REST / WS"},
    {"source": "api", "target": "planner", "label": "Execute"},
    {"source": "planner", "target": "retriever", "label": "Topic"},
    {"source": "retriever", "target": "evidence", "label": "Context"},
    {"source": "retriever", "target": "critical", "label": "Context"},
    {"source": "planner", "target": "evidence", "label": "Subtask A"},
    {"source": "planner", "target": "critical", "label": "Subtask B"},
    {"source": "evidence", "target": "injector", "label": "Candidate output"},
    {"source": "injector", "target": "validator", "label": "Evidence output"},
    {"source": "critical", "target": "peer", "label": "Critical claims"},
    {"source": "injector", "target": "peer", "label": "Evidence claims"},
    {"source": "validator", "target": "guard", "label": "ValidationResult"},
    {"source": "peer", "target": "guard", "label": "PeerResult"},
    {"source": "guard", "target": "recovery", "label": "RECOVER signal"},
    {"source": "recovery", "target": "planner", "label": "Verified output"},
    {"source": "guard", "target": "planner", "label": "ALLOW / ABSTAIN"},
    {"source": "planner", "target": "judge", "label": "FinalReport"},
    {"source": "api", "target": "monitoring", "label": "Logs -> Trace"},
    {"source": "monitoring", "target": "attribution", "label": "Trace -> Localization"},
]


class TestRunRequest(BaseModel):
    test_path: Optional[str] = Field(None, description="e.g. tests/test_judge.py or empty for all tests")


@router.get("/architecture")
def get_architecture():
    """Returns the full interactive topology graph of components, handoffs, and files."""
    return {
        "nodes": SYSTEM_NODES,
        "edges": SYSTEM_EDGES,
    }


@router.get("/source-tree")
def get_source_tree():
    """Returns safe repository project structure, excluding secrets and binaries."""
    root_dir = "."
    excluded_dirs = {
        ".git", ".pytest_cache", "__pycache__", "node_modules", "dist",
        "to be mrged and later should be deleted"
    }

    tree = []
    for dirpath, dirnames, filenames in os.walk(root_dir):
        dirnames[:] = [d for d in dirnames if d not in excluded_dirs]
        rel_dir = os.path.relpath(dirpath, root_dir)
        if any(part in excluded_dirs for part in rel_dir.split(os.sep)):
            continue

        for f in filenames:
            if f.endswith((".pyc", ".npz", ".tar.gz", ".git", ".env")):
                continue
            f_rel = os.path.normpath(os.path.join(rel_dir, f)).replace("\\", "/")
            if f_rel.startswith("./"):
                f_rel = f_rel[2:]
            tree.append({
                "path": f_rel,
                "name": f,
                "dir": rel_dir.replace("\\", "/"),
                "size": os.path.getsize(os.path.join(dirpath, f)),
            })

    return {"files": tree}


@router.get("/source-file")
def get_source_file(path: str = Query(..., description="Relative file path")):
    """Returns content of a source file safely. Strictly blocks any secret or binary access."""
    clean_path = os.path.normpath(path).replace("\\", "/")
    # Security guard: forbid access to sensitive files or path traversal
    forbidden_tokens = [".env", "node_modules", ".git", "..", "secrets", "key"]
    if any(token in clean_path.lower() for token in forbidden_tokens):
        raise HTTPException(status_code=403, detail="Access to specified file path is restricted")

    if not os.path.exists(clean_path) or not os.path.isfile(clean_path):
        raise HTTPException(status_code=404, detail=f"File {clean_path!r} not found")

    try:
        with open(clean_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read(50000)  # Capped for safety
        return {
            "path": clean_path,
            "content": content,
            "lines": len(content.splitlines()),
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error reading file: {exc}")


@router.post("/tests/run")
def run_tests(req: TestRunRequest):
    """Executes pytest asynchronously/synchronously and returns test outputs and counts."""
    target = req.test_path if req.test_path else "tests/"
    # Validate target for safety
    if ".." in target or target.startswith("/"):
        raise HTTPException(status_code=400, detail="Invalid test path")

    try:
        proc = subprocess.run(
            ["python", "-m", "pytest", target, "-q"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        return {
            "exit_code": proc.returncode,
            "success": proc.returncode == 0,
            "output": proc.stdout,
            "error": proc.stderr,
            "target": target,
        }
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Test execution timed out (exceeded 120s)")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Test execution failed: {exc}")
