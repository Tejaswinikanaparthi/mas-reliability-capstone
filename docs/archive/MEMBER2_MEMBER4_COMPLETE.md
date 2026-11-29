# Member 2 + Member 4 Complete Integration Architecture

## 1. System Overview
This document specifies how Member 4 (Sequential Handoff Validation & Peer Consistency) and Member 2 (Runtime Monitoring, Trace Reconstruction & Failure Localization) interact seamlessly within the Multi-Agent System (MAS) reliability framework.

The overarching system objective is to prevent corrupted, ungrounded, or contradictory scientific claims from propagating through multi-agent collaboration without human intervention or catastrophic pipeline crashes.

---

## 2. Integrated Architecture Diagram

```text
                           Research Question
                                   |
                                   v
                             Planner Agent
                        (Decompose & Constrain)
                                   |
              +--------------------+--------------------+
              |                                         |
              v                                         v
        Evidence Agent                            Critical Agent
    (Grounding & Citations)                   (Caveats & Challenges)
              |                                         |
              v                                         |
    +--------------------+                              |
    | Sequential         |                              |
    | Validator          |                              |
    | (Member 4)         |                              |
    +--------------------+                              |
              |                                         |
       ValidationResult                                 |
              |                                         |
              +--------------------+--------------------+
                                   |
                                   v
                      +--------------------------+
                      | Peer Consistency Checker |
                      |       (Member 4)         |
                      +--------------------------+
                                   |
                        PeerConsistencyResult
                                   |
                                   v
                         +-------------------+
                         |   Handoff Guard   |
                         +-------------------+
                            /        |        \
                       ALLOW      RECOVER     ABSTAIN
                         |           |           |
                         v           v           v
                 Synthesis Agent  Regenerate &  Halt with
                 (Final Report)   Cross-Verify  Abstention
                         \           |           /
                          +----------+----------+
                                     |
                                     v
                        +-------------------------+
                        | Log Pipeline Messages   |
                        | (messages.jsonl)        |
                        +-------------------------+
                                     |
                                     v
                        +-------------------------+
                        | Execution Trace Loader  |
                        |       (Member 2)        |
                        +-------------------------+
                                     |
                                     v
                        +-------------------------+
                        | Failure Attribution &   |
                        | Latency Localization    |
                        |       (Member 2)        |
                        +-------------------------+
                                     |
                                     v
                         Diagnostic Report & Stats
```

---

## 3. End-to-End Operational Workflow

### Stage 1: Task Decomposition and Independent Execution
1. The **Planner Agent** breaks down the research question into targeted subtasks and sets explicit constraints (e.g., `min_claims: 2`, `min_papers: 1`).
2. The **Retriever** fetches top-$k$ scientific abstracts from the corpus.
3. The **Evidence Agent** and **Critical Agent** generate their claims independently with access to retrieved context passages. Neither agent sees the other's output.

### Stage 2: Member 4 Verification Gates
1. **Sequential Validation**:
   - Intercepts Evidence claims before downstream handoff.
   - Evaluates structure, Pydantic conformance, constraint preservation, semantic topic similarity ($> 0.25$), citation registry validity, and passage grounding ($> 0.18$).
   - Returns a safe, deterministic `ValidationResult`.
2. **Peer Consistency Verification**:
   - Matches topic-aligned claims between Evidence and Critical using dense embedding similarity ($\ge 0.35$).
   - Evaluates polarity, negation patterns, and cross-encoder NLI to compute a continuous `disagreement_score` in $[0.0, 1.0]$.
   - Distinguishes benign adversarial caveats ($\text{score} < 0.70$) from factual contradiction faults ($\text{score} \ge 0.70$).
   - Returns `PeerConsistencyResult`.

### Stage 3: Guard Intervention and Cross-Recovery
1. The **Handoff Guard** combines sequential and peer signals:
   - If clean: `ALLOW`.
   - If either or both detectors flag a failure: `RECOVER`.
2. **Cross-Recovery Protocol**:
   - If sequential validation flagged the failure, the regenerated output is verified using the peer consistency checker.
   - If peer consistency flagged the failure, the regenerated output is verified using the sequential validator.
   - If both flagged, both must verify the regenerated output.

### Stage 4: Member 2 Observability & Attribution
1. Every event across Stages 1–3 is logged via `log_message(...)` to `logs/messages.jsonl` with ISO 8601 timestamps.
2. `monitoring/trace.py` parses and groups entries by `run_id`, sorting them chronologically into immutable `ExecutionTrace` objects.
3. `monitoring/attribution.py` analyzes observed diagnostic signals (without accessing ground-truth labels) to:
   - Identify the culpable agent (`Evidence`, `Critical`, or `none`).
   - Localize the faulty handoff (`evidence->validator`, `evidence<->critical`, or `none`).
   - Assign calibrated attribution confidence ($0.0$ to $1.0$).
   - Compute empirical detection latency ($t_{\text{detection}} - t_{\text{handoff}}$).

---

## 4. Verification and Synergy
All Member 2 and Member 4 modules are integrated without circular dependencies or shared mutable state:
- Member 4 detectors are purely functional, deterministic where practical, and never raise uncaught exceptions.
- Member 2 monitoring consumes standard log output emitted by the pipeline and reconstructs complete post-hoc traces for diagnostic audit.
- Full compatibility is maintained across all experimental conditions: `A_baseline`, `B_sequential_only`, and `C_proposed`.
