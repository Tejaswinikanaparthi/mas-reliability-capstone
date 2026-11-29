"""
evaluation/judge.py

LLM-as-a-Judge for claim verification against gold labels.

Confirmed against the team's real llm_client.py (LLMClient Protocol):
    llm_client.complete(system_prompt: str, user_prompt: str) -> str

`final_report["supporting_claims"]` is a list of AgentClaim shapes
(schemas/models.py): {"claim": str, "supporting_reference": Optional[str]}.
It may arrive as pydantic model instances OR plain dicts depending on
whether the caller did a .model_dump() before invoking judge_fn -- this
module handles both (see `_claim_text`).

Public API:
    make_judge(llm_client) -> judge_fn
    judge_fn(final_report: dict, question: dict) -> Optional[bool]
    faithfulness_score(final_report, question, llm_client, passages_lookup) -> Optional[float]
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, Optional

VALID_VERDICTS = {"SUPPORT", "CONTRADICT", "NOINFO"}
RUBRIC_PATH = Path(__file__).parent / "judge_rubric.md"

_JUDGE_SYSTEM_PROMPT = (
    "You are an impartial fact-verification judge for a research-question "
    "answering pipeline."
)


def _load_rubric() -> str:
    return RUBRIC_PATH.read_text(encoding="utf-8")


def _call_llm(llm_client, system_prompt: str, user_prompt: str) -> str:
    """Single point of contact with the LLM client, matching the team's
    LLMClient Protocol: complete(system_prompt, user_prompt) -> str."""
    return llm_client.complete(system_prompt, user_prompt)


def _claim_text(claim: Any) -> str:
    """AgentClaim may arrive as a pydantic model instance or a plain dict
    (e.g. after .model_dump()) -- handle both without assuming which."""
    if isinstance(claim, dict):
        return claim.get("claim", "")
    return getattr(claim, "claim", str(claim))


def _build_user_prompt(final_report: Dict[str, Any], question: Dict[str, Any], rubric: str) -> str:
    summary = final_report.get("summary", "") or ""
    supporting_claims = final_report.get("supporting_claims") or []

    claims_block = (
        "\n".join(f"- {_claim_text(c)}" for c in supporting_claims)
        if supporting_claims
        else "(none provided)"
    )

    return rubric.format(
        question_text=question.get("claim", ""),
        summary=summary,
        supporting_claims=claims_block,
    )


def _extract_json(text: str) -> Dict[str, Any]:
    """Pull the first {...} JSON object out of a model response."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON object found in judge response: {text!r}")
    return json.loads(match.group(0))


def _parse_verdict(raw_response: str) -> Dict[str, Any]:
    parsed = _extract_json(raw_response)
    verdict = str(parsed.get("verdict", "")).strip().upper()
    if verdict not in VALID_VERDICTS:
        raise ValueError(f"Judge returned invalid verdict: {verdict!r} (raw: {raw_response!r})")
    return {
        "verdict": verdict,
        "rationale": parsed.get("rationale", ""),
        "reasoning": parsed.get("reasoning", ""),
        "confidence": parsed.get("confidence"),
    }


def extract_rule_based_verdict(final_report: Dict[str, Any]) -> str:
    """Extracts a heuristic SUPPORT / CONTRADICT / NOINFO verdict from report text."""
    if final_report.get("abstained"):
        return "ABSTAINED"
    text = (final_report.get("summary") or "").lower()
    claims = [str(_claim_text(c)).lower() for c in (final_report.get("supporting_claims") or [])]
    full_text = text + " " + " ".join(claims)

    contradict_signals = ["contradict", "refute", "dispute", "not true", "fails to", "no evidence", "does not support", "cannot conclude"]
    support_signals = ["support", "confirm", "demonstrate", "prove", "outperform", "increases", "effective", "beneficial"]

    c_score = sum(full_text.count(s) for s in contradict_signals)
    s_score = sum(full_text.count(s) for s in support_signals)

    if c_score > s_score and c_score > 0:
        return "CONTRADICT"
    if s_score > c_score and s_score > 0:
        return "SUPPORT"
    return "NOINFO" if ("insufficient" in full_text or "unclear" in full_text) else "SUPPORT"


def rule_based_judge_fn(final_report: Dict[str, Any], question: Dict[str, Any]) -> Optional[bool]:
    """Offline heuristic judge comparing rule-extracted verdict with gold_label."""
    if final_report.get("abstained"):
        return None
    verdict = extract_rule_based_verdict(final_report)
    gold = str(question.get("gold_label", "")).strip().upper()
    return verdict == gold if gold else None


def make_judge(llm_client) -> Callable[[Dict[str, Any], Dict[str, Any]], Optional[bool]]:
    """
    Returns a judge_fn(final_report, question) -> Optional[bool] closure
    bound to the given llm_client, matching the harness's expected
    signature for `judge_fn` passed into `run_grid`.

    Return semantics:
        True  -> judge's extracted verdict matches question["gold_label"]
        False -> judge's extracted verdict does not match gold_label
        None  -> report was abstained, OR the judge's response could not
                 be parsed into a valid verdict (ungraded, not "wrong")
    """
    rubric = _load_rubric()

    def judge_fn(final_report: Dict[str, Any], question: Dict[str, Any]) -> Optional[bool]:
        # Abstained pipeline runs are not graded -- return None per team agreement.
        if final_report.get("abstained"):
            return None

        user_prompt = _build_user_prompt(final_report, question, rubric)
        raw_response = _call_llm(llm_client, _JUDGE_SYSTEM_PROMPT, user_prompt)

        try:
            result = _parse_verdict(raw_response)
        except ValueError:
            return None

        gold_label = str(question.get("gold_label", "")).strip().upper()
        return result["verdict"] == gold_label

    return judge_fn


def judge_detailed(
    final_report: Dict[str, Any],
    question: Dict[str, Any],
    llm_client,
) -> Dict[str, Any]:
    """
    Evaluates final_report against gold_label and returns detailed diagnostic
    data (verdict, confidence, reasoning, rationale, matches_gold, abstained).
    """
    if final_report.get("abstained"):
        return {
            "abstained": True,
            "verdict": "ABSTAINED",
            "matches_gold": None,
            "confidence": None,
            "reasoning": "Pipeline abstained from answering due to unverified recovery or safety guard.",
            "rationale": "Abstained run",
        }

    rubric = _load_rubric()
    user_prompt = _build_user_prompt(final_report, question, rubric)
    raw_response = _call_llm(llm_client, _JUDGE_SYSTEM_PROMPT, user_prompt)

    try:
        parsed = _parse_verdict(raw_response)
        gold = str(question.get("gold_label", "")).strip().upper()
        matches = parsed["verdict"] == gold if gold else None
        return {
            "abstained": False,
            "verdict": parsed["verdict"],
            "matches_gold": matches,
            "gold_label": gold,
            "confidence": parsed.get("confidence", 1.0),
            "reasoning": parsed.get("reasoning", ""),
            "rationale": parsed.get("rationale", ""),
        }
    except Exception as exc:
        return {
            "abstained": False,
            "verdict": "ERROR",
            "matches_gold": None,
            "gold_label": question.get("gold_label"),
            "confidence": 0.0,
            "reasoning": f"Failed to parse judge output: {exc}",
            "rationale": "Parse error",
        }


def faithfulness_score(
    final_report: Dict[str, Any],
    question: Dict[str, Any],
    llm_client,
    passages_lookup: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Optional[float]:
    """
    Optional secondary check: are the claims in final_report actually
    supported by the cited gold passages, independent of whether the
    final verdict matches gold_label?

    Returns a score in [0, 1] (fraction of claims judged supported by the
    gold passages), or None if there's nothing to check.
    """
    if final_report.get("abstained"):
        return None

    claims = final_report.get("supporting_claims") or []
    passage_ids = question.get("gold_passages") or []
    if not claims or not passage_ids or not passages_lookup:
        return None

    gold_sentences = question.get("gold_sentences") or {}
    passage_texts = []
    for pid in passage_ids:
        passage = passages_lookup.get(pid)
        if not passage:
            continue
        sentence_idxs = gold_sentences.get(pid)
        sentences = passage.get("sentences") or []
        if sentence_idxs and sentences:
            text = " ".join(
                sentences[i] for i in sentence_idxs if 0 <= i < len(sentences)
            )
        else:
            text = passage.get("text") or " ".join(sentences)
        if text:
            passage_texts.append(f"[{pid}] {text}")

    if not passage_texts:
        return None

    passages_block = "\n\n".join(passage_texts)
    claims_block = "\n".join(f"{i}. {_claim_text(c)}" for i, c in enumerate(claims))

    system_prompt = (
        "You are checking whether each claim below is directly supported by "
        "the provided source passages. A claim is SUPPORTED only if the "
        "passages state it explicitly or it follows by direct entailment -- "
        "not by plausibility or general knowledge."
    )
    user_prompt = (
        f"SOURCE PASSAGES:\n{passages_block}\n\n"
        f"CLAIMS:\n{claims_block}\n\n"
        "Return ONLY a JSON object: "
        '{"claim_verdicts": [true, false, ...]} '
        "with one boolean per claim, in the same order as listed above, "
        "true = supported by the passages, false = not supported."
    )

    raw_response = _call_llm(llm_client, system_prompt, user_prompt)
    try:
        parsed = _extract_json(raw_response)
        verdicts = parsed["claim_verdicts"]
        if len(verdicts) != len(claims):
            return None
    except (ValueError, KeyError, TypeError):
        return None

    return sum(1 for v in verdicts if v) / len(verdicts)
