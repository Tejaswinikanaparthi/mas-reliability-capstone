"""
api/routes/judge.py - LLM-as-a-Judge and Judge Reliability evaluation endpoints.
"""

from __future__ import annotations
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from evaluation.judge import judge_detailed, faithfulness_score, make_judge
from evaluation.judge_reliability import (
    accuracy,
    repeated_run_agreement,
    cross_judge_agreement,
    position_bias_test,
    self_preference_bias_test,
)
from llm.factory import get_llm_client
from api.service import get_cached_dataset

router = APIRouter()


class JudgeRequest(BaseModel):
    summary: str = Field(..., description="Synthesis summary from final report")
    supporting_claims: List[str] = Field(default_factory=list)
    question: str = Field(..., description="Research question or claim")
    gold_label: Optional[str] = Field(None, description="Gold label (SUPPORT, CONTRADICT, NOINFO)")
    provider: str = Field("mock")
    model: Optional[str] = Field(None)


class ReliabilityRequest(BaseModel):
    provider: str = Field("mock")
    n_samples: int = Field(10, ge=2, le=50)


@router.post("/judge")
def run_judge(req: JudgeRequest):
    """Evaluates a synthesized answer against a question and gold label using LLM Judge."""
    dataset = get_cached_dataset()
    passages_lookup = dataset["passages"]

    # Match question in dataset if available
    q_dict = next(
        (q for q in dataset["questions"] if q["claim"] == req.question or q["qid"] == req.question),
        {
            "claim": req.question,
            "gold_label": req.gold_label,
            "gold_passages": [],
            "gold_sentences": {},
        },
    )
    if req.gold_label:
        q_dict["gold_label"] = req.gold_label

    llm = get_llm_client(provider=req.provider, model=req.model)
    report_dict = {
        "summary": req.summary,
        "supporting_claims": [{"claim": c} for c in req.supporting_claims],
        "abstained": False,
    }

    details = judge_detailed(report_dict, q_dict, llm)
    faith = faithfulness_score(report_dict, q_dict, llm, passages_lookup)

    return {
        "judge_result": details,
        "faithfulness_score": faith,
        "question": q_dict,
        "report": report_dict,
    }


@router.post("/judge/reliability")
def evaluate_judge_reliability(req: ReliabilityRequest):
    """Runs meta-evaluation on judge stability, agreement, and position bias."""
    dataset = get_cached_dataset()
    questions = dataset["questions"][: req.n_samples]

    llm_a = get_llm_client(provider=req.provider, seed=42)
    judge_a = make_judge(llm_a)

    reports = []
    for q in questions:
        reports.append({
            "summary": f"Findings indicate that {q['claim']}.",
            "supporting_claims": [
                {"claim": f"Primary literature substantiates {q['claim']}."},
                {"claim": f"Secondary benchmark analysis corroborates {q['claim']}."},
            ],
            "abstained": False,
        })

    acc_metrics = accuracy(judge_a, reports, questions)
    repeat_metrics = repeated_run_agreement(judge_a, reports, questions, n_runs=2)
    pos_bias = position_bias_test(judge_a, reports, questions)

    # Cross-judge comparison with an alternate seeded judge
    llm_b = get_llm_client(provider=req.provider, seed=123)
    judge_b = make_judge(llm_b)
    cross_metrics = cross_judge_agreement(judge_a, judge_b, reports, questions)

    # Self-preference bias comparison
    self_pref = self_preference_bias_test(judge_a, reports, reports, questions)

    return {
        "accuracy": acc_metrics,
        "repeated_run_agreement": repeat_metrics,
        "cross_judge_agreement": cross_metrics,
        "position_bias": pos_bias,
        "self_preference_bias": self_pref,
        "n_evaluated": len(questions),
    }
