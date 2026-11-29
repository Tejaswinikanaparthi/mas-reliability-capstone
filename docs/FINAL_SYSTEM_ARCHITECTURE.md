# MAS Reliability Observatory — Final System Architecture

## 1. System Overview

The **MAS Reliability Observatory** is an empirical research and operational verification framework designed to guarantee robustness, transparency, and fault containment in collaborative Multi-Agent Systems (MAS).

Modern multi-agent architectures suffer from error compounding: minor hallucinations or distortions in upstream agents cascade through communication handoffs, ultimately contaminating final syntheses. The MAS Reliability framework solves this by establishing a **Dual Verification Layer**, a **Stateful Cross-Signal Handoff Guard**, an **Autonomous Recovery Mechanism**, a **Deterministic Failure Attribution Engine**, and an **LLM-as-a-Judge Evaluation Benchmark**.

```mermaid
graph TD
    User([User / Research Interface]) --> API[FastAPI Orchestrator]
    API --> Planner[Planner Agent]
    Planner --> Retriever[SciFact Dense Retriever]
    Retriever --> Evidence[Evidence Agent]
    Retriever --> Critical[Critical Agent]
    Planner --> Evidence
    Planner --> Critical

    Evidence -.-> Injector[Fault Injector (Member 1)]
    Injector --> Validator[Sequential Semantic Validator (Member 4)]
    Critical --> Peer[Peer Consistency Checker (Member 4)]
    Injector --> Peer

    Validator --> Guard{Handoff Safety Guard (Core MAS)}
    Peer --> Guard

    Guard -- RECOVER --> Recovery[Recovery Module (Core MAS)]
    Recovery --> Validator
    Recovery --> Peer
    Recovery --> Planner

    Guard -- ALLOW --> Planner
    Guard -- ABSTAIN --> AbstainReport[Controlled Abstention Output]
    Planner --> FinalSynthesis[Final Synthesis Report]

    API --> Telemetry[Runtime Monitoring Trace (Member 2)]
    Telemetry --> Attribution[Failure Attribution Engine (Member 2)]

    FinalSynthesis --> Judge[LLM-as-a-Judge (Member 3)]
    Judge --> EvaluationHarness[Statistical Benchmark & McNemar Test (Member 1)]
```

---

## 2. Component Inventory & Team Member Ownership

The system unifies the specialized research contributions of four team members and the core multi-agent framework:

| Component ID | Subsystem Name | Primary Role | Implementation File | Ownership |
|---|---|---|---|---|
| `frontend` | React Research Explorer | Interactive visual control center, real-time telemetry, and research exploration. | `frontend/src/App.tsx` | Integration |
| `api` | FastAPI Orchestrator | REST & WebSocket streaming server for execution, telemetry, and diagnostics. | `api/main.py` | Integration |
| `planner` | Planner Agent | Question decomposition into subtasks and final evidence synthesis. | `agents/agents.py` | Core MAS |
| `retriever` | Dense Retriever | Top-k passage retrieval over SciFact corpus using normalized 384-d sentence embeddings. | `retrieval/retriever.py` | Core MAS / Member 1 |
| `evidence` | Evidence Agent | Proposes supporting claims grounded in retrieved scientific literature. | `agents/agents.py` | Core MAS |
| `critical` | Critical Agent | Independently generates counter-arguments, qualifications, and caveats. | `agents/agents.py` | Core MAS |
| `injector` | Fault Injector | Deterministic synthetic fault injection across 6 failure modes and 3 severities. | `fault_injection/injector.py` | Member 1 |
| `validator` | Sequential Validator | Structural schema, context preservation, intent consistency, semantic drift, and citation checks. | `validation/sequential_validator.py` | Member 4 |
| `peer` | Peer Consistency | Embedding-based claim matching and cross-encoder NLI contradiction detection. | `peer_consistency/checker.py` | Member 4 |
| `guard` | Handoff Safety Guard | Dynamic arbitration between sequential and peer signals to issue `ALLOW`, `RECOVER`, or `ABSTAIN`. | `guard/decision.py` | Core MAS / Member 2 |
| `recovery` | Recovery Module | Stateful regeneration with cross-signal verification (the flagging signal does not verify). | `guard/recovery.py` | Core MAS |
| `monitoring` | Runtime Monitoring | Reconstructs chronological execution traces (`ExecutionTrace`) from runtime messages. | `monitoring/trace.py` | Member 2 |
| `attribution` | Failure Attribution | Localizes fault origin to specific agent and handoff edge with confidence and diagnostic signals. | `monitoring/attribution.py` | Member 2 |
| `judge` | LLM-as-a-Judge | Rubric-adherent correctness validation against SciFact gold labels and faithfulness scoring. | `evaluation/judge.py` | Member 3 |
| `judge_meta` | Judge Reliability | Evaluates judge stability (Cohen's κ), position bias, and self-preference bias. | `evaluation/judge_reliability.py` | Member 3 |
| `harness` | Empirical Evaluation | Grid evaluation across Conditions A, B, and C with McNemar exact test and Wilson 95% CIs. | `evaluation/harness.py` | Member 1 |

---

## 3. Communication Topology & Handoff Contracts

Communication between agents is strictly mediated via structured dataclasses:

1. **`PlannerOutput`** (`agents/agents.py`):
   - `topic`: Scientific subject or claim statement.
   - `constraints`: Scope limitations, stylistic and length bounds.
   - `subtask_evidence`: Concrete task instructions for Evidence Agent.
   - `subtask_critical`: Concrete task instructions for Critical Agent.
2. **`EvidenceOutput` / `CriticalOutput`** (`agents/agents.py`):
   - `claims`: List of scientific assertions with source passage identifiers (`supporting_reference`).
3. **`ValidationResult`** (`validation/sequential_validator.py`):
   - `valid`: Boolean status flag.
   - `reason`: Diagnostic explanation string.
   - `failed_checks`: Subsets of `['structural', 'context_preservation', 'intent', 'semantic', 'citation', 'entailment']`.
4. **`PeerConsistencyResult`** (`peer_consistency/checker.py`):
   - `disagreement_score`: Continuous metric $\in [0, 1]$.
   - `flagged_claim_pairs`: Contradictory pairs identified by semantic match and NLI.
5. **`GuardDecision`** (`guard/decision.py`):
   - `decision`: Literal `ALLOW`, `RECOVER`, or `ABSTAIN`.
   - `triggered_by`: Signal source (`none`, `sequential`, `peer`, `both`).
   - `explanation`: Contextual rationale for downstream logging.

---

## 4. Dual Verification & Guard Arbitration Logic

The Handoff Safety Guard evaluates outputs through a hierarchical decision matrix:

$$\text{Decision} = \begin{cases}
\text{ALLOW} & \text{if } \text{valid} = \text{True} \land \text{disagreement} \le \tau_{\text{peer}} \\
\text{RECOVER} & \text{if } \text{valid} = \text{False} \lor \text{disagreement} > \tau_{\text{peer}} \\
\text{ABSTAIN} & \text{if recovery attempts exceed max\_retries or verification fails}
\end{cases}$$

### Cross-Signal Verification Principle
To eliminate single-point-of-failure verification loops:
- When a failure is triggered by the **Sequential Validator**, recovery verification utilizes an elevated peer-consistency audit.
- When triggered by the **Peer Consistency Checker**, recovery verification validates semantic grounding and citation alignment.

---

## 5. Runtime Monitoring & Failure Attribution Engine

Member 2's monitoring subsystem operates without altering agent internals by intercepting communication events into a structured event log (`messages.jsonl`).

### Execution Trace Reconstruction
Traces are assembled into an `ExecutionTrace` object:
- Message sequence graph with timestamps, sender, receiver, and round indices.
- Detection latency calculation:
  $$\Delta t_{\text{detect}} = t_{\text{detected}} - t_{\text{fault\_injected}}$$
- Subsystem execution timelines and duration metrics.

### Failure Localization & Attribution
The attribution algorithm scores agent culpability through composite heuristic signals:
1. **Validator failure signal**: Points directly to sender on the faulted handoff edge (`confidence = 0.92`).
2. **Peer contradiction signal**: Compares disagreement divergence to isolate diverging agent (`confidence = 0.91`).
3. **Recovery outcome signal**: Confirms whether regeneration corrected the diagnosed fault.

---

## 6. LLM-as-a-Judge & Meta-Reliability Protocol

Member 3's evaluation module verifies whether final synthesized reports correctly reflect ground-truth scientific reality:

- **Correctness Verdict**: Evaluated against SciFact gold labels (`SUPPORT`, `CONTRADICT`, `NOT_ENOUGH_INFO`).
- **Faithfulness Score**: Measures the exact semantic overlap between claims and the cited corpus passages.
- **Judge Reliability Metrics**:
  - **Repeated Run Agreement**: Quantified via Cohen's Kappa ($\kappa \ge 0.90$ indicates high stability).
  - **Cross-Judge Agreement**: Inter-annotator concordance across varied model initializations ($\kappa \ge 0.85$).
  - **Position Bias**: Tests whether reversing the order of claims or citations alters the verdict (drift $< 5\%$).
  - **Self-Preference Bias**: Audits whether the judge gives preferential scoring to outputs from its own model family.

---

## 7. SciFact Scientific Corpus & Dense Vector Index

The system integrates the complete SciFact dataset:
- **Corpus**: 5,183 scientific abstracts from biomedical literature.
- **Questions**: 200 human-annotated scientific claims with gold-standard evidence sentences and labels (`SUPPORT`, `CONTRADICT`).
- **Dense Vector Search**: 384-dimensional embeddings generated with `sentence-transformers/all-MiniLM-L6-v2`, pre-computed into `mas_scifact_index.npz` and loaded into RAM in $< 100$ms for zero-latency retrieval.
