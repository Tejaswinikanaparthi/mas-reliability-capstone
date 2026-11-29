# MAS Reliability Observatory — Complete Capstone Presentation Document
**VIT-AP University | School of Computer Science and Engineering**  
**Project Title:** MAS Reliability Observatory: Empirical Verification, Telemetry, and Failure Containment in Collaborative Multi-Agent Systems  
**Academic Year:** 2026–2027  

---

## Presentation Outline (Reference)

![VIT-AP University Presentation Outline](./images/vit_ap_presentation_outline.png)

---

# Section 1: Introduction

## Slide 1: Title Slide
* **Title:** **MAS Reliability Observatory: Empirical Verification, Telemetry, and Failure Containment in Collaborative Multi-Agent Systems**
* **Subtitle:** Capstone Project Final Presentation
* **Institution:** VIT-AP University, Amaravati, Andhra Pradesh
* **Repository:** `mas-reliability-capstone-main`

## Slide 2: Project Overview
* **What is the MAS Reliability Observatory?**
  * An empirical research observatory and operational verification framework built to guarantee **robustness, transparency, and fault containment** in collaborative Multi-Agent Systems (MAS).
  * Architected as a production-grade full-stack platform: **FastAPI Orchestration Backend** + **Live WebSocket Event Streaming** + **12-Panel React/TypeScript Research Observatory** + **227 Automated Pytest Verification Suites**.
* **Application Domain:**
  * Scientific claim verification grounded over **5,183 peer-reviewed biomedical abstracts** from the **SciFact** corpus.
  * Specialized agents (Planner, Dense Retriever, Evidence, Critical) collaborate to decompose research questions, retrieve evidence, propose grounded claims, generate caveats, and synthesize verified reports.

## Slide 3: Problem Statement & Motivations
* **The Core Problem — Silent Cascading Failures in MAS:**
  * Multi-agent LLM pipelines outperform monolithic models on complex reasoning, yet remain fragile because **minor upstream errors silently cascade across inter-agent handoffs**.
  * A single dropped citation, off-topic drift, fabricated statistic, or semantic negation at an intermediate stage propagates downstream undetected and corrupts the final synthesis.
* **Key Motivations:**
  1. **Silent Handoff Corruptions:** Unchecked text and JSON transfers silently mask schema drops, hallucinated references, and polarity inversions.
  2. **The Self-Verification Blind Spot:** Asking an LLM agent to self-critique creates correlated failure modes and circular verification loops.
  3. **Zero Runtime Observability:** Existing frameworks lack non-intrusive execution tracing, root-cause agent localization, and empirical detection latency ($\Delta t$) tracking.
  4. **Forced Hallucination over Safe Abstention:** Standard pipelines force an authoritative final response even when evidence is irrecoverably corrupted, rather than executing **controlled abstention**.

## Slide 4: Objectives & Expected Impact
* **Core Project Objectives:**
  1. **Orthogonal Dual Verification:** Combine deterministic **5-Axis Sequential Handoff Validation** (schema, context, intent, semantic drift, citation grounding) with an **Independent Peer Consistency Checker** (Cross-Encoder NLI contradiction).
  2. **Deterministic Handoff Safety Guard:** Arbitrate dual signals into three explicit operational decisions (`ALLOW`, `RECOVER`, `ABSTAIN`) with non-circular **cross-signal recovery**.
  3. **Runtime Telemetry & Failure Attribution:** Capture append-only inter-agent traces (`logs/messages.jsonl`) to reconstruct chronological execution graphs and localize fault origin with empirical detection latency.
  4. **Rigorous Statistical Benchmarking:** Validate performance over 648 eval executions and 1,760 scale runs using **Paired McNemar Exact Tests**, 95% Wilson Score Confidence Intervals, and meta-audited **LLM-as-a-Judge** metrics.
* **Expected Impact:**
  * Increases handoff fault containment from **0.0% (Baseline) to 94.1%–96.4% (Proposed MAS)** ($p < 0.0001$).
  * Eliminates silent error propagation through verified autonomous recovery and fail-safe controlled abstention.

---

# Section 2: Background & Related Work / Literature Review

## Slide 5: Existing Solutions / Related Work & Their Limitations

| Research Area | Existing Systems / Papers | Key Limitations in Collaborative MAS |
|---|---|---|
| **MAS Orchestration** | AutoGen (Wu et al., 2023), MetaGPT (Hong et al., 2023), CrewAI | Focus on role assignment and workflow routing; no deterministic handoff verification contracts or fail-safe abstention. |
| **Fault Injection in MAS** | AutoInject & AutoTransform (Huang et al., arXiv:2408.00989, 2024) | AutoTransform corrupts agent personas (uncalibrated error rates); AutoInject targeted code generation without scientific citation provenance. |
| **LLM Verification** | Self-Consistency (Wang et al., 2022), Process Reward Models (Lightman et al., 2024) | High inference token cost; circular self-verification loops; cannot verify external document ID registries or numerical grounding. |
| **Automated Evaluation** | MT-Bench LLM-as-a-Judge (Zheng et al., 2023), RAGAS (Es et al., 2024) | Offline post-hoc evaluation only; cannot intercept live handoffs, localize failing edges, or trigger real-time self-healing. |

## Slide 6: Improvements Over Existing Solutions
1. **Zero-LLM-Cost Deterministic Verification:**
   * Replaces unreliable LLM self-checking with deterministic Pydantic schema enforcement, 384-d dense embeddings (`all-MiniLM-L6-v2`), corpus ID provenance lookup, and Cross-Encoder NLI (`nli-deberta-v3-small`).
2. **Non-Circular Cross-Signal Recovery:**
   * Guarantees the detector that flagged a fault never rubber-stamps the fix: Sequential flags are re-verified by Peer Consistency, and Peer flags are re-verified by Sequential Citation Grounding.
3. **Multi-Location Runtime Attribution without Ground-Truth Leakage:**
   * Reconstructs `ExecutionTrace` from runtime message streams to isolate culpable agents and quantify exact detection latency ($\Delta t = t_{\text{detect}} - t_{\text{fault}}$).
4. **Controlled Fail-Safe Abstention:**
   * Explicitly returns an abstention state (`abstained=True`) when recovery retries are exhausted, protecting downstream users from fabricated consensus.

---

# Section 3: Proposed Solution

## Slide 7: End-to-End System Architecture

![MAS Reliability Observatory System Architecture](./images/01_system_architecture.png)

### Architectural Overview
* **Interactive Observatory Layer:** FastAPI REST + WebSocket streaming server powering a 12-panel React + TypeScript UI.
* **Multi-Agent Core:** Planner Agent decomposes queries; Dense Retriever fetches Top-5 SciFact abstracts; Evidence Agent proposes supporting claims; Critical Agent independently produces caveats and counter-claims.
* **Orthogonal Dual Verification:** Sequential Semantic Validator + Peer Consistency Checker operate in parallel on handoffs.
* **Guard & Self-Healing:** Handoff Safety Guard issues `ALLOW`, `RECOVER`, or `ABSTAIN`, backed by Cross-Signal Recovery.
* **Observability & Evaluation:** Runtime Trace & Failure Attribution Engine (Member 2) + LLM-as-a-Judge & McNemar Statistical Harness (Members 3 & 1).

## Slide 8: 11-Stage Execution & Handoff Workflow Diagram

![11-Stage Multi-Agent Execution Workflow](./images/02_workflow_pipeline.png)

### UML Sequence Diagram (Handoff, Verification & Recovery Flow)

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Observatory UI
    participant P as Planner Agent
    participant R as Dense Retriever
    participant E as Evidence Agent
    participant C as Critical Agent
    participant V as Sequential Validator
    participant PC as Peer Consistency
    participant G as Safety Guard
    participant Rec as Recovery Engine

    User->>P: Submit Scientific Query
    P->>R: Retrieve Top-5 Passages (all-MiniLM-L6-v2)
    R-->>P: Passages [D42800527, D30915421, ...]
    par Parallel Claim Generation
        P->>E: Subtask Evidence + Context
        P->>C: Subtask Critical + Context
    end
    E->>V: EvidenceOutput (Claims + Citations)
    C->>PC: CriticalOutput (Counter-Claims)
    V->>G: ValidationResult (valid, failed_checks)
    PC->>G: PeerConsistencyResult (disagreement_score)
    alt Guard == ALLOW
        G->>P: Synthesize Final Report
    else Guard == RECOVER
        G->>Rec: Trigger Stateful Regeneration (<= 2 retries)
        Rec->>E: Regenerate Grounded Claims (is_recovery=True)
        E-->>Rec: New Claims
        Rec->>V: Cross-Signal Re-verification
        Rec->>P: Verified Claims -> Final Report
    else Guard == ABSTAIN
        G->>User: Controlled Abstention Notice
    end
```

## Slide 9: Key Components, Features & 4-Member Modules

| Team Member | Subsystem Ownership | Key Files | Delivered Capabilities |
|---|---|---|---|
| **Member 1** | Fault Injection & Statistical Harness | `fault_injection/injector.py`, `evaluation/harness.py` | 7 deterministic fault operators, 3 severities, multi-location injection, A/B/C/D evaluation grid, paired McNemar exact tests & 95% Wilson CIs. |
| **Member 2** | Runtime Monitoring & Failure Attribution | `monitoring/trace.py`, `monitoring/attribution.py` | Append-only `messages.jsonl` logging, chronological `ExecutionTrace`, root-cause agent/edge localization ($conf > 90\%$), detection latency ($\Delta t$). |
| **Member 3** | LLM-as-a-Judge & Meta-Reliability | `evaluation/judge.py`, `evaluation/judge_reliability.py` | SciFact rubric judge (`SUPPORT` / `CONTRADICT` / `NOINFO`), semantic faithfulness scoring, Cohen's $\kappa$, position bias & self-preference audits. |
| **Member 4** | Semantic Validation & Peer Consistency | `validation/sequential_validator.py`, `peer_consistency/checker.py` | 5-axis sequential handoff validator, bipartite claim pairing, `nli-deberta-v3-small` contradiction scoring, threshold calibration. |
| **Integration** | Core MAS, API & Observatory UI | `pipeline.py`, `api/main.py`, `guard/*`, `frontend/src/*` | Handoff Safety Guard, Cross-Signal Recovery, FastAPI + WebSockets, Multi-Provider LLM Factory (Mock / Gemini 2.5 / Grok-2), 12-panel React UI. |

## Slide 10: Fault Injection Taxonomy (7 Operators × 3 Severities)
Adapted from AutoInject (Huang et al., arXiv:2408.00989, 2024) for scientific claim verification across `planner->evidence`, `evidence->validator`, and `critical->validator`:
1. **`drop_field` (Schema Omission):** Strips mandatory `supporting_reference` citation fields.
2. **`contradict_claim` (Semantic Contradiction):** Rewrites claim polarity to assert the opposite or introduces conflicting hedges.
3. **`wrong_source` (Citation Mismatch):** Swaps citation to a valid corpus abstract discussing an unrelated topic.
4. **`fabricated_citation` (Hallucinated ID):** Injects a non-existent abstract ID outside the 5,183-document registry.
5. **`fabricated_detail` (Quantitative Hallucination):** Appends fabricated numerical percentages or statistics absent from source text.
6. **`truncate_context` (Context Loss):** Drops downstream claims or collapses text to empty/whitespace strings.
7. **`semantic_drift` (Topic Drift):** Replaces claim text with an off-topic statement while leaving citations intact.

## Slide 11: Algorithms & Mathematical Methods

### 1. Dense Semantic Similarity & Grounding (Sequential Validator)
Claims ($u$) and planner topics/abstracts ($v$) are embedded into $\mathbb{R}^{384}$ via `sentence-transformers/all-MiniLM-L6-v2`:
$$\text{sim}(u, v) = \frac{u \cdot v}{\|u\|_2 \|v\|_2}$$
* **Semantic Drift Check:** Flagged if $\max(\text{sim}(\text{claim}, \text{topic}), \text{sim}(\text{claim}, \text{subtask})) < \tau_{\text{semantic}} = 0.25$.
* **Source Grounding Check:** Flagged if $\text{sim}(\text{claim}, \text{cited\_abstract}) < \tau_{\text{ground}} = 0.18$.
* **Numerical Detail Grounding:** Flags unsupported quantitative tokens $D_{\text{unsupported}} = \text{tokens}_{\text{claim}} \setminus \text{tokens}_{\text{source}}$.

### 2. Peer Consistency Contradiction Scoring
* **Bipartite Claim Matching:** Pairs Evidence claims ($c_e$) and Critical claims ($c_c$) with $\text{sim}(c_e, c_c) \ge \tau_{\text{pair}} = 0.35$.
* **Cross-Encoder NLI Disagreement:** Uses `cross-encoder/nli-deberta-v3-small` to score contradiction probability:
  $$\text{disagreement\_score} = \max_{(c_e, c_c)} P(\text{Contradiction} \mid c_e, c_c)$$
* Flagged when $\text{disagreement\_score} > \tau_{\text{disagree}} = 0.70$.

### 3. Handoff Safety Guard State Machine & Cross-Signal Recovery

![Handoff Safety Guard State Machine and Runtime Overhead](./images/05_guard_recovery_statemachine.png)

$$\text{Decision} = \begin{cases}
\text{ALLOW} & \text{if } \text{valid} = \text{True} \land \text{disagreement} \le \tau_{\text{disagree}} \\
\text{RECOVER} & \text{if } \text{valid} = \text{False} \lor \text{disagreement} > \tau_{\text{disagree}} \\
\text{ABSTAIN} & \text{if } \text{retries} \ge 2 \land \text{re-verification fails}
\end{cases}$$

### 4. Detection Latency & Failure Localization
$$\Delta t_{\text{detect}} = t_{\text{detected}} - t_{\text{fault\_injected}}$$
Heuristic attribution combines validator failure codes (`conf = 0.92`) and peer contradiction divergence (`conf = 0.91`) without inspecting ground-truth injection flags.

## Slide 12: Technologies, Frameworks, and Tools Used

| Layer | Technologies & Versions | Purpose |
|---|---|---|
| **Backend & API** | Python 3.11, FastAPI 0.115+, Uvicorn, WebSockets | Real-time pipeline orchestration & live telemetry streaming |
| **Schemas & Validation** | Pydantic V2 | Strict inter-agent data contracts (`PlannerOutput`, `EvidenceOutput`, `GuardDecision`) |
| **NLP & Deep Learning** | PyTorch 2.0+, `sentence-transformers`, HuggingFace `transformers` | `all-MiniLM-L6-v2` (384-d retrieval/drift) & `nli-deberta-v3-small` (NLI) |
| **Dataset & Vector Index** | SciFact Corpus (5,183 abstracts), NumPy (`mas_scifact_index.npz`) | Precomputed normalized embeddings loading in $< 100$ms |
| **LLM Providers** | Google Gemini 2.5 Flash, xAI Grok-2, Deterministic Mock LLM | Swappable provider factory with zero-key offline reproducibility |
| **Frontend Observatory** | React 19, TypeScript, Vite, Tailwind CSS, Lucide Icons | Single-page 12-section visual execution & telemetry observatory |
| **Testing & Statistics** | Pytest (227 tests), Scikit-learn, NumPy | Automated regression suite, McNemar exact test, Wilson CIs, Cohen's $\kappa$ |

---

# Section 4: Implementation and Results

## Slide 13: Empirical Benchmark Results (648 SciFact Eval Executions)

![Empirical Benchmark Results Across Conditions A, B, and C](./images/03_empirical_results_chart.png)

| Evaluation Metric | Condition A (Baseline) | Condition B (Sequential Only) | Condition C (Proposed Full MAS) | Delta (C vs Baseline) |
|---|:---:|:---:|:---:|:---:|
| **Fault Detection Rate** | 0.0% [0.0%, 1.8%] | 94.1% [90.0%, 96.6%] | **94.1%** [90.0%, 96.6%] | **+94.1%** |
| **Autonomous Recovery Rate** | 0.0% | 100.0% (unchecked) | **87.0%** [81.5%, 91.0%] | **Cross-signal verified** |
| **Controlled Abstention Rate** | 0.0% | 0.0% | **12.2%** [8.4%, 17.5%] | **Fail-safe protection** |
| **Final Task Accuracy** | 33.3% [13.3%, 61.3%] | 41.2% [34.5%, 48.3%] | **41.4%** [34.6%, 48.5%] | **+8.1% gain** |
| **Median Pipeline Latency** | 0.0459s | 0.3665s | **0.4498s** | +0.4039s overhead |
| **Mean LLM Calls / Run** | 4.00 | 5.10 | **5.08** | +1.08 recovery calls |
| **McNemar Exact Test vs A** | — | $p < 0.0001$ ($n=204$) | **$p < 0.0001$ ($n=204$)** | **Statistically Significant** |

## Slide 14: Orthogonal Synergy — Detection Breakdown by Fault Type (1,760 Scale Runs)

![Fault Detection Breakdown by Perturbation Type](./images/04_fault_detection_breakdown.png)

| Fault Type ($N=60$ / condition) | Condition A (Baseline) | Condition B (Sequential Only) | Condition D (Peer Only) | Condition C (Proposed MAS) |
|---|:---:|:---:|:---:|:---:|
| `drop_field` (Schema Omission) | 0.0% | 100.0% | 0.0% | **100.0%** |
| `fabricated_citation` (Fake ID) | 0.0% | 100.0% | 0.0% | **100.0%** |
| `fabricated_detail` (Fake Stats) | 0.0% | 96.7% | 0.0% | **96.7%** |
| `semantic_drift` (Off-Topic) | 0.0% | 95.0% | 0.0% | **95.0%** |
| `wrong_source` (Wrong Paper) | 0.0% | 93.3% | 0.0% | **93.3%** |
| `contradict_claim` (Negation) | 0.0% | **0.0%** | **98.3%** | **98.3%** |
| **Overall Fault Detection Rate** | **0.0%** (0/360) | **80.0%** (288/360) | **16.4%** (59/360) | **96.39% (347/360)** |

* **Key Empirical Takeaway:** Sequential Validation is completely blind (`0.0%`) to well-formatted semantic contradictions (`contradict_claim`), while Peer Consistency catches **98.3%** of them. Combining both lifts total fault detection to **96.4%** and drops fault propagation from **100.0% to 3.6%**.

## Slide 15: Meta-Reliability, Attribution & Test Verification
* **LLM-as-a-Judge Meta-Reliability:**
  * Repeated-Run Agreement: **Cohen's $\kappa = 1.0$** (deterministic fallback) / $\kappa \ge 0.94$ across LLM samples.
  * Position Bias Audit: **0.0% verdict flip rate** when reversing claim presentation order.
* **Failure Attribution Localization:**
  * Overall localization accuracy: **54.9%** (336/612 multi-location runs).
  * `evidence->validator` handoff localization: **66.7%** (336/504) with calibrated confidence ($0.91$–$0.92$).
* **Automated Verification Matrix:**
  * **227/227 Pytest unit and integration tests passing** across 13 suites in 71.97s.
  * **7/7 End-to-End Integration Scenarios verified** (`verify_e2e_scenarios.py`), including benign adversarial caveats (average disagreement $= 0.4443 < 0.55$, avoiding false aborts).
  * **Zero-error Vite + TypeScript production build** (1,905 modules compiled).

---

# Section 5: Summary (Findings, Limitations & Future Directions)

## Slide 16: Key Findings
1. **Orthogonal Dual Verification is Necessary:** Neither sequential checks nor peer consistency alone covers the full fault spectrum. Together, they achieve **94.1%–96.4% containment** ($p < 0.0001$).
2. **Cross-Signal Recovery Prevents Hallucination Reinforcement:** Requiring the alternate detector to verify regenerated claims prevents circular rubber-stamping.
3. **Controlled Abstention Safeguards Accuracy:** Routing unrecoverable corruptions (12.2%–15.6%) to explicit abstention improves final task accuracy from **33.3% to 41.4%**.
4. **Practical Production Overhead:** Adding dual verification, guard arbitration, and JSONL telemetry introduces only **+0.40s median latency**, making it viable for live interactive systems.

## Slide 17: Limitations & Future Directions
* **Current Limitations:**
  * **Cascading Upstream Attribution:** Faults injected upstream at `planner->evidence` often manifest downstream as schema/grounding errors at `evidence->validator`, resulting in 0% upstream root attribution.
  * **Threshold Calibration Sensitivity:** Strict cross-signal re-verification can increase false rejection rates when switching across domains without re-tuning on a disjoint validation split.
  * **Cross-Encoder Inference Cost:** DeBERTa NLI cross-encoders require higher CPU compute than bi-encoder embeddings on large claim sets.
* **Future Directions:**
  * **Hierarchical Causal / Bayesian Attribution:** Model multi-hop agent dependencies as a causal graph to trace downstream symptoms back to upstream planner root causes.
  * **Adaptive Context-Aware Thresholds:** Dynamically calibrate $\tau_{\text{disagree}}$ and $\tau_{\text{ground}}$ based on passage length and domain lexical density.
  * **Tool-Use & MCP Handoff Contracts:** Extend deterministic schema, provenance, and peer guards to external API calls, database queries, and code-execution sandboxes.

---

# Section 6: Bibliography

## Slide 18: References (IEEE Format)

1. J. Huang, J. Zhou, T. Jin, X. Zhou, Z. Chen, W. Wang, Y. Yuan, M. R. Lyu, and M. Sap, *"On the Resilience of LLM-Based Multi-Agent Collaboration with Faulty Agents,"* *arXiv preprint arXiv:2408.00989*, 2024.
2. D. Wadden, S. Lin, K. Lo, et al., *"Fact or Fiction: Verifying Scientific Claims with SciFact,"* in *Proc. 2020 Conf. on Empirical Methods in Natural Language Processing (EMNLP)*, pp. 7534–7550, 2020.
3. Q. Wu, G. Bansal, J. Zhang, et al., *"AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation,"* *arXiv preprint arXiv:2308.08155*, 2023.
4. S. Hong, M. Zheng, J. Chen, et al., *"MetaGPT: Meta Programming for Multi-Agent Collaborative Framework,"* *arXiv preprint arXiv:2308.00352*, 2023.
5. N. Reimers and I. Gurevych, *"Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks,"* in *Proc. 2019 Conf. on Empirical Methods in Natural Language Processing (EMNLP)*, pp. 3982–3992, 2019.
6. P. He, X. Liu, J. Gao, and W. Chen, *"DeBERTa: Decoding-enhanced BERT with Disentangled Attention,"* in *Int. Conf. on Learning Representations (ICLR)*, 2021.
7. L. Zheng, W.-L. Chiang, Y. Sheng, et al., *"Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena,"* in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 36, pp. 46595–46623, 2023.
8. H. Lightman, V. Kosaraju, Y. Burda, et al., *"Let's Verify Step by Step,"* in *Int. Conf. on Learning Representations (ICLR)*, 2024.
9. S. Es, J. James, L. Espinosa-Anke, and S. Schockaert, *"RAGAS: Automated Evaluation of Retrieval Augmented Generation,"* in *Proc. 18th Conf. of the European Chapter of the ACL (EACL)*, pp. 1508–1518, 2024.
10. Q. McNemar, *"Note on the sampling error of the difference between correlated proportions or percentages,"* *Psychometrika*, vol. 12, no. 2, pp. 153–157, 1947.
