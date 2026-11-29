"""
api/routes/evaluation.py - Evaluation harness metrics, A/B/C comparisons, and statistical tests.
"""

from __future__ import annotations
import json
import os
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from evaluation.harness import compute_metrics, load_rows, run_grid, sample_questions
from api.service import get_cached_dataset, get_cached_index

router = APIRouter()


class EvaluateRunRequest(BaseModel):
    n_questions: int = Field(5, ge=1, le=50)
    split: str = Field("eval", description="'tune', 'eval', or 'all'")
    seeds: List[int] = Field(default_factory=lambda: [42])
    conditions: List[str] = Field(default_factory=lambda: ["A_baseline", "B_sequential_only", "C_proposed"])
    use_nli: bool = Field(False)


@router.get("/metrics")
def get_evaluation_metrics(
    source: str = Query("results/phase3_grid_20q.jsonl", description="Path to evaluation JSONL results file"),
):
    """Calculates condition metrics, 95% Wilson confidence intervals, and McNemar test."""
    candidate_paths = [
        source,
        "results/phase3_grid_20q.jsonl",
        "results/run.jsonl",
        "results/phase3_small_test.jsonl",
        "logs/runs.jsonl",
    ]

    chosen_path = None
    for p in candidate_paths:
        if os.path.exists(p):
            chosen_path = p
            break

    if not chosen_path:
        raise HTTPException(
            status_code=404,
            detail="No evaluation results files found in results/ or logs/."
        )

    rows = load_rows(chosen_path)
    if not rows:
        return {"source_file": chosen_path, "metrics": {}, "total_rows": 0}

    metrics = compute_metrics(rows)

    return {
        "source_file": chosen_path,
        "total_rows": len(rows),
        "metrics": metrics,
    }


@router.post("/evaluate")
def run_evaluation_experiment(req: EvaluateRunRequest):
    """Runs the Member 1 evaluation harness over sampled benchmark questions."""
    dataset = get_cached_dataset()
    index = get_cached_index()
    corpus_pids = [p["passage_id"] for p in dataset["corpus"]]

    sampled = sample_questions(
        dataset["questions"],
        split=req.split,
        n=req.n_questions,
        seed=req.seeds[0] if req.seeds else 42,
    )

    out_file = os.path.join("results", "api_eval_run.jsonl")
    os.makedirs("results", exist_ok=True)

    new_runs = run_grid(
        questions=sampled,
        out_path=out_file,
        conditions=tuple(req.conditions),
        seeds=tuple(req.seeds),
        retrieval_index=index,
        corpus_passage_ids=corpus_pids,
        use_nli=req.use_nli,
        progress_every=10,
    )

    rows = load_rows(out_file)
    metrics = compute_metrics(rows)

    return {
        "status": "completed",
        "new_runs_executed": new_runs,
        "total_runs_in_file": len(rows),
        "output_file": out_file,
        "metrics": metrics,
    }


@router.get("/evaluation/final-results")
def get_final_evaluation_results():
    """Returns the complete content of results/FINAL_RESULTS.md along with attribution, mcnemar, and peer metrics."""
    md_path = os.path.join("results", "FINAL_RESULTS.md")
    content = ""
    if os.path.exists(md_path):
        with open(md_path, "r", encoding="utf-8") as f:
            content = f.read()

    def _read_json_safe(name: str):
        path = os.path.join("results", name)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return None
        return None

    return {
        "markdown": content,
        "attribution": _read_json_safe("attribution.json"),
        "mcnemar": _read_json_safe("mcnemar.json"),
        "peer_analysis": _read_json_safe("peer_analysis.json"),
        "metrics": _read_json_safe("metrics.json"),
    }

