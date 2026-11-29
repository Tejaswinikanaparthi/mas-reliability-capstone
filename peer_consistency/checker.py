"""
OWNER: Person B

Peer-Consistency Checker.
Compares Evidence's and Critical's independently produced claims to score
substantive disagreement and detect handoff contradictions.

Methodology:
  1. Candidate matching: Encodes claims via dense embeddings (all-MiniLM-L6-v2)
     to identify semantically related claim pairs (similarity >= PAIR_SIMILARITY_THRESHOLD).
     Avoids naive O(N^2) comparison of unrelated statements.
  2. Contradiction scoring: Evaluates semantic polarity divergence and negation
     markers on matched pairs.
  3. Disagreement aggregation: Calculates disagreement_score in [0.0, 1.0]
     and flags claim pairs exceeding DISAGREEMENT_THRESHOLD (0.70).

CONTRACT: check(...) must always return a PeerConsistencyResult.
Never raise an uncaught exception here.
"""

from __future__ import annotations
from typing import Optional
from schemas.models import PeerConsistencyResult, EvidenceOutput, CriticalOutput
from validation.embedding_utils import (
    compute_similarity_matrix,
    score_claim_contradiction,
)

# Configurable thresholds
PAIR_SIMILARITY_THRESHOLD = 0.35   # Minimum similarity to consider claims on the same topic
DISAGREEMENT_THRESHOLD = 0.70      # Threshold matching guard/decision.py


def check(
    evidence_output: EvidenceOutput,
    critical_output: CriticalOutput,
    context: Optional[list[dict]] = None,
    pair_similarity_threshold: float = PAIR_SIMILARITY_THRESHOLD,
    disagreement_threshold: float = DISAGREEMENT_THRESHOLD,
    use_nli: bool = False,
    include_debug: bool = False,
    **kwargs,
) -> PeerConsistencyResult:
    """
    Compares Evidence claims and Critical claims, scores contradiction on
    matched topic pairs, and returns a PeerConsistencyResult.

    Args:
        evidence_output: Evidence claims with supporting citations.
        critical_output: Critical claims with caveats and challenges.
        context: Optional list of retrieved passage dicts.
        pair_similarity_threshold: Threshold to match candidate claim pairs.
        disagreement_threshold: Cutoff above which a pair is flagged as contradictory.
        use_nli: Whether to evaluate contradiction using the NLI CrossEncoder.
        include_debug: Whether to populate debug_info with diagnostic pair details.
        **kwargs: Extra parameters absorbed gracefully for backward compatibility.

    Returns:
        PeerConsistencyResult(disagreement_score, flagged_claim_pairs, debug_info)
    """
    try:
        # Backward compatibility if 3rd positional arg was pair_similarity_threshold
        if isinstance(context, (int, float)):
            pair_similarity_threshold = float(context)
            context = kwargs.get("context", None)
        ev_claims = [
            c.claim.strip()
            for c in getattr(evidence_output, "claims", [])
            if hasattr(c, "claim") and c.claim and c.claim.strip()
        ]
        cr_claims = [
            c.claim.strip()
            for c in getattr(critical_output, "claims", [])
            if hasattr(c, "claim") and c.claim and c.claim.strip()
        ]

        # If either agent produced no claims, peer comparison is impossible
        if not ev_claims or not cr_claims:
            return PeerConsistencyResult(
                disagreement_score=0.0,
                flagged_claim_pairs=[],
                debug_info=[] if include_debug else None,
            )

        # Compute semantic similarity matrix between all evidence and critical claims
        sim_matrix = compute_similarity_matrix(ev_claims, cr_claims)

        matched_scores: list[float] = []
        flagged_pairs: list[tuple[str, str]] = []
        debug_records: list[dict] = []

        # Find best-matched candidate pairs
        for i, ev_text in enumerate(ev_claims):
            best_j = int(sim_matrix[i].argmax())
            best_sim = float(sim_matrix[i, best_j])

            if best_sim >= pair_similarity_threshold:
                cr_text = cr_claims[best_j]
                contra_score, explanation = score_claim_contradiction(
                    ev_text,
                    cr_text,
                    similarity=best_sim,
                    pair_threshold=pair_similarity_threshold,
                    use_nli=use_nli,
                )
                matched_scores.append(contra_score)

                if contra_score > disagreement_threshold:
                    flagged_pairs.append((ev_text, cr_text))
                    classification = "contradiction"
                elif contra_score > 0.20:
                    classification = "caveat"
                else:
                    classification = "agreement"

                if include_debug:
                    debug_records.append({
                        "evidence_claim": ev_text,
                        "critical_claim": cr_text,
                        "similarity": round(best_sim, 4),
                        "contradiction_score": round(contra_score, 4),
                        "classification": classification,
                        "explanation": explanation,
                    })
            elif include_debug:
                debug_records.append({
                    "evidence_claim": ev_text,
                    "critical_claim": cr_claims[best_j] if cr_claims else "",
                    "similarity": round(best_sim, 4),
                    "contradiction_score": 0.0,
                    "classification": "unrelated",
                    "explanation": f"Similarity below pair threshold ({pair_similarity_threshold}).",
                })

        # Overall disagreement score
        if matched_scores:
            disagreement_score = max(matched_scores)
        else:
            # Unrelated claims across agents do not indicate contradiction
            disagreement_score = 0.0

        return PeerConsistencyResult(
            disagreement_score=float(round(disagreement_score, 4)),
            flagged_claim_pairs=flagged_pairs,
            debug_info=debug_records if include_debug else None,
        )

    except Exception:
        # Contract: Never crash the pipeline
        return PeerConsistencyResult(
            disagreement_score=0.0,
            flagged_claim_pairs=[],
            debug_info=[] if include_debug else None,
        )
