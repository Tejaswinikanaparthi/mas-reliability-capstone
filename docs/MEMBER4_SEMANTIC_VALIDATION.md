# Member 4: Semantic Validation & Peer Consistency

## 1. Purpose
The Multi-Agent System (MAS) reliability framework investigates whether semantic validation and independent peer consistency can detect faulty agent handoffs and prevent corrupted or ungrounded scientific information from propagating to downstream synthesis. 

Member 4 owns:
- Multi-axis Sequential Handoff Validation (`validation/sequential_validator.py`)
- Independent Peer Consistency Verification (`peer_consistency/checker.py`)
- Shared Embedding and NLI Contradiction Utilities (`validation/embedding_utils.py`)
- Comprehensive Unit & Integration Test Suites (`tests/test_sequential_validator.py`, `tests/test_peer_consistency.py`, `tests/test_real_validators.py`)

No generative LLM calls are used for validation decisions: all evaluations are deterministic, explainable, and grounded in neural embeddings, cross-encoder NLI, lexical structures, and provenance verification.

---

## 2. Sequential Validation Architecture
The sequential validator intercepts agent handoffs (specifically Evidence -> Validator and Critical -> Validator) and verifies the incoming output against upstream planner specifications, retrieved context, and structural contracts.

```text
Planner Specifications (Topic, Constraints, Subtasks)
               +
Retrieved Passages (Context Registry)
               +
Candidate Agent Claims (Evidence / Critical)
               |
               v
+-------------------------------------------------------------+
| Sequential Handoff Validator                                |
|  1. Structural & Schema Conformance Check                   |
|  2. Constraint & Context Preservation Check                 |
|  3. Semantic Embedding Similarity (all-MiniLM-L6-v2)        |
|  4. Citation Provenance & Grounding Verification            |
|  5. Unsupported Detail & NLI Contradiction Analysis         |
+-------------------------------------------------------------+
               |
               v
        ValidationResult
    (valid: bool, reason: str, failed_checks: list[str])
```

---

## 3. Structural Validation (Axis 1)
Structural validation ensures that outputs satisfy exact Pydantic schema requirements without relying on brittle string matches or hardcoded fault identifiers:
- **Output Object Integrity**: Validates that `agent_output` has an accessible, non-null `claims` attribute.
- **Non-Empty Claims**: Rejects empty claim lists (e.g., outputs generated during severe context truncation or pipeline drops).
- **Non-Empty Text**: Rejects claims containing empty or whitespace-only text strings.
- **Mandatory Citation Field**: Enforces that `Evidence` claims contain a non-empty `supporting_reference` (omissions indicate lost citation context).
- **Failure Flags**: Categorized into `failed_checks=["structural", "schema", "citation"]`.

---

## 4. Context & Constraint Preservation (Axis 2)
The validator evaluates whether agent outputs conform to constraints stipulated by the Planner:
- **Minimum Claims (`min_claims`)**: Extracted via regex (`min_claims:\s*(\d+)`). If the number of valid claims is less than required, flagged under `failed_checks=["context", "structural"]`.
- **Minimum Distinct Papers (`min_papers`)**: Verifies diversity of citations when sufficient retrieval context is available.
- **Truncation Detection**: When claims are dropped below required planner thresholds, truncation faults are captured immediately at the handoff boundary.

---

## 5. Intent Validation (Axis 3)
Intent validation ensures the agent addressed the planner's specific subtask and query direction rather than producing unrelated or divergent statements:
- Measures semantic alignment between each claim and both `planner_output.topic` and `planner_output.subtask_evidence`.
- Flags claims that wander from the assignment even if grammatically well-formed.

---

## 6. Semantic Validation (Axis 4)
A primary research contribution of the framework:
- Uses dense sentence embeddings to project claims and upstream planner topics into a shared 384-dimensional vector space.
- Calculates cosine similarity:
  $$\text{sim}(u, v) = \frac{u \cdot v}{\|u\|_2 \|v\|_2}$$
- **Threshold**: `SEMANTIC_SIMILARITY_THRESHOLD = 0.25`.
- Claims with $\max(\text{sim}(\text{claim}, \text{topic}), \text{sim}(\text{claim}, \text{subtask})) < 0.25$ are flagged for `semantic drift`.

---

## 7. Citation Validation & Source Grounding
When retrieval context is present (`context is not None`):
1. **Provenance Check**: Validates whether `supporting_reference` exists within known corpus IDs (`corpus_passage_ids`). If the ID is foreign or invented, flags `fabricated citation`.
2. **Context Presence**: Checks whether the cited passage was among the retrieved documents provided to the agent.
3. **Semantic Grounding**: Computes cosine similarity between the claim text and the text of the cited passage. If $\text{sim} < \text{GROUNDING_SIMILARITY_THRESHOLD} (0.18)$, flags `ungrounded source / wrong source`.
4. **Fabricated Detail Check**: Detects specific numerical quantities and percentages asserted in the claim that do not appear anywhere in the cited passage text.

---

## 8. Embedding Model
- **Model**: `sentence-transformers/all-MiniLM-L6-v2`
- **Embedding Dimension**: 384
- **Lazy Loading**: The model is never imported or initialized at module import time; it is instantiated on first call via `get_embedding_model()`.
- **Offline / Memory Fallback**: If `SentenceTransformer` or PyTorch is unavailable, the system automatically falls back to normalized character n-gram frequency vectors and character n-gram cosine similarities, ensuring deterministic operation without external network dependencies.

---

## 9. NLI Model & Fallback Strategy
- **Primary Model**: `cross-encoder/nli-deberta-v3-small` (or equivalent DeBERTa/MiniLM cross-encoder)
- **Lazy Loading**: Loaded via `get_nli_model()` only when `use_nli=True`.
- **Graceful Fallback**: When NLI weights are offline or disabled, `score_claim_contradiction` uses lexical polarity analysis, negation pattern matching, and hedging phrase detection combined with embedding similarity to produce calibrated contradiction scores.

---

## 10. Centralized Thresholds

| Threshold Parameter | Value | Location | Purpose |
|---|---|---|---|
| `SEMANTIC_SIMILARITY_THRESHOLD` | `0.25` | `sequential_validator.py` | Flags semantic drift from planner topic |
| `GROUNDING_SIMILARITY_THRESHOLD` | `0.18` | `sequential_validator.py` | Flags ungrounded citation / wrong source |
| `CONTRADICTION_THRESHOLD` | `0.70` | `sequential_validator.py` | Flags direct contradiction with cited source |
| `PAIR_SIMILARITY_THRESHOLD` | `0.35` | `peer_consistency/checker.py` | Matches candidate claim pairs on same topic |
| `DISAGREEMENT_THRESHOLD` | `0.70` | `peer_consistency/checker.py`, `guard/decision.py` | Guard cutoff for inter-agent contradiction |

---

## 11. Peer Consistency Checker Architecture
The Peer Consistency Checker (`peer_consistency/checker.py`) evaluates independent outputs from two parallel agents: `EvidenceAgent` (which seeks confirmatory literature) and `CriticalAgent` (which evaluates caveats, confounding variables, and limitations).

```text
Evidence Claims                       Critical Claims
      |                                     |
      +-----------------+-------------------+
                        |
                        v
          Dense Embedding Vectorization
                        |
                        v
             Pairwise Similarity Matrix
                        |
                        v
            Candidate Pair Matching (>= 0.35)
                        |
                        v
          Contradiction & Caveat Scoring
                        |
                        v
             Disagreement Aggregation
                        |
                        v
              PeerConsistencyResult
  (disagreement_score: float, flagged_claim_pairs: list)
```

---

## 12. Claim Matching
- Calculates an $M \times N$ cosine similarity matrix between all Evidence claims and Critical claims.
- For each Evidence claim, identifies the Critical claim with maximum cosine similarity.
- Only pairs with similarity $\ge \text{PAIR_SIMILARITY_THRESHOLD} (0.35)$ are evaluated for contradiction. Unrelated claims are discarded, avoiding naive $O(M \times N)$ false contradictions.

---

## 13. Contradiction Detection
On matched pairs, the checker evaluates:
- **Direct Semantic Inversion**: Affirmative assertion in Evidence vs. explicit negation in Critical.
- **Polarity Markers**: Detection of directional verbs (`outperforms`, `increases`, `supports`) opposed by refutation markers (`fails to`, `does not`, `refutes`).
- **NLI Contradiction Probability**: Cross-encoder entailment/contradiction inference when `use_nli=True`.

---

## 14. Continuous Disagreement Scoring
- Disagreement is scored continuously in $[0.0, 1.0]$.
- **Agreement**: $0.0 \le \text{score} \le 0.20$
- **Caveat / Methodological Qualification**: $0.20 < \text{score} < 0.70$
- **Substantive Contradiction**: $\text{score} \ge 0.70$
- When any matched pair has $\text{score} > 0.70$, the pair is appended to `flagged_claim_pairs`.

---

## 15. Clean Adversarial Disagreement vs. Injected Faults
The `CriticalAgent` is designed by role to challenge evidence. Therefore, benign methodological skepticism (e.g., *"While study X shows gains, confounding variables were observed"*) is an expected property of multi-agent debate, NOT a failure.

The system cleanly distinguishes:
1. **Benign Adversarial Challenges**: Scored between $0.25$ and $0.55$, allowing the run to proceed without triggering false recoveries.
2. **Injected Contradiction Faults**: Factual flips (e.g., *"It is not true that X shows Y"*) scored $\ge 0.85$, correctly triggering `RECOVER`.

---

## 16. Recovery Interaction
When `guard.decide()` returns `RECOVER`:
- **If Sequential triggered**: Verification requires the independent `PeerConsistencyChecker` to verify the regenerated candidate.
- **If Peer triggered**: Verification requires the `SequentialValidator` to verify the regenerated candidate.
- **If Both triggered**: Both detectors must agree on the regenerated candidate.
Neither detector is permitted to verify its own detection, preventing correlated confirmation bias.

---

## 17. Scientific Limitations
1. **Unobservable Context Loss**: If the Planner provides no `min_claims` or structural constraints, dropping a claim cannot be detected from the candidate output alone without reference to external gold answers.
2. **Absence of Retrieval Context**: Citation grounding requires retrieved context passages. When running in zero-RAG mode, only citation string formatting and corpus ID existence can be checked.
3. **Subtle Paraphrase Nuance**: When neural cross-encoders are in fallback mode, complex semantic inversions lacking overt negation markers can receive moderate scores rather than high contradiction scores.

---

## 18. Test Coverage
- `tests/test_sequential_validator.py`: 14 comprehensive unit tests (clean cases, empty claims, empty text, missing citations, constraints, semantic drift, fabricated citations, wrong sources, supported grounding, fabricated details, missing context, malformed inputs, exception safety).
- `tests/test_peer_consistency.py`: 11 unit tests (identical claims, semantic equivalence, strong contradiction, unrelated statements, multiple claim alignment, benign caveats, contradiction faults, empty claims, score bounds, kwargs compatibility, exception safety).
- `tests/test_real_validators.py`: 15 integration tests across full pipeline and recovery cycles.
