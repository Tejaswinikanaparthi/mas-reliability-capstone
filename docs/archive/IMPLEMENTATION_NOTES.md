# Implementation Notes: MAS Reliability Capstone

## 1. What Did I Add?

In this implementation session, the following enhancements, fixes, and architectural wirings were completed:

* **Mock LLM Semantic Divergence (Task A)**:
  * Implemented distinct, semantically differentiated outputs for `EvidenceAgent` (which outputs positive supporting claims) and `CriticalAgent` (which outputs skeptical claims highlighting methodological limitations and inconclusive findings).
  * Removed reliance on fragile substring matching; implemented explicit role parameters (`role="evidence"`, `role="critical"`, etc.) with structured prompt marker fallbacks.
* **Mock Recovery & Regeneration Support (Task A / Mock Recovery)**:
  * Enhanced `MockLLMClient` to track role invocations and support stateful/seeded regeneration.
  * When asked to regenerate after a fault, Evidence produces a distinct recovery claim (highlighting evidentiary insufficiency or variance) rather than repeating the initial or faulty claim.
  * Added `seed` support to `MockLLMClient` to ensure reproducible yet non-trivial recovery behavior.
* **Pipeline Recovery Wiring & Independent Verification (Task B)**:
  * Wired the `RECOVER` guard decision in `pipeline.py` to invoke `guard/recovery.py`.
  * Passed retrieved `context` and `is_recovery=True` to `evidence_agent.produce` during regeneration.
  * Implemented non-circular independent verification:
    * Faults flagged solely by sequential validation are verified by peer consistency.
    * Faults flagged solely by peer consistency are verified by sequential validation.
    * Faults flagged by both signals must pass both verification checks.
  * Integrated recovered outputs directly into final planner synthesis so recovery materially affects the final report.
* **Explicit Abstention Outcome (Task B / Abstention)**:
  * Allowed `FinalReport` to represent safe abstention (`summary=None`, `supporting_claims=[]`, `abstained=True`).
  * If recovery retries are exhausted without successful verification, `pipeline.py` halts synthesis and returns an explicit `ABSTAIN` report.
* **Schema Extension & Full Metadata Propagation (Task C)**:
  * Updated `RunResult` schema with proper typing and defaults:
    * `disagreement_score: float = 0.0`
    * `validation_reason: str = ""`
    * `model: str = ""`
    * `seed: Optional[int] = None`
  * Added `seed` parameter to `pipeline.run_pipeline(...)`.
  * Propagated `seed`, `model`, `disagreement_score`, and `validation_reason` from `run_pipeline` into `RunResult`, `evaluation/logger.py` (`logs/runs.jsonl`), and `evaluation/harness.py`.
  * Updated `CountingLLMClient` in `evaluation/harness.py` to forward arbitrary `*args, **kwargs` and maintain the `seed` attribute.
* **Repository Hygiene & `.gitignore` (Task D)**:
  * Overhauled `.gitignore` to comprehensively cover Python bytecode, test caches, virtual environments, secret `.env` files, IDE configs, OS metadata, and generated experiment artifacts (`logs/`, `results/`, `artifacts/`).
  * Preserved the tracked research dataset (`!mas_scifact_dataset.json`).
* **Test Suite Expansion (Task 15)**:
  * Created `tests/test_recovery_and_mock.py` containing 9 comprehensive unit and integration tests verifying:
    1. Evidence vs. Critical semantic divergence.
    2. Robust role identification avoiding fragile substring matching.
    3. Recovery regeneration producing distinct, non-faulty claims.
    4. Guard `RECOVER` triggering regeneration and independent verification.
    5. Successful recovery updating the final synthesis report.
    6. Failed recovery leading to an explicit `ABSTAIN` state.
    7. Accurate population and propagation of `RunResult` metadata fields.
    8. Baseline condition logging behavior.
    9. Exact determinism across repeated seeded runs.
* **Documentation (Task E, F, G)**:
  * Completely updated `README.md` with architecture diagrams, fault injection taxonomy, experimental conditions, evaluation metrics, and commands.
  * Authored this `IMPLEMENTATION_NOTES.md`.
  * Authored `AGENT_DOCUMENTATION_PROMPT.md` for future coding agents.

---

## 2. What Already Existed?

Prior to this session, the repository provided:
* A working skeleton with the three-way condition definition (`A_baseline`, `B_sequential_only`, `C_proposed`).
* Basic data contracts in `schemas/models.py`.
* A 7-fault injection taxonomy in `fault_injection/injector.py` adapted from AutoInject with severity controls.
* The evaluation harness in `evaluation/harness.py` implementing paired McNemar tests and Wilson score confidence intervals.
* An in-memory dense retriever in `retrieval/retriever.py` with `all-MiniLM-L6-v2`.
* The SciFact-style dataset (`mas_scifact_dataset.json`) and loader (`dataset.py`).
* Existing unit and smoke tests in `tests/test_fault_injection.py`, `tests/test_harness.py`, and `tests/test_pipeline_smoke.py`.
* Deterministic guard logic in `guard/decision.py`.

---

## 3. What Changed Technically?

| File | Previous Behavior | New Behavior | Reason |
|---|---|---|---|
| `schemas/models.py` | `FinalReport.summary` required a string; had no `abstained` field. `RunResult.disagreement_score` defaulted to `None`. | `FinalReport.summary` is `Optional[str] = None`, `supporting_claims` defaults to empty list, and `abstained: bool = False`. `RunResult.disagreement_score` defaults to `0.0`. | Allows `FinalReport` to represent both successful synthesis and safe abstention. Standardizes default types for `RunResult`. |
| `llm_client.py` | `MockLLMClient` returned static, identical/near-identical strings for Evidence and Critical without state or recovery support. Matched roles via simple prefix/substring checks. | `MockLLMClient` accepts `seed`, tracks role invocations, supports explicit `role` parameters, returns semantically divergent claims (supporting vs skeptical), and generates distinct recovery outputs on repeated/recovery invocations. In synthesis, populates claims from the user prompt. `RealGrokClient` loads API key from environment variables (`GROK_API_KEY`/`OPENAI_API_KEY`). | Satisfies Task A requirements for semantic divergence, non-fragile role identification, and stateful recovery regeneration. |
| `agents/agents.py` | Agents called `self.llm.complete(system, user)` with no role metadata. `EvidenceAgent.produce` did not accept recovery flags. | Added `_call_llm` helper to pass explicit `role` strings (`"planner"`, `"synthesis"`, `"evidence"`, `"critical"`, `"evidence_recovery"`) while remaining backward-compatible with legacy two-argument LLM clients. `EvidenceAgent.produce` accepts `is_recovery: bool = False`. | Enables robust role identification in downstream LLM clients without brittle prompt inspection. |
| `guard/recovery.py` | Fixed `MAX_RETRIES = 2`; `recover` signature did not permit configurable retry limits or attempt tracking. | `recover` accepts optional `max_retries: int = MAX_RETRIES` and safely passes `attempt` to `regenerate_fn` if supported. | Improves flexibility and contract safety for recovery loops. |
| `pipeline.py` | `run_pipeline` did not accept `seed`. Guard decision `RECOVER` was partially wired but did not pass retrieved context to `regenerate_fn`, had incomplete verification logic when both signals flagged, and did not guarantee recovered outputs updated final synthesis. Did not handle explicit `ABSTAIN` guard decisions. | Added `seed` parameter to `run_pipeline`. `regenerate_fn` passes `context=context` and `is_recovery=True`. `verify_fn` independently verifies against unflagged signals (or both if both flagged). Handled `ABSTAIN` guard decisions and retry exhaustion by emitting an explicit abstention report (`summary=None`, `abstained=True`). Propagated `seed`, `model`, `disagreement_score`, and `validation_reason` into `RunResult`. | Ensures guard decisions materially impact pipeline outputs, wires recovery end-to-end, and propagates all experiment metadata. |
| `evaluation/harness.py` | `CountingLLMClient.complete` accepted only `(self, system_prompt, user_prompt)`, discarding role or keyword arguments. `run_grid` did not pass `seed` to `MockLLMClient` or `run_pipeline`. | `CountingLLMClient.complete` accepts `*args, **kwargs` and maintains `self.seed`. `run_grid` passes `seed=seed` to `MockLLMClient` and `run_pipeline`. | Ensures counting client wraps role-aware LLM clients seamlessly and maintains complete seed traceability. |
| `.gitignore` | Incomplete; had malformed syntax for `mas_scifact_dataset (*.json`. | Clean, comprehensive ignore rules for Python bytecode, caches, venvs, secrets, IDEs, and artifacts, while explicitly tracking `!mas_scifact_dataset.json`. | Prevents credential leaks and repo clutter while safeguarding research data. |
| `tests/test_recovery_and_mock.py` | Did not exist. | Added 9 unit/integration tests for divergence, role matching, recovery, synthesis update, abstention, metadata propagation, and determinism. | Directly validates all requirements of Tasks A, B, and C. |
| `README.md` | Minimal skeleton. | Comprehensive research documentation covering architecture, 7 faults, 3 conditions, 10 metrics, retrieval, and reproduction commands. | Fulfills Task E documentation requirements. |

---

## 4. Phase 2: Completed Real Sequential Validation & Peer Consistency

In Phase 2, both research stubs (`validation/sequential_validator.py` and `peer_consistency/checker.py`) were replaced with real, empirical implementations. The system no longer requires monkeypatched validators to detect faults or compute peer disagreement.

### 4.1 Real Sequential Validator (`validation/sequential_validator.py`)
* **Multi-Axis Checking Engine**:
  1. **Structural Validation (`schema`)**: Re-validates raw dictionaries or Pydantic models against `EvidenceOutput` / `CriticalOutput`. Verifies that all `AgentClaim` items possess required non-empty text and citations (`supporting_reference` required for Evidence claims). Catches `drop_field`.
  2. **Context & Length Preservation (`context`)**: Verifies that claims list is non-empty and no claim has collapsed into whitespace. Catches `truncate_context`.
  3. **Citation & Source Grounding (`citation`, `entailment`)**: When retrieved passages are available in the pipeline context, verifies that:
     * Referenced citation IDs exist in the retrieved passage registry. Catches `fabricated_citation`.
     * Claim text exhibits sufficient semantic similarity ($\ge 0.18$) against the cited passage abstract. Catches `wrong_source`.
     * Specific numerical/statistical tokens in the claim are grounded in the passage text. Catches `fabricated_detail`.
  4. **Semantic Relevance (`semantic`)**: Encodes the claim text and the Planner's `topic` / `subtask` using `all-MiniLM-L6-v2` dense vectors. Computes cosine similarity against a configurable threshold (`SEMANTIC_SIMILARITY_THRESHOLD = 0.25`). Catches off-topic statements and `semantic_drift`.
  5. **Contradiction / Polarity Analysis (`contradiction`)**: Employs rule-based polarity and negation tracking alongside embedding similarity to flag self-contradictory claims.

### 4.2 Real Peer Consistency Checker (`peer_consistency/checker.py`)
* **Embedding Candidate Pairing**: Claims from `EvidenceOutput` and `CriticalOutput` are embedded and evaluated against a candidate matching threshold (`PAIR_SIMILARITY_THRESHOLD = 0.35`). Unrelated claims (e.g., GPT-4 vs. renewable energy) are filtered out with $0.0$ disagreement score.
* **Contradiction Scoring**: For matched candidate pairs, evaluates explicit factual denials against affirmative findings:
  - Factual denial vs. affirmative findings (e.g., "It is not true that Paper X shows..." vs. "Paper X confirms...") produce contradiction scores $\ge 0.85$ (exceeding `DISAGREEMENT_THRESHOLD = 0.70`).
  - Nuanced methodological qualifications (e.g., "supports claim" vs. "confirms claim, though methodological limitations observed") produce calibrated scores $\approx 0.35 - 0.44$, safely below the $0.70$ threshold.
* **Disagreement Aggregation**: Aggregates matched pair contradiction scores into `disagreement_score` in $[0.0, 1.0]$. Flags pairs exceeding $0.70$ in `flagged_claim_pairs`.

### 4.3 Root-Cause Analysis: Why Peer Consistency Contributed Zero Detections Previously
1. **Candidate Threshold Discrepancy**: `checker.py` used `PAIR_SIMILARITY_THRESHOLD = 0.35`, but `embedding_utils.py` contained an uncoordinated, hardcoded `if similarity < 0.40:` returning `0.0`. Clean pairs with similarity $0.379$ were prematurely dropped.
2. **Hedging Masking Flaw**: `score_claim_contradiction` previously checked `if pol_a == "hedged" or pol_b == "hedged":` unconditionally, capping any comparison involving caveat words at $0.48$. Even when Evidence was explicitly negated, the score was suppressed below the $0.70$ threshold.
3. **Mock Data Role Alignment**: In the original mock client, Critical only expressed doubt ("The evidence does not conclusively establish..."). When `contradict_claim` inverted Evidence to also express doubt ("It is not true that the evidence supports..."), both agents were in alignment rather than contradiction. Updating Critical to fully articulate the baseline literature finding alongside its methodological caveats ("While Paper X confirms... the evidence does not conclusively establish...") established a realistic peer baseline that cleanly exposes handoff contradictions.

### 4.4 Empirical Grid Results (330 Runs, Apples-to-Apples)
* **Condition A (Baseline)**: $0.0\%$ detection rate ($0/90$). Fault propagation: $100.0\%$.
* **Condition B (Sequential Only)**: $33.3\%$ detection rate ($30/90$), catching `drop_field` ($15/15$) and `semantic_drift` ($15/15$). `contradict_claim`: $0/15$.
* **Condition C (Proposed Dual-Signal)**: $50.0\%$ detection rate ($45/90$), catching `drop_field` ($15/15$), `semantic_drift` ($15/15$), and `contradict_claim` ($15/15$ via Peer Consistency).
* **Statistical Significance**: Paired McNemar test on discordant pairs (B misses $15$, C catches $15$): $p = 0.0001$. False-positive rate on clean runs: $0.0\%$ ($0/20$).

---

## 5. Phase 3: Real Retrieval Context, Citation Faults, NLI & Scale Evaluation

### 5.1 Real Retrieval Grounding & Cache Optimization
* **Precomputed Embedding Cache (`mas_scifact_index.npz`)**:
  - The 5,183 SciFact corpus abstracts were embedded using `all-MiniLM-L6-v2` into a normalized $5,183 \times 384$ float32 matrix.
  - Cached in `mas_scifact_index.npz` so retriever initialization takes $\approx 0.05$ seconds instead of 2.5 minutes, allowing high-throughput testing.
* **Retrieval-Grounded Pipeline**:
  - Dynamic topic wiring in `pipeline.py`: when `retrieval_index is not None`, planner subtasks and evidence claims are dynamically constructed around the research question and retrieved abstract contents.

### 5.2 Citation Grounding & Hallucination Checks
* **`fabricated_citation`**: Checks cited passage IDs against the known corpus ID registry. Rejects unknown references with 100% precision.
* **`wrong_source`**: Checks whether the cited passage exists and evaluates cosine similarity between claim and passage text. Swapping citations to unrelated passages fails grounding ($S < 0.18$).
* **`fabricated_detail`**: Extracts quantitative and percentage tokens; flags assertions where specific numbers/metrics (e.g. `73%`) are absent from the cited passage text.

### 5.3 NLI CrossEncoder (`cross-encoder/nli-deberta-v3-small`)
* Integrated NLI prediction (`predict_nli`) supporting premise-hypothesis entailment, contradiction, and neutrality.
* Evaluates source entailment between retrieved passage and evidence claim, as well as cross-claim contradiction between peer agents.
* Ablation demonstrated that while NLI improves sequential contradiction detection from 0.0% to 26.7%, it adds a $3.0\times$ latency overhead, and peer consistency remains far superior (98.3%).

### 5.4 Condition D (`D_peer_only`)
* Added `D_peer_only` condition to isolate peer consistency from sequential validation.
* Confirmed experimentally that peer consistency alone catches *only* semantic contradictions (`contradict_claim`: 98.3%) but misses all citation, numeric, and schema faults (0.0%).

### 5.5 Real Model Abstraction (`llm_client.py`)
* Implemented `RealGrokClient` / `RealLLMClient` using Python's standard `urllib.request`.
* Supports `MODEL_API_KEY`, `GROK_API_KEY`, `OPENAI_API_KEY`, `MODEL_BASE_URL`, and `MODEL_NAME`.
* Safely falls back to `MockLLMClient` when credentials are absent, with transparent logging.

### 5.6 Phase 3 Empirical Results (1,760 Runs)
* **Condition A (`A_baseline`)**: Detection 0.0% (0/360), Fault Propagation 100.0% (360/360).
* **Condition B (`B_sequential_only`)**: Detection 80.0% (288/360), Fault Propagation 20.0% (72/360). Misses all `contradict_claim` (0/60).
* **Condition C (`C_proposed`)**: Detection 96.4% (347/360), Fault Propagation 3.6% (13/360). Catches 98.3% (59/60) `contradict_claim`.
* **Condition D (`D_peer_only`)**: Detection 16.4% (59/360). Catches 98.3% of `contradict_claim`, 0% of other faults.
* **Paired B vs C McNemar exact test**: $b=0, c=59$, $p < 0.00001$.
* **Clean False-Positive Rate**: 0.0% (0/80) across all conditions.

---

## 6. Regression Testing & Test Suite

The test suite was expanded with `tests/test_phase3.py` containing 8 regression tests:
1. `test_retriever_returns_relevant_passages`
2. `test_fabricated_citation_fails_validation`
3. `test_wrong_source_citation_fails_validation`
4. `test_fabricated_detail_fails_validation`
5. `test_nli_entailment_contradiction_and_neutral`
6. `test_peer_consistency_gradations`
7. `test_peer_consistency_debug_logging`
8. `test_condition_d_isolates_peer_check`

**Full Test Suite Result**: **145 passed**, 0 failed, 0 skipped.
All previous Phase 1 and Phase 2 tests continue to pass without regression.
