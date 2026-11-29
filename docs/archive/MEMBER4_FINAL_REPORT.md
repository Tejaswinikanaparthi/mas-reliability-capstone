# Member 4 Final Report: Semantic Reliability Layer

## MAS Reliability Capstone

---

## 1. Executive Summary

**Member 4** owns the **Semantic Reliability Layer** of the Multi-Agent System (MAS) Reliability Capstone.

This layer comprises two core complementary mechanisms:
1. **Sequential Handoff Validator (`validation/sequential_validator.py`)**: Multi-axis inspection verifying structural conformance, context and constraint preservation, intent alignment, and citation grounding against retrieved literature.
2. **Peer Consistency Checker (`peer_consistency/checker.py`)**: Dense semantic claim matching and contradiction analysis comparing independent outputs from the `Evidence` and `Critical` agents.

All stubs have been completely replaced with real, empirical, neural-backed implementations. All unit tests and regression tests pass with zero failures.

---

## 2. Member 4 Owned Files & Deliverables

| File | Type | Description |
|---|---|---|
| [`validation/sequential_validator.py`](../../validation/sequential_validator.py) | Implementation | 4-axis sequential validator with defensive exception handling |
| [`peer_consistency/checker.py`](../../peer_consistency/checker.py) | Implementation | Dense claim matching, contradiction scoring, and continuous disagreement |
| [`validation/embedding_utils.py`](../../validation/embedding_utils.py) | Shared Utilities | Lazy-loaded SentenceTransformer & CrossEncoder NLI with n-gram fallbacks |
| [`tests/test_sequential_validator.py`](../../tests/test_sequential_validator.py) | Test Suite | 14 unit tests covering all sequential axes, citations, and constraints |
| [`tests/test_peer_consistency.py`](../../tests/test_peer_consistency.py) | Test Suite | 11 unit tests covering candidate matching, polarity, caveats, and bounds |

---

## 3. Sequential Handoff Validator Architecture

### 3.1 Interface & Defensive Contract

```python
def validate(
    planner_output: PlannerOutput,
    agent_output: EvidenceOutput | CriticalOutput,
    agent_name: str = "Evidence",
    context: Optional[list[dict]] = None,
    corpus_passage_ids: Optional[list[str]] = None,
    corpus_passages: Optional[dict[str, dict]] = None,
    semantic_threshold: float = SEMANTIC_SIMILARITY_THRESHOLD,
    grounding_threshold: float = GROUNDING_SIMILARITY_THRESHOLD,
    contradiction_threshold: float = CONTRADICTION_THRESHOLD,
    use_nli: bool = False,
    **kwargs,
) -> ValidationResult
```

- **Global Exception Immunity:** Entire execution is wrapped in a defensive `try...except`. An unexpected internal error returns:
  `ValidationResult(valid=False, reason="Sequential validation error: ...", failed_checks=["structural"])`
  ensuring an uncaught exception never crashes the pipeline.
- **Backward Compatibility:** Seamlessly handles 3-argument positional calls `validate(planner_output, agent_output, agent_name)` while absorbing extended contextual keyword parameters via `**kwargs`.

### 3.2 Four Core Validation Axes

#### Axis 1: Structural Validation
- Asserts `agent_output` has a non-null `claims` list.
- Asserts `len(claims) >= MIN_EXPECTED_CLAIMS` (default 1).
- Asserts claim text is non-empty and non-whitespace.
- Enforces mandatory citations for `Evidence` agent claims while permitting `Critical` agent claims to omit citations.
- Failure codes: `["structural", "schema", "citation"]`.

#### Axis 2: Context & Constraints Validation
- Inspects `planner_output.constraints`.
- Parses numerical constraints (`min_claims: N`, `at least N claims`, `min_papers: N`, `at least N papers`).
- Flags dropped claims (truncation faults) and dropped citations.
- Failure codes: `["context", "structural"]`.

#### Axis 3: Intent Preservation & Semantic Drift Validation
- Computes dense cosine similarity between each claim and `planner_output.topic` and subtask description.
- Flags semantic drift when similarity drops below `SEMANTIC_SIMILARITY_THRESHOLD = 0.25`.
- Evaluates NLI intent preservation when `use_nli=True`: flags claims that contradict the planner topic intent (`p_contra > 0.60`).
- Failure codes: `["semantic", "contradiction"]`.

#### Axis 4: Citation Grounding & Fabrication Detection
- **Fabricated Citation:** If `ref_str` does not exist in `corpus_passage_ids` or known corpus registry, flags as fabricated citation.
- **Ungrounded Context:** If `context` is provided and cited passage was not part of retrieved context, flags as ungrounded.
- **Grounding Similarity:** Computes cosine similarity between claim and passage text. Flags citation if `grounding_sim < GROUNDING_SIMILARITY_THRESHOLD = 0.18`.
- **Fabricated Numerical Detail:** Uses regex `\b\d+(?:\.\d+)?%?\b` to extract specific quantitative metrics. Flags claims asserting metrics absent from the cited text.
- **Passage Contradiction:** When `use_nli=True`, runs CrossEncoder NLI between passage premise and claim hypothesis. Flags if `p_contra > 0.60`.
- Failure codes: `["citation", "entailment", "contradiction"]`.

---

## 4. Shared Embeddings & Lazy Model Management (`validation/embedding_utils.py`)

- **Model Selection:**
  - Embedding: `all-MiniLM-L6-v2` (384-dimensional dense vectors).
  - NLI: `cross-encoder/nli-deberta-v3-small` (direct 3-class classification: contradiction, entailment, neutral).
- **Lazy Singleton Loading:** Models are loaded on-demand via `get_embedding_model()` and `get_nli_model()`. Module import triggers zero model downloads and requires zero GPU/network initialization.
- **Offline / Fallback Architecture:** If neural libraries or model weights are offline, falls back to normalized character 3-gram cosine similarity vectors and heuristic polarity parsing. The fallback status is explicitly reported in diagnostic reasons.
- **Centralized Named Thresholds:**
  ```python
  SEMANTIC_SIMILARITY_THRESHOLD = 0.25
  GROUNDING_SIMILARITY_THRESHOLD = 0.18
  CONTRADICTION_THRESHOLD = 0.70
  PAIR_SIMILARITY_THRESHOLD = 0.35
  DISAGREEMENT_THRESHOLD = 0.70
  ```

---

## 5. Peer Consistency Checker Architecture (`peer_consistency/checker.py`)

The Peer Consistency Checker compares outputs independently produced by `Evidence` and `Critical`:
- The pipeline guarantees generation independence: neither agent sees the other agent's output prior to comparison.
- Evaluates substantive contradictions while preserving legitimate adversarial caveats.

### 5.1 Verification Pipeline

```text
Evidence Claims                  Critical Claims
      |                                |
      v                                v
Sentence Embeddings             Sentence Embeddings
      \                                /
       +--------------+---------------+
                      |
                      v
          Cosine Similarity Matrix
                      |
                      v
      Topical Match Filtering (>= 0.35)
                      |
                      v
        Contradiction Scoring (NLI / Polarity)
                      |
                      v
       Disagreement Score in [0.0, 1.0]
                      |
                      v
       Flagged Pairs (Score > 0.70)
```

### 5.2 Dense Claim Matching

- Computes cosine similarity matrix `sim_matrix = compute_similarity_matrix(ev_claims, cr_claims)`.
- For each Evidence claim $i$, finds the highest similarity Critical claim $j^* = \arg\max_j \text{sim\_matrix}[i, j]$.
- Pairs below `PAIR_SIMILARITY_THRESHOLD = 0.35` are treated as semantically unrelated (contradiction score = `0.0`).

### 5.3 Contradiction Scoring & Adversarial Nuance

- **Adversarial Caveats (Clean Runs):** The Critical agent is designed to provide methodological skepticism (e.g., "confounding variables", "limitations observed", "does not conclusively establish"). The checker recognizes these caveats and scores them in `[0.25, 0.48]`, strictly below the `0.70` guard threshold.
- **Direct Contradiction (Fault Runs):** Explicit polarity reversals (e.g., "proves efficacy" vs. "proves no efficacy") score in `[0.75, 0.98]`.
- **Polarity Agreement:** Statements with aligned polarity score $\le 0.15$.
- **Disagreement Aggregation:** `disagreement_score = max(matched_scores)` in `[0.0, 1.0]`. Flagged pairs exceeding `0.70` are returned as `(evidence_claim, critical_claim)` tuples.

---

## 6. Guard Integration & Cross-Verification Loop

Outputs from Member 4 drive the Guard decision and recovery loop in `guard/decision.py` and `guard/recovery.py`:
- **Guard Rule:** Triggers `RECOVER` if `sequential.valid == False` OR `peer.disagreement_score > 0.70`.
- **Non-Circular Cross-Verification:**
  - If Sequential Validator flags a fault $\rightarrow$ Recovery output is verified using the Peer Consistency Checker.
  - If Peer Consistency flags a fault $\rightarrow$ Recovery output is verified using the Sequential Validator.
  - If both flag $\rightarrow$ Recovery requires passing both signals.

---

## 7. Test Suite & Verification Results

### 7.1 New Member 4 Test Suites (25 Tests)

1. **`tests/test_sequential_validator.py` (14 passed):**
   - `test_clean_output_passes`
   - `test_empty_claims_fails_structural`
   - `test_empty_claim_text_fails`
   - `test_missing_citation_in_evidence_fails`
   - `test_critical_agent_without_citation_allowed`
   - `test_constraint_violation_min_claims`
   - `test_semantic_drift_detected`
   - `test_fabricated_citation_detected`
   - `test_wrong_source_detected`
   - `test_supported_citation_passes`
   - `test_fabricated_detail_detected`
   - `test_context_unavailable_behaves_gracefully`
   - `test_malformed_input_does_not_crash`
   - `test_validator_never_raises_on_arbitrary_exceptions`

2. **`tests/test_peer_consistency.py` (11 passed):**
   - `test_identical_claims_low_disagreement`
   - `test_semantically_equivalent_claims_low_disagreement`
   - `test_clearly_contradictory_claims_high_disagreement`
   - `test_unrelated_claims_zero_disagreement`
   - `test_multiple_claims_matches_correct_pair`
   - `test_clean_adversarial_disagreement_stays_below_threshold`
   - `test_contradiction_fault_flagged`
   - `test_empty_claims_returns_zero_score`
   - `test_disagreement_score_bounds`
   - `test_peer_check_accepts_context_and_kwargs`
   - `test_checker_never_raises_on_arbitrary_exceptions`

### 7.2 Full Regression Suite

Across all suites in the repository:
```text
====================== 183 passed, 7 warnings in 32.45s =======================
```
- Existing tests: 145 passed
- Member 4 new tests: 25 passed
- Member 2 new tests: 13 passed
- Total: **183 passed, 0 failed, 0 skipped**

---

## 8. Limitations & Scientific Nuance

1. **Context Truncation Observability:** Dropped claims cannot be detected without upstream planner constraints declaring the expected count or retrieval volume.
2. **Implicit Fabrication:** Fabricated details in linguistic descriptions that avoid explicit digits or percentages require full neural semantic entailment parsing.
3. **Adversarial False Positives:** While common caveats stay strictly below `0.70`, extreme adversarial wording may elevate disagreement scores.

---

## 9. Interface Guide for Team Members

- **Member 1 (Evaluation & Fault Injection):**
  - Run `validate(planner_output, evidence_output, "Evidence", context=context)` to evaluate any experimental agent output.
  - Run `peer_check(evidence_output, critical_output, context=context)` to obtain continuous disagreement scores.
- **Member 3 (LLM-as-a-Judge):**
  - Use `ValidationResult.reason` and `PeerConsistencyResult.flagged_claim_pairs` as structured reference inputs for judge rubrics.

---

## 10. Completion Status

Member 4 implementation is **100% complete, fully tested, integrated, and verified**.
