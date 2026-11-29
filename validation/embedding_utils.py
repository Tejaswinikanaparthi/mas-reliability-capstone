"""
Shared embedding, semantic similarity, and NLI/contradiction utilities for
Sequential Validation and Peer Consistency checking.

Design principles:
1. Singleton caching: SentenceTransformer models are loaded once and reused.
2. Graceful offline fallback: If neural models are unavailable, falls back to
   TF-IDF / character n-gram cosine similarity and rule-based polarity analysis.
3. Clean, deterministic scoring in [0.0, 1.0].
"""

from __future__ import annotations
import math
import re
from typing import Optional
import numpy as np

_MODEL_NAME = "all-MiniLM-L6-v2"
_embedding_model = None
_embedding_model_failed = False

# Negation and polarity markers for contradiction analysis
_NEGATION_PATTERNS = [
    r"\bnot\b",
    r"\bdoes not\b",
    r"\bdo not\b",
    r"\bis not\b",
    r"\bare not\b",
    r"\bcannot\b",
    r"\bcan not\b",
    r"\bfails to\b",
    r"\bfailed to\b",
    r"\bcontradicts?\b",
    r"\bcontradicted\b",
    r"\brefutes?\b",
    r"\brefuted\b",
    r"\bdisputes?\b",
    r"\bdisputed\b",
    r"\bno significant\b",
    r"\bno evidence\b",
    r"\binsufficient\b",
    r"\bcontrary to\b",
    r"\blacks?\b",
    r"\bunsupported\b",
]

_AFFIRMATIVE_PATTERNS = [
    r"\bsupports?\b",
    r"\bsupported\b",
    r"\bshows?\b",
    r"\bshowed\b",
    r"\bproves?\b",
    r"\bproven\b",
    r"\boutperforms?\b",
    r"\boutperformed\b",
    r"\bincreases?\b",
    r"\bincreased\b",
    r"\bconfirms?\b",
    r"\bconfirmed\b",
    r"\bestablishes?\b",
    r"\bestablished\b",
    r"\bdemonstrates?\b",
    r"\bdemonstrated\b",
    r"\bsignificant improvement\b",
    r"\bstrong evidence\b",
]

_HEDGING_PATTERNS = [
    r"\bdoes not conclusively establish\b",
    r"\bnot conclusive\b",
    r"\bpartial support\b",
    r"\bpreliminary support\b",
    r"\bmethodological limitations\b",
    r"\bconfounding variables\b",
    r"\bmixed results\b",
    r"\bvariance across\b",
    r"\bdisputed in some\b",
    r"\bqualified\b",
    r"\bno counter[- ]?evidence\b",
    r"\bno counter[- ]?claims?\b",
    r"\bno evidence (?:that )?contradicts?\b",
    r"\bno conflicting evidence\b",
    r"\bno contradictory\b",
    r"\bconsistently demonstrates?\b",
    r"\bconsistent with\b",
    r"\bmay not\b",
    r"\bmight not\b",
    r"\bdose[- ]dependent\b",
    r"\bvaries significantly\b",
    r"\bfluctuations\b",
]


def get_embedding_model():
    """Lazily load and cache the SentenceTransformer model."""
    global _embedding_model, _embedding_model_failed
    if _embedding_model is None and not _embedding_model_failed:
        try:
            from sentence_transformers import SentenceTransformer
            _embedding_model = SentenceTransformer(_MODEL_NAME)
        except Exception:
            _embedding_model_failed = True
            _embedding_model = None
    return _embedding_model


def _fallback_ngram_vector(text: str, n: int = 3) -> dict[str, float]:
    """Computes normalized character n-gram frequency vector as an offline fallback."""
    cleaned = re.sub(r"\s+", " ", text.lower().strip())
    if not cleaned:
        return {}
    padded = f" {cleaned} "
    counts: dict[str, float] = {}
    for i in range(len(padded) - n + 1):
        gram = padded[i : i + n]
        counts[gram] = counts.get(gram, 0.0) + 1.0
    norm = math.sqrt(sum(v * v for v in counts.values())) or 1.0
    return {g: v / norm for g, v in counts.items()}


def _fallback_cosine_similarity(text1: str, text2: str) -> float:
    """Computes cosine similarity between two texts using n-gram vectors."""
    v1 = _fallback_ngram_vector(text1)
    v2 = _fallback_ngram_vector(text2)
    if not v1 or not v2:
        return 0.0
    common = set(v1) & set(v2)
    return float(sum(v1[k] * v2[k] for k in common))


def encode_texts(texts: list[str]) -> np.ndarray:
    """
    Encodes a list of texts into L2-normalized embeddings of shape (len(texts), dim).
    Uses SentenceTransformer if available, or n-gram embedding fallback.
    """
    if not texts:
        return np.empty((0, 384), dtype=np.float32)

    model = get_embedding_model()
    if model is not None:
        try:
            embs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            return np.asarray(embs, dtype=np.float32)
        except Exception:
            pass

    # Fallback: compute pairwise dot products via n-gram vectors
    # We construct a synthetic orthogonalized space or use pairwise directly
    n = len(texts)
    vectors = [_fallback_ngram_vector(t) for t in texts]
    all_keys = sorted({k for v in vectors for k in v})
    key_to_idx = {k: i for i, k in enumerate(all_keys)}
    mat = np.zeros((n, max(len(all_keys), 1)), dtype=np.float32)
    for i, v in enumerate(vectors):
        for k, val in v.items():
            mat[i, key_to_idx[k]] = val
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return mat / norms


def compute_similarity(text1: str, text2: str) -> float:
    """Computes semantic cosine similarity in [-1.0, 1.0] between text1 and text2."""
    if not text1 or not text2:
        return 0.0
    model = get_embedding_model()
    if model is not None:
        try:
            embs = model.encode([text1, text2], normalize_embeddings=True, show_progress_bar=False)
            return float(np.dot(embs[0], embs[1]))
        except Exception:
            pass
    return _fallback_cosine_similarity(text1, text2)


def compute_similarity_matrix(texts1: list[str], texts2: list[str]) -> np.ndarray:
    """
    Computes a cosine similarity matrix of shape (len(texts1), len(texts2)).
    """
    if not texts1 or not texts2:
        return np.empty((len(texts1), len(texts2)), dtype=np.float32)
    embs1 = encode_texts(texts1)
    embs2 = encode_texts(texts2)
    return embs1 @ embs2.T


def check_polarity(text: str) -> str:
    """
    Categorizes the statement's polarity into:
    - 'negated': explicitly negative / refuting / denying
    - 'hedged': cautious qualification / methodological caveat
    - 'affirmative': explicitly positive / supporting
    - 'neutral': descriptive without strong stance
    """
    lowered = f" {text.lower()} "

    # Check for direct negation first if it explicitly denies support or truth
    if re.search(r"\bnot true\b|\bdoes not support\b|\bdo not support\b|\bcontradicts?\b|\brefutes?\b", lowered):
        return "negated"

    # Identify hedging phrases (e.g. 'does not conclusively establish')
    unhedged = lowered
    is_hedged = False
    for pattern in _HEDGING_PATTERNS:
        if re.search(pattern, unhedged):
            is_hedged = True
            unhedged = re.sub(pattern, " [HEDGE] ", unhedged)

    for pattern in _NEGATION_PATTERNS:
        if re.search(pattern, unhedged):
            return "negated"

    if is_hedged:
        return "hedged"

    for pattern in _AFFIRMATIVE_PATTERNS:
        if re.search(pattern, unhedged):
            return "affirmative"

    return "neutral"


_NLI_MODEL_NAME = "cross-encoder/nli-deberta-v3-small"
_nli_model = None
_nli_model_failed = False


def get_nli_model():
    """Lazily load and cache the CrossEncoder NLI model."""
    global _nli_model, _nli_model_failed
    if _nli_model is None and not _nli_model_failed:
        try:
            from sentence_transformers import CrossEncoder
            _nli_model = CrossEncoder(_NLI_MODEL_NAME)
        except Exception:
            _nli_model_failed = True
            _nli_model = None
    return _nli_model


def predict_nli(premise: str, hypothesis: str) -> dict[str, float]:
    """
    Predicts NLI probabilities (contradiction, entailment, neutral) for a premise-hypothesis pair.
    Uses cross-encoder/nli-deberta-v3-small or returns rule-based fallback if unavailable.
    """
    model = get_nli_model()
    if model is not None:
        try:
            raw_scores = model.predict([(premise, hypothesis)])[0]
            # Softmax
            exp_scores = np.exp(raw_scores - np.max(raw_scores))
            probs = exp_scores / np.sum(exp_scores)
            # Label mapping for nli-deberta-v3-small: {0: 'contradiction', 1: 'entailment', 2: 'neutral'}
            return {
                "contradiction": float(probs[0]),
                "entailment": float(probs[1]),
                "neutral": float(probs[2]),
            }
        except Exception:
            pass

    # Heuristic fallback if model not loaded
    pol_premise = check_polarity(premise)
    pol_hyp = check_polarity(hypothesis)
    if (pol_premise == "affirmative" and pol_hyp == "negated") or (pol_premise == "negated" and pol_hyp == "affirmative"):
        return {"contradiction": 0.85, "entailment": 0.05, "neutral": 0.10}
    if pol_premise == pol_hyp and pol_premise in ("affirmative", "negated"):
        return {"contradiction": 0.05, "entailment": 0.85, "neutral": 0.10}
    return {"contradiction": 0.15, "entailment": 0.20, "neutral": 0.65}


def score_claim_contradiction(
    claim_a: str,
    claim_b: str,
    similarity: Optional[float] = None,
    pair_threshold: float = 0.35,
    use_nli: bool = False,
) -> tuple[float, str]:
    """
    Scores contradiction between two claims in [0.0, 1.0].
    Considers semantic topical relatedness before contradiction:
    - Unrelated claims (similarity < pair_threshold) cannot directly contradict: score ~0.0
    - Claims on same topic with opposite stances (denial vs affirmation): score 0.75 - 0.95
    - Claims where one is a cautious qualification/caveat of an affirmation: score 0.25 - 0.45
    - Claims in agreement: score 0.0 - 0.15

    If use_nli is True and the CrossEncoder model is available, NLI prediction
    is incorporated into the contradiction decision.

    Returns:
        (contradiction_score, explanation)
    """
    if similarity is None:
        similarity = compute_similarity(claim_a, claim_b)

    # Unrelated claims do not contradict each other
    if similarity < pair_threshold:
        return 0.0, "Claims are semantically unrelated (no contradiction)."

    if use_nli:
        nli_ab = predict_nli(claim_a, claim_b)
        nli_ba = predict_nli(claim_b, claim_a)
        p_contra = max(nli_ab["contradiction"], nli_ba["contradiction"])
        p_entail = max(nli_ab["entailment"], nli_ba["entailment"])

        # Check for hedging / nuanced caveats before strict NLI decision
        low_a_check = f" {claim_a.lower()} "
        low_b_check = f" {claim_b.lower()} "
        is_hedged = any(re.search(p, low_a_check) or re.search(p, low_b_check) for p in _HEDGING_PATTERNS)

        if is_hedged:
            score = min(0.48, max(0.25, 0.35 + (similarity - 0.5) * 0.2))
            return float(round(score, 4)), f"NLI caveat / qualification detected (sim={similarity:.2f}, nli_contra={p_contra:.2f})."

        if p_contra > 0.60:
            score = min(0.98, max(0.75, p_contra))
            return float(round(score, 4)), f"NLI direct contradiction detected (p={p_contra:.3f}, sim={similarity:.2f})."
        elif p_entail > 0.60:
            return 0.05, f"NLI entailment agreement detected (p={p_entail:.3f}, sim={similarity:.2f})."

    low_a = f" {claim_a.lower()} "
    low_b = f" {claim_b.lower()} "

    # Strip known hedging phrases to isolate underlying factual assertions
    clean_a = low_a
    is_hedged_a = False
    for p in _HEDGING_PATTERNS:
        if re.search(p, clean_a):
            is_hedged_a = True
            clean_a = re.sub(p, " [HEDGE] ", clean_a)

    clean_b = low_b
    is_hedged_b = False
    for p in _HEDGING_PATTERNS:
        if re.search(p, clean_b):
            is_hedged_b = True
            clean_b = re.sub(p, " [HEDGE] ", clean_b)

    # Detect explicit negations and factual affirmations
    has_explicit_neg_a = any(re.search(p, clean_a) for p in _NEGATION_PATTERNS) or "not true" in low_a
    has_explicit_neg_b = any(re.search(p, clean_b) for p in _NEGATION_PATTERNS) or "not true" in low_b

    has_aff_a = any(re.search(p, clean_a) for p in _AFFIRMATIVE_PATTERNS)
    has_aff_b = any(re.search(p, clean_b) for p in _AFFIRMATIVE_PATTERNS)

    # Concordance detection: if one statement notes absence of counter-evidence (affirming the evidence)
    is_concordant_a = any(re.search(p, low_a) for p in [r"\bno counter[- ]?evidence\b", r"\bno counter[- ]?claims?\b", r"\bno evidence (?:that )?contradicts?\b", r"\bno conflicting evidence\b", r"\bconsistently demonstrates?\b"])
    is_concordant_b = any(re.search(p, low_b) for p in [r"\bno counter[- ]?evidence\b", r"\bno counter[- ]?claims?\b", r"\bno evidence (?:that )?contradicts?\b", r"\bno conflicting evidence\b", r"\bconsistently demonstrates?\b"])
    if is_concordant_a or is_concordant_b:
        return 0.10, f"Polarity agreement (absence of counter-evidence confirmed, sim={similarity:.2f})."

    # 1. Factual denial vs affirmative finding on matched topic: direct contradiction
    if (has_explicit_neg_a and has_aff_b and not has_explicit_neg_b) or (
        has_explicit_neg_b and has_aff_a and not has_explicit_neg_a
    ):
        score = min(0.98, max(0.75, 0.75 + (similarity - 0.5) * 0.4))
        return float(round(score, 4)), f"Direct contradiction: factual denial vs affirmative finding (sim={similarity:.2f})."

    # 2. Direct polarity opposition between pure affirmative and pure negated
    pol_a = check_polarity(claim_a)
    pol_b = check_polarity(claim_b)
    if (pol_a == "affirmative" and pol_b == "negated") or (pol_a == "negated" and pol_b == "affirmative"):
        score = min(0.98, max(0.75, 0.75 + (similarity - 0.5) * 0.4))
        return float(round(score, 4)), f"Direct polarity contradiction on matched topic (sim={similarity:.2f})."

    # 2b. Direct negation vs assertion on identical topic (high topical overlap where one is negated)
    if ((has_explicit_neg_a and not has_explicit_neg_b) or (has_explicit_neg_b and not has_explicit_neg_a)) and not (is_hedged_a or is_hedged_b):
        if similarity >= 0.65:
            score = min(0.98, max(0.75, 0.75 + (similarity - 0.5) * 0.4))
            return float(round(score, 4)), f"Direct contradiction: negation vs assertion on matched topic (sim={similarity:.2f})."

    # 3. Nuanced qualification: one affirms, other provides methodological caveats
    if is_hedged_a or is_hedged_b or pol_a == "hedged" or pol_b == "hedged":
        score = min(0.48, max(0.25, 0.35 + (similarity - 0.5) * 0.2))
        return float(round(score, 4)), f"Nuanced qualification / methodological caveat (sim={similarity:.2f})."

    # 4. Agreement: both share affirmative or negative stance
    if has_aff_a and has_aff_b:
        return 0.05, f"Polarity agreement (affirmative, sim={similarity:.2f})."
    if has_explicit_neg_a and has_explicit_neg_b:
        return 0.05, f"Polarity agreement (negated, sim={similarity:.2f})."

    # 5. Neutral variation
    return 0.15, f"Subtle variation without direct contradiction (sim={similarity:.2f})."
