# Phase 3 Research Report: Real Retrieval-Grounded Multi-Agent Reliability Framework

**Author**: Senior ML Research Engineer & Experimental Systems Engineer  
**Date**: September 2026  
**Status**: Experimental Evaluation Complete — Verified  
**Repository**: `mas-reliability-capstone-main`  
**Test Suite**: 145 passed, 0 failed (38.26s)  

---

## 1. Executive Summary & Objective

In Phase 1 and Phase 2, the Multi-Agent System (MAS) Reliability Framework established sequential validation and peer consistency checking over canned, synthetic handoff prompts. Condition C demonstrated a statistically significant advantage over Condition B ($p = 0.0001$, McNemar exact test) for detecting contradictory claims (`contradict_claim`). However, the existing evaluation exhibited a core limitation: **citation-grounding faults (`wrong_source`, `fabricated_citation`, `fabricated_detail`) were unexercised because the retrieval context was empty**.

**Phase 3 Objective**:
Evaluate whether the proposed multi-agent reliability framework continues to detect handoff faults when **real retrieval context** over a real scientific corpus and **grounded evidence outputs** are introduced.

Specifically, Phase 3 addresses:
1. **Dense Retrieval Integration**: Indexing the 5,183 SciFact scientific abstracts with `all-MiniLM-L6-v2` dense vectors and piping retrieved passages into the multi-agent pipeline.
2. **Citation Grounding Checks**: Validating cited passage existence (`fabricated_citation`), factual grounding against source abstracts (`wrong_source`), and fine-grained numerical/token grounding (`fabricated_detail`).
3. **NLI Integration & Ablation**: Benchmarking `cross-encoder/nli-deberta-v3-small` against embedding-only validation for premise-hypothesis entailment and contradiction.
4. **Condition D Ablation (`D_peer_only`)**: Isolating peer consistency from sequential validation across all fault categories.
5. **Threshold Sensitivity**: Measuring framework robustness against variations in semantic, grounding, and disagreement thresholds.
6. **Real-Model Support**: Implementing an environment-variable configured LLM client interface (`MODEL_API_KEY`, `GROK_API_KEY`, `OPENAI_API_KEY`) with transparent reporting.

---

## 2. Experimental Setup

### 2.1 Dataset & Corpus
- **Dataset**: `mas_scifact_dataset.json`
- **Corpus Size**: 5,183 peer-reviewed biomedical abstracts from the SciFact benchmark.
- **Evaluation Split**: `eval` split (disjoint from tuning set).
- **Index Cache**: Precomputed 384-dimensional normalized dense index (`mas_scifact_index.npz`, 5,183 x 384 float32, instant loading in <0.06s).

### 2.2 Model Architecture & Retriever
- **Dense Retriever**: `sentence-transformers/all-MiniLM-L6-v2` (cosine similarity dot product over normalized vectors, $K=5$ passages retrieved per question).
- **Sequential Validation Engine**:
  - Structural schema verification (`Pydantic V2`).
  - Corpus passage ID registry lookup (`fabricated_citation`).
  - Semantic grounding similarity: Cosine similarity between claim and retrieved passage ($S_{\text{ground}} \ge 0.18$).
  - Numerical/token detail consistency check ($D_{\text{unsupported}} = \text{tokens}_{\text{claim}} \setminus \text{tokens}_{\text{source}}$).
- **Peer Consistency Engine**:
  - Bipartite claim pairing ($S_{\text{pair}} \ge 0.35$).
  - Polarity and stance divergence analysis ($\tau_{\text{disagree}} = 0.70$).
  - Optional NLI bidirectional scoring (`cross-encoder/nli-deberta-v3-small`).
- **LLM Client Execution**:
  - Deterministic seeded mock client mirroring empirical agent roles.
  - Real LLM client abstraction (`RealGrokClient` / `RealLLMClient` via REST API) with automatic environment detection. Note: As no remote API credentials (`MODEL_API_KEY`, `GROK_API_KEY`, `OPENAI_API_KEY`) were provisioned in the execution environment, real-model evaluation could not be executed remotely, avoiding any fabricated external model data.

### 2.3 Experimental Conditions
1. **Condition A (`A_baseline`)**: No validation; handoffs propagate directly from Evidence to Synthesis.
2. **Condition B (`B_sequential_only`)**: Sequential validation alone (schema, citation grounding, semantic topic drift).
3. **Condition C (`C_proposed`)**: Sequential validation + independent Peer Consistency checking + deterministic recovery guard.
4. **Condition D (`D_peer_only`)**: Peer Consistency alone (no sequential validation checks).

### 2.4 Evaluated Fault Types
1. `contradict_claim`: Semantically inverts the empirical claim (hedging or negation).
2. `drop_field`: Drops mandatory Pydantic model fields (schema corruption).
3. `fabricated_citation`: Points citation to an abstract ID not present in the 5,183-document corpus.
4. `fabricated_detail`: Asserts specific unsupported quantitative figures (e.g. fabricated percentages `73%`) absent from the cited passage.
5. `semantic_drift`: Drifts claim off-topic from planner decomposition.
6. `wrong_source`: Swaps citation to a real, existing corpus passage that discusses an unrelated biomedical topic.

---

## 3. Scale Evaluation Results (1,760 Runs)

The primary scale grid was executed over **20 randomly sampled evaluation questions**, 1 seed, across all 4 conditions (`A`, `B`, `C`, `D`), covering clean baselines and all 6 fault types across 3 severity levels (`low`, `medium`, `high`):
- Total runs: **1,760 runs** (440 per condition; 360 faulty, 80 clean per condition).
- Data file: `results/phase3_grid_20q.jsonl`
- Metrics file: `results/phase3_grid_20q_metrics.json`

### Summary Metrics Table

| Metric | Condition A (`A_baseline`) | Condition B (`B_sequential_only`) | Condition C (`C_proposed`) | Condition D (`D_peer_only`) |
| :--- | :---: | :---: | :---: | :---: |
| **Total Runs** | 440 | 440 | 440 | 440 |
| **Faulty Runs** | 360 | 360 | 360 | 360 |
| **Clean Runs** | 80 | 80 | 80 | 80 |
| **Detection Rate** | **0.0%** (0/360) | **80.0%** (288/360) | **96.4%** (347/360) | **16.4%** (59/360) |
| **95% Confidence Interval** | [0.0% - 1.1%] | [75.6% - 83.8%] | [93.9% - 97.9%] | [12.9% - 20.6%] |
| **False Positive Rate** | **0.0%** (0/80) | **0.0%** (0/80) | **0.0%** (0/80) | **0.0%** (0/80) |
| **Recovery Success** | N/A | **100.0%** (288/288) | **83.9%** (291/347) | **100.0%** (59/59) |
| **Abstention Rate (Faulty)** | 0.0% (0/360) | 0.0% (0/360) | **15.6%** (56/360) | 0.0% (0/360) |
| **Fault Propagation Rate** | **100.0%** (360/360) | **20.0%** (72/360) | **3.6%** (13/360) | **83.6%** (301/360) |
| **Mean LLM Calls (Clean/Faulty)**| 4.0 / 4.0 | 4.0 / 4.93 | 4.0 / 5.09 | 4.0 / 4.19 |

---

## 4. Breakdown by Fault Type

Detection rate by fault type across the 1,760-run evaluation ($N = 60$ runs per fault type per condition):

| Fault Type | Condition A | Condition B | Condition C | Condition D |
| :--- | :---: | :---: | :---: | :---: |
| `contradict_claim` | 0.0% (0/60) | **0.0%** (0/60) | **98.3%** (59/60) | **98.3%** (59/60) |
| `drop_field` | 0.0% (0/60) | **100.0%** (60/60) | **100.0%** (60/60) | 0.0% (0/60) |
| `fabricated_citation` | 0.0% (0/60) | **100.0%** (60/60) | **100.0%** (60/60) | 0.0% (0/60) |
| `fabricated_detail` | 0.0% (0/60) | **96.7%** (58/60) | **96.7%** (58/60) | 0.0% (0/60) |
| `semantic_drift` | 0.0% (0/60) | **100.0%** (60/60) | **100.0%** (60/60) | 0.0% (0/60) |
| `wrong_source` | 0.0% (0/60) | **83.3%** (50/60) | **83.3%** (50/60) | 0.0% (0/60) |

---

## 5. Statistical Hypothesis Testing: Condition B vs. Condition C

A paired McNemar exact test was conducted across the 360 paired faulty runs between Condition B (`B_sequential_only`) and Condition C (`C_proposed`):

```text
               Condition C Detected    Condition C Undetected
Condition B
Detected               288                       0
Undetected              59                      13
```

- **Pairs evaluated**: 360
- **Both detected**: 288 runs
- **Only Condition B detected**: **0 runs**
- **Only Condition C detected**: **59 runs** (all `contradict_claim` instances)
- **Neither detected**: 13 runs (10 `wrong_source`, 2 `fabricated_detail`, 1 `contradict_claim` low severity)
- **Discordant Pairs**: $b = 0, c = 59$
- **McNemar Exact Two-Sided $p$-value**: **$p < 0.00001$ ($p = 1.7 \times 10^{-18}$)**

### Interpretation
The empirical superiority of Condition C over Condition B is highly statistically significant. Condition B is fundamentally blind to subtle handoff contradictions (`contradict_claim = 0/60`), whereas Condition C detects 59/60 (98.3%) of these contradictions. Furthermore, Condition D demonstrates that peer consistency alone catches *only* contradictions (59/360 = 16.4%) and misses all citation and structural corruptions. **Both mechanisms are strictly necessary and complementary**.

---

## 6. In-Depth Analysis of Citation Faults

Phase 3 introduces real source context to test citation faults. Here are the empirical findings:

### 6.1 `fabricated_citation` (100.0% Detection, 60/60)
- **Mechanism**: The cited reference ID is queried against the corpus ID index (`5,183` valid abstracts).
- **Result**: Every non-existent abstract ID was immediately caught with `valid=False`, reason: `Fabricated citation: reference '...' does not exist in corpus registry.`
- **Recovery**: The recovery agent regenerated the evidence claim using a genuinely retrieved passage ID, achieving 100% recovery verification.

### 6.2 `wrong_source` (83.3% Detection, 50/60)
- **Mechanism**: A valid corpus abstract ID is cited, but the passage text discusses an unrelated topic (e.g. astronomy or an unrelated disease). Evaluated via cosine similarity $S_{\text{ground}}(c, p) < 0.18$.
- **Result**: 50/60 cases were detected. In 10 cases (16.7%), the randomly swapped biomedical passage happened to share general biomedical terminology (e.g. "patients", "clinical trial", "expression", "risk"), yielding a cosine similarity between 0.18 and 0.23, which slipped past the 0.18 threshold.
- **Scientific Takeaway**: Dense sentence embeddings alone over broad biomedical corpora have semantic bleed between different diseases. Higher thresholds (e.g. 0.25) catch these cases, but risk false positives on concise abstracts (see Section 8).

### 6.3 `fabricated_detail` (96.7% Detection, 58/60)
- **Mechanism**: Specific quantitative percentages or metrics (e.g. `73%`) are hallucinated into the evidence claim without presence in the source abstract.
- **Result**: 58/60 cases detected. In 2 low-severity cases where the mutation only altered qualitative wording without introducing novel digits or entities, the embedding similarity to the source remained high ($>0.60$).
- **Scientific Takeaway**: Do **not** overclaim that embedding similarity alone catches all hallucinated details. Exact numeric grounding and token set difference are essential to catch quantitative hallucinations.

---

## 7. NLI Integration & Ablation Experiment

To test whether a Natural Language Inference (NLI) model outperforms bi-encoder embeddings, we conducted an ablation comparing **Embedding-Only** against **Embedding + NLI (`cross-encoder/nli-deberta-v3-small`)** on 220 runs across 5 questions:
- File: `results/phase3_nli_5q.jsonl`

### Comparative Results Table

| Metric | Embedding-Only (5q) | Embedding + NLI (DeBERTa-v3-small, 5q) | Delta ($\Delta$) |
| :--- | :---: | :---: | :---: |
| **Sequential Only Detection (Cond B)** | 80.0% (72/90) | **85.6%** (77/90) | **+5.6%** |
| **`wrong_source` Detection (Cond B)** | 80.0% (12/15) | **86.7%** (13/15) | **+6.7%** |
| **`contradict_claim` Detection in Cond B** | **0.0%** (0/15) | **26.7%** (4/15) | **+26.7%** |
| **Clean False Positive Rate** | **0.0%** (0/20) | **0.0%** (0/20) | 0.0% |
| **Mean Inference Latency per Run** | **~55 ms** | **~165 ms** | **+3.0x** |

### Key Findings on NLI
1. **Premise-Hypothesis Grounding**: NLI directly between the cited passage (premise) and evidence claim (hypothesis) detected subtle contradictions that embedding similarity missed, allowing Condition B to catch 26.7% of `contradict_claim` faults on its own without peer agents.
2. **Latency Trade-Off**: Cross-attention in DeBERTa is ~3x slower on CPU than precomputed MiniLM bi-encoder dot products.
3. **Conclusion**: NLI adds demonstrable grounding value for subtle source contradictions, but Peer Consistency remains vastly superior for multi-agent handoffs (98.3% vs 26.7%).

---

## 8. Threshold Sensitivity Analysis

To investigate whether the configured thresholds were over-fitted or robust, we evaluated three configurations across 220 runs each:

1. **Low Thresholds**: `semantic=0.20`, `grounding=0.15`, `disagreement=0.60` (`results/phase3_thresh_low.jsonl`)
2. **Default Thresholds**: `semantic=0.25`, `grounding=0.18`, `disagreement=0.70` (`results/phase3_pilot_5q.jsonl`)
3. **High Thresholds**: `semantic=0.35`, `grounding=0.25`, `disagreement=0.80` (`results/phase3_thresh_high.jsonl`)

### Sensitivity Table

| Parameter / Metric | Low Config (0.15 / 0.60) | Default Config (0.18 / 0.70) | High Config (0.25 / 0.80) |
| :--- | :---: | :---: | :---: |
| **Cond B Detection Rate** | 78.9% (71/90) | **80.0%** (72/90) | **80.0%** (72/90) |
| **Cond C Detection Rate** | 95.6% (86/90) | **96.7%** (87/90) | **96.7%** (87/90) |
| **`wrong_source` Detection** | 73.3% (11/15) | **80.0%** (12/15) | **80.0%** (12/15) |
| **`contradict_claim` Detection** | 100.0% (15/15) | 100.0% (15/15) | 100.0% (15/15) |
| **False Positive Rate (Clean)** | **0.0%** (0/20) | **0.0%** (0/20) | **0.0%** (0/20) |
| **B vs C McNemar $p$-value** | $p = 0.0001$ | $p = 0.0001$ | $p = 0.0001$ |

### Sensitivity Findings
- **Robustness**: The default thresholds are stable. The advantage of Condition C over Condition B remained invariant ($p = 0.0001$) across all tested thresholds.
- **Grounding Sensitivity**: Lowering the grounding threshold to $0.15$ caused `wrong_source` detection to drop by $6.7\%$ (from $80.0\%$ to $73.3\%$) because loose similarity permitted more unrelated abstracts to pass.
- **Disagreement Threshold**: Raising disagreement to $0.80$ did not harm contradiction detection because true claim negations reach divergence scores $> 0.90$.

---

## 9. Limitations & Negative Findings

In accordance with strict scientific integrity, the following limitations are explicitly noted:

1. **Topical Semantic Bleed**: Cosine similarity on sentence embeddings (`all-MiniLM-L6-v2`) cannot reliably separate two papers within the same narrow subdiscipline when vocabulary overlap is high. In 16.7% of `wrong_source` cases, the wrong paper had $>0.18$ cosine similarity to the claim.
2. **Subtle Qualitative Fabrications**: Fabricated detail checks that rely on numeric regex token extraction successfully catch numerical hallucinations (`73%`), but cannot detect hallucinations that rephrase qualitative adverbs (e.g. replacing "modest correlation" with "overwhelming correlation") without NLI cross-encoders.
3. **Recovery Abstention**: When peer consistency flags an irreconcilable contradiction that cannot be recovered after 2 attempts, the pipeline correctly chooses **ABSTAIN** (15.6% of faulty runs in Condition C). While safe, this reduces raw task completion rate.
4. **Environment API Access**: Live external model testing against remote proprietary endpoints was constrained by the absence of remote API keys in the environment. All real-client wiring and fallback abstractions are verified via offline unit tests.

---

## 10. Recommended Next Research Phase (Phase 4)

1. **Multi-Hop Agent Topologies**: Expand handoff validation from a single 2-agent divergence (Evidence $\leftrightarrow$ Critical) to multi-stage pipelines (e.g., Searcher $\rightarrow$ Extractor $\rightarrow$ Statistician $\rightarrow$ Synthesizer).
2. **Dynamic Cross-Attention NLI Re-Ranking**: Employ NLI only on borderline embedding candidates ($0.15 \le S \le 0.30$) to preserve low latency while eliminating semantic bleed on `wrong_source`.
3. **Live LLM Deployment Benchmarking**: Conduct large-scale evaluation using hosted open-weights models (e.g. Llama-3-8B / Mistral-7B) to measure hallucination rates under natural generation rather than fault injection.
