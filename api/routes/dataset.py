"""
api/routes/dataset.py - SciFact benchmark dataset exploration and passage lookup.
"""

from __future__ import annotations
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from api.service import get_cached_dataset

router = APIRouter()


@router.get("/dataset/questions")
def list_questions(
    limit: int = Query(20, ge=1, le=200),
    offset: int = Query(0, ge=0),
    split: Optional[str] = Query(None, description="'tune' or 'eval'"),
    label: Optional[str] = Query(None, description="SUPPORT, CONTRADICT, or NOINFO"),
    search: Optional[str] = Query(None, description="Search claim text"),
):
    """Lists SciFact benchmark questions with filtering and pagination."""
    dataset = get_cached_dataset()
    questions = dataset.get("questions", [])

    filtered = questions
    if split:
        filtered = [q for q in filtered if q.get("split") == split]
    if label:
        filtered = [q for q in filtered if q.get("gold_label") == label.upper()]
    if search:
        s_lower = search.lower()
        filtered = [q for q in filtered if s_lower in q.get("claim", "").lower()]

    total = len(filtered)
    paginated = filtered[offset : offset + limit]

    return {
        "questions": paginated,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/dataset/questions/{qid}")
def get_question(qid: str):
    """Returns a specific SciFact question with its gold evidence passages and sentences."""
    dataset = get_cached_dataset()
    questions = dataset.get("questions", [])
    q = next((item for item in questions if item["qid"] == qid), None)
    if not q:
        raise HTTPException(status_code=404, detail=f"Question {qid!r} not found")

    passages = dataset.get("passages", {})
    gold_passages_data = []
    for pid in q.get("gold_passages", []):
        if pid in passages:
            gold_passages_data.append(passages[pid])

    return {
        "question": q,
        "gold_passages_content": gold_passages_data,
    }


@router.get("/dataset/passages/{pid}")
def get_passage(pid: str):
    """Fetches a specific corpus passage by ID (e.g. D31715828)."""
    dataset = get_cached_dataset()
    passages = dataset.get("passages", {})
    if pid not in passages:
        raise HTTPException(status_code=404, detail=f"Passage {pid!r} not found in corpus")
    return passages[pid]


@router.get("/dataset/stats")
def get_dataset_stats():
    """Returns dataset counts, splits, and schema metadata."""
    dataset = get_cached_dataset()
    info = dataset.get("info", {})
    return {
        "info": info,
        "total_questions": len(dataset.get("questions", [])),
        "total_corpus": len(dataset.get("corpus", [])),
        "counts": info.get("counts", {}),
        "label_definitions": info.get("label_definitions", {}),
    }
