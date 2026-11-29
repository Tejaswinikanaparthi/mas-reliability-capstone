# Member 2 & Member 4 Implementation Architecture

## MAS Reliability Capstone

---

## 1. Overview & System Context

This document provides a comprehensive technical reference for the modules owned and implemented by **Member 4** (Semantic Reliability Layer: Sequential Validator & Peer Consistency Checker) and **Member 2** (Runtime Monitoring, Trace Reconstruction, and Failure Attribution Layer).

### System Dataflow & Verification Topology

```text
Research Question
       |
       v
    Planner Agent (Decomposition & Subtasks)
       |
       +--------------------+--------------------+
       |                                         |
       v                                         v
   Evidence Agent                          Critical Agent
(Independent Claims + Citations)         (Independent Claims + Caveats)
       |                                         |
       +--------------------+--------------------+
                            |
                            v
                  Handoff Verification
                 /                     \
                /                       \
   Sequential Validator             Peer Consistency
   - Structural conformance         - Dense claim matching
   - Context / Constraints          - Contradiction scoring
   - Intent preservation            - Adversarial nuance preservation
   - Citation grounding             - Continuous disagreement [0, 1]
                \                       /
                 \                     /
                  +---------+---------+
                            |
                            v
                      Handoff Guard
                (ALLOW / RECOVER / ABSTAIN)
                            |
                   +--------+--------+
                   |                 |
                (RECOVER)         (ALLOW)
                   |                 |
                   v                 v
           Recovery Loop     Synthesis (Planner)
                   |                 |
                   +--------+--------+
                            |
                            v
                    Runtime Monitoring
           (Trace Logging -> Attribution -> Latency)
```

---

## 2. Member 4: Semantic Reliability Layer

### 2.1 Sequential Validator (`validation/sequential_validator.py`)

The Sequential Handoff Validator validates intermediate agent outputs against upstream contracts and retrieved context across four primary axes.

#### Core Contract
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
* **Exception Immunity:** Wrapped in global defensive exception handling. Any unexpected internal failure returns `ValidationResult(valid=False, reason="...", failed_checks=["structural"])` rather than crashing the pipeline.
* **Backward Compatibility:** Seamlessly supports 3-argument calls `validate(planner_output, agent_output, agent_name)` as well as extended contextual calls with keyword parameters.

#### Four Validation Axes

1. **Structural Validation:**
   - Verifies `agent_output` is a valid model with a non-null `claims` list.
   - Asserts `len(claims) >= MIN_EXPECTED_CLAIMS` (default 1).
   - Verifies claim text is non-empty and non-whitespace.
   - Enforces mandatory citations for `Evidence` agent outputs while permitting `Critical` outputs to omit citations.
   - Failure codes: `["structural", "schema", "citation"]`.

2. **Context & Constraints Validation:**
   - Evaluates `planner_output.constraints` against produced outputs.
   - Structured regex parsing detects required claims (`min_claims: N`, `at least N claims`) and required distinct paper citations (`min_papers: N`, `at least N papers`).
   - Asserts context preservation against truncation faults.
   - Failure codes: `["context", "structural"]`.

3. **Intent Preservation & Semantic Validation:**
   - Uses dense sentence embeddings (`all-MiniLM-L6-v2`) via `compute_similarity`.
   - Computes cosine similarity between each claim and `planner_output.topic` and subtasks.
   - Flags semantic drift if `best_sim < semantic_threshold` (default 0.25).
   - When `use_nli=True`, runs NLI (`cross-encoder/nli-deberta-v3-small`) to verify claim does not contradict the planner topic intent (`p_contra > 0.60`).
   - Failure codes: `["semantic", "contradiction"]`.

4. **Citation Grounding & Fabrication Detection:**
   - When `context` or `corpus_passage_ids` are available:
     - Verifies citation existence: flags references missing from the known corpus as fabricated citations.
     - Locates cited passage text in `context` or `corpus_passages`.
     - Flags ungrounded sources if cited passage is outside retrieved context.
     - Computes grounding similarity: `grounding_sim = compute_similarity(claim_text, p_text)`. Flags citation if `grounding_sim < grounding_threshold` (default 0.18).
     - Detects fabricated detail: regex extraction of quantitative numbers and percentages (`\b\d+(?:\.\d+)?%?\b`). Flags claims containing significant unsupported metrics absent from cited text.
     - Detects source contradiction: when `use_nli=True`, checks if cited passage contradicts the claim (`p_contra > 0.60`).
   - Failure codes: `["citation", "entailment", "contradiction"]`.

### 2.2 Peer Consistency Checker (`peer_consistency/checker.py`)

The Peer Consistency Checker compares independent outputs from the `Evidence` and `Critical` agents to detect contradictions without penalizing valid adversarial caveats.

#### Core Contract
```python
def check(
    evidence_output: EvidenceOutput,
    critical_output: CriticalOutput,
    context: Optional[list[dict]] = None,
    pair_similarity_threshold: float = PAIR_SIMILARITY_THRESHOLD,
    disagreement_threshold: float = DISAGREEMENT_THRESHOLD,
    use_nli: bool = False,
    include_debug: bool = False,
    **kwargs,
) -> PeerConsistencyResult
```

#### Algorithm

1. **Claim Extraction:** Extracts non-empty claim texts from `evidence_output` and `critical_output`. If either is empty, returns `PeerConsistencyResult(disagreement_score=0.0)`.
2. **Dense Candidate Matching:** Computes a full cosine similarity matrix `sim_matrix = compute_similarity_matrix(ev_claims, cr_claims)`. For each Evidence claim, identifies the closest Critical claim.
3. **Topical Filtering:** Pairs with `best_sim < pair_similarity_threshold` (default 0.35) are classified as semantically unrelated and assigned a contradiction score of 0.0.
4. **Contradiction Scoring (`score_claim_contradiction`):**
   - **Direct Contradiction:** Stance reversal (affirmative vs. negated or explicit factual denial) produces high disagreement in `[0.75, 0.98]`.
   - **Nuanced Qualification / Adversarial Caveats:** Methodological caveats (e.g., "confounding variables", "methodological limitations", "does not conclusively establish") produce calibrated moderate disagreement in `[0.25, 0.48]`, strictly remaining below the guard intervention threshold (0.70).
   - **Agreement:** Claims sharing stance/polarity produce low disagreement `[0.0, 0.15]`.
   - **NLI Enhancement:** When `use_nli=True`, CrossEncoder contradiction probability `p_contra` directly scales the disagreement score.
5. **Score Aggregation:** `disagreement_score = max(matched_scores)` in `[0.0, 1.0]`. Flagged pairs exceeding `disagreement_threshold` (0.70) are returned as `(evidence_claim, critical_claim)` tuples.

### 2.3 Shared Embedding & NLI Utilities (`validation/embedding_utils.py`)

- **Lazy Singleton Loading:** `get_embedding_model()` and `get_nli_model()` instantiate models on first use, preventing network or GPU overhead on import.
- **Graceful Offline Fallback:** If neural weights are inaccessible or offline, computes character n-gram cosine similarities and rule-based polarity heuristics deterministically.
- **Documented Thresholds:**
  - `SEMANTIC_SIMILARITY_THRESHOLD = 0.25`
  - `GROUNDING_SIMILARITY_THRESHOLD = 0.18`
  - `CONTRADICTION_THRESHOLD = 0.70`
  - `PAIR_SIMILARITY_THRESHOLD = 0.35`
  - `DISAGREEMENT_THRESHOLD = 0.70`

---

## 3. Member 2: Runtime Monitoring & Attribution Subsystem

### 3.1 Trace Architecture (`monitoring/trace.py`)

Parses and reconstructs execution traces from `logs/messages.jsonl` into domain-specific objects.

- **`TraceMessage`:** Encapsulates `run_id`, `timestamp` (ISO string and parsed `datetime`), `sender`, `receiver`, `round`, and `content`.
- **`ExecutionTrace`:** Represents a complete run.
  - Sorting: Guarantees strict chronological ordering by message timestamp.
  - Accessors: `.planner_output`, `.retrieval_output`, `.evidence_output`, `.critical_output`, `.validator_result`, `.peer_result`, `.guard_decision`, `.recovery_events`, `.synthesis_output`.
  - Diagnostics: `.start_time`, `.end_time`, `.duration_seconds`, `.reconstruct_sequence()`, `.summary()`.
- **`load_traces(log_path, run_id=None)`:** Safely parses JSONL files, tolerating malformed or empty lines without raising exceptions. Groups records by `run_id`.
- **`parse_trace_from_messages(messages, run_id=None)`:** In-memory builder for unit testing without disk I/O.

### 3.2 Failure Localization & Attribution (`monitoring/attribution.py`)

Localizes the origin of a detected failure strictly through trace signal inference without ground-truth leakage.

```python
def localize(trace: ExecutionTrace) -> dict:
    ...
```

#### Diagnostic Signals Evaluated:
1. `Validator` message `valid == False`, `failed_checks`, and failure explanation.
2. `PeerConsistency` message `disagreement_score > 0.70` and flagged claim pairs.
3. `Guard` message `decision == "RECOVER"` and `triggered_by`.
4. `Recovery` message indicating whether regeneration succeeded and was verified.

#### Handoff & Agent Mapping:
- **Sequential Failure:** Localized to `agent="Evidence"`, `handoff="evidence->validator"`, confidence `0.86 - 0.92`.
- **Peer Inconsistency:** Localized to `agent="Evidence"`, `handoff="evidence<->critical"`, confidence `0.75 - 0.95`.
- **Dual Signal Failure:** Localized to `agent="Evidence"`, `handoff="evidence->validator"`, confidence `0.92 - 0.95`.
- **Clean Execution:** Localized to `agent="none"`, `handoff="none"`, confidence `1.0`.

### 3.3 Detection Latency (`compute_detection_latency`)

- Computes elapsed time in seconds:
  $$\text{Latency} = t_{\text{detection}} - t_{\text{candidate\_handoff}}$$
- $t_{\text{candidate\_handoff}}$: Timestamp when Evidence submitted candidate output to Validator (`sender="Evidence", receiver="HandoffValidator"`).
- $t_{\text{detection}}$: Timestamp of the first failing diagnostic event (`Validator`, `PeerConsistency`, or `Guard`).
- Returns `None` on clean runs or when timestamps cannot be reliably parsed.

### 3.4 Attribution Accuracy Utility (`attribution_accuracy`)

- Compares localized handoffs against `fault.injected_at` across evaluation rows.
- Standardizes naming aliases (`"evidence->validator"`, `"evidence<->critical"`).
- Produces aggregated accuracy metrics and granular breakdowns by fault type and handoff.

---

## 4. Pipeline Integration Points (`pipeline.py`)

Minimal, safe integration changes were applied to `pipeline.py`:

1. **Context Forwarding:**
   - Forwarded `context=context` to `_safe_validate(validate, ..., context=context)`.
   - Forwarded `context=context` to `_safe_peer_check(peer_check, ..., context=context)`.
2. **Diagnostic Event Tracing:**
   - Logged `Validator` results: `log_message(run_id, "Validator", "Guard", validation_result.model_dump())`.
   - Logged `PeerConsistency` results: `log_message(run_id, "PeerConsistency", "Guard", peer_result.model_dump())`.
   - Logged `Guard` decision: `log_message(run_id, "Guard", "Pipeline", guard_result.model_dump())`.
   - Logged `Recovery` events: `log_message(run_id, "Recovery", "Evidence", {"recovered": recovered, "verified": verified, "abstained": abstained, "triggered_by": ...})`.

---

## 5. Test Coverage & Verification

### Test Suites:
- `tests/test_sequential_validator.py`: 14 unit tests covering all validation axes, context constraints, fabricated details, malformed inputs, and exception safety.
- `tests/test_peer_consistency.py`: 11 unit tests covering identical, paraphrased, contradictory, unrelated, and hedged claims, bounds checks, and exception safety.
- `tests/test_monitoring.py`: 13 unit tests covering single/multiple trace loading, chronological sorting, failure localization, confidence scaling, latency computation, and attribution accuracy.
- `tests/test_real_validators.py` & `tests/test_phase3.py`: Full regression validation across clean runs and injected fault conditions.
