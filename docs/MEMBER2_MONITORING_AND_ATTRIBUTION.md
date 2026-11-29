# Member 2: Runtime Monitoring, Trace Reconstruction & Failure Attribution

## 1. Purpose
In complex multi-agent architectures, failures do not always manifest as catastrophic program crashes; instead, they emerge as subtle semantic corruptions, lost citations, and contradictory handoffs between autonomous agents.

Member 2 owns the runtime observability and diagnostic subsystem:
- Trace message ingestion and chronological execution reconstruction (`monitoring/trace.py`)
- Automated failure detection and handoff localization (`monitoring/attribution.py`)
- Empirical detection latency measurement
- Handoff attribution confidence scoring and evaluation utilities
- Runtime monitoring unit and integration test suite (`tests/test_monitoring.py`)

Member 2 operates strictly on observed runtime traces without leaking ground-truth fault injection labels (`FaultRecord.injected_at`).

---

## 2. Log Architecture
All inter-agent communications and diagnostic evaluations are logged as structured JSON objects appended to `logs/messages.jsonl` using the pipeline's canonical `log_message` utility:

```text
Pipeline Agent Exchange
         |
         v
+------------------+
| log_message(...) | ---> logs/messages.jsonl (Append-only JSONL)
+------------------+
         |
         v
+------------------+
| load_traces(...) | ---> Groups by run_id, parses ISO timestamps, sorts chronologically
+------------------+
         |
         v
  ExecutionTrace
```

---

## 3. Message Format
Each log entry conforms to the shared schema:
```json
{
  "run_id": "96bff84c",
  "timestamp": "2026-10-01T06:46:30.536077+00:00",
  "sender": "Validator",
  "receiver": "Guard",
  "round": 0,
  "content": {
    "valid": false,
    "reason": "Missing required citation in claim #0 ('The retrieved evidence supports...').",
    "failed_checks": ["citation", "schema"]
  }
}
```

Key fields:
- `run_id`: Unique identifier associating all messages in a pipeline execution.
- `timestamp`: ISO 8601 UTC timestamp with microsecond precision.
- `sender`: Emitting entity (`Planner`, `Retriever`, `Evidence`, `Critical`, `Validator`, `PeerConsistency`, `Guard`, `Recovery`).
- `receiver`: Destination entity.
- `round`: Iteration count (0 for initial handoffs; incremented during recovery cycles).
- `content`: Dictionary containing payload or diagnostic evaluation result.

---

## 4. Trace Reconstruction
The `ExecutionTrace` abstraction reconstructs the complete lifecycle of a run:
- **`load_traces(log_path, run_id=None)`**: Safely reads `messages.jsonl`, skips corrupt lines or empty entries without crashing, groups messages by `run_id`, and returns ordered `ExecutionTrace` instances.
- **Chronological Guarantee**: Messages are explicitly sorted by `timestamp_dt`. If timestamps are missing or unparseable, stable fallback ordering is preserved.
- **Domain Accessors**: High-level properties for clean access:
  - `trace.planner_output`
  - `trace.retrieval_output`
  - `trace.evidence_output`
  - `trace.critical_output`
  - `trace.validator_result`
  - `trace.peer_result`
  - `trace.guard_decision`
  - `trace.recovery_events`
  - `trace.synthesis_output`

---

## 5. Logged Pipeline Events
The pipeline logs events across all stages:

### Validator Events
- Sender: `Validator` | Receiver: `Guard`
- Payload: `{"valid": bool, "reason": str, "failed_checks": list[str]}`

### Peer Consistency Events
- Sender: `PeerConsistency` | Receiver: `Guard`
- Payload: `{"disagreement_score": float, "flagged_claim_pairs": list, "debug_info": Optional[list]}`

### Guard Events
- Sender: `Guard` | Receiver: `Pipeline`
- Payload: `{"decision": "ALLOW"|"RECOVER"|"ABSTAIN", "triggered_by": list[str], "explanation": str}`

### Recovery Events
- Sender: `Recovery` | Receiver: `Evidence`
- Payload: `{"recovered": bool, "verified": bool, "abstained": bool, "triggered_by": list[str]}`

### Final Synthesis Events
- Sender: `Planner` | Receiver: `FinalReport`
- Payload: `{"summary": str, "supporting_claims": list, "abstained": bool}`

---

## 6. Failure Localization Algorithm
The `localize(trace: ExecutionTrace)` function synthesizes trace signals to attribute failure to a responsible agent and handoff:

```text
                        ExecutionTrace
                              |
            +-----------------+-----------------+
            |                                   |
    Validator Result                    Peer Consistency Result
    (valid, failed_checks)              (disagreement_score, flagged_pairs)
            |                                   |
            +-----------------+-----------------+
                              |
                        Guard Decision
                  (decision, triggered_by)
                              |
                        Recovery Events
                      (recovered, verified)
                              |
                              v
                  Diagnostic Decision Tree
                              |
      +-----------------------+-----------------------+
      |                       |                       |
 Dual Signal             Sequential Only          Peer Only
(both flagged)          (validator fails)       (disagreement > 0.70)
      |                       |                       |
Evidence -> Validator   Evidence -> Validator   Evidence <-> Critical
(Confidence: 0.92-0.95) (Confidence: 0.82-0.92) (Confidence: 0.75-0.95)
```

Rules:
1. **Dual Signal**: If validator failed and peer disagreement $> 0.70$, failure is attributed to `Evidence` at `evidence->validator` with highest confidence ($0.92$ to $0.95$).
2. **Sequential Only**: If validator failed but peer is clean, failure is attributed to `Evidence` at `evidence->validator`. If the only failed check is `semantic`, diagnosed as semantic drift from planner intent.
3. **Peer Only**: If peer disagreement $> 0.70$ while sequential checks passed, failure is localized to `evidence<->critical` inter-agent handoff.
4. **Clean Run**: If all checks passed and guard allowed, returns `agent="none"`, `handoff="none"`, `confidence=1.0`.

---

## 7. Attribution Confidence Calculation
Confidence is mathematically calibrated based on signal strength and multi-detector corroboration:
- **Corroborated Dual Detection**: $0.92 \le \text{confidence} \le 0.95$ (boosted if recovery successfully verified the fix).
- **Structural / Citation Omission**: $0.86 \le \text{confidence} \le 0.92$.
- **Semantic Drift Only**: $0.82 \le \text{confidence} \le 0.88$.
- **Inter-Agent Contradiction**: $\text{confidence} = \min(0.95, \max(0.75, \text{disagreement_score}))$.
- **Uncorroborated Guard Override**: $0.60$ (signals divergence between raw check and decision).
- **Clean Baseline**: $1.0$.

---

## 8. Empirical Detection Latency
Detection latency is computed from microsecond-accurate ISO timestamps:
$$\text{Latency} = t_{\text{detection\_event}} - t_{\text{handoff\_event}}$$
Where:
- $t_{\text{handoff\_event}}$: Timestamp when `Evidence` submitted candidate claims to `HandoffValidator`.
- $t_{\text{detection\_event}}$: Timestamp when `Validator` or `PeerConsistency` emitted the flagging result.

If no fault occurred or timestamps are missing, `compute_detection_latency` returns `None`.

---

## 9. Attribution Accuracy Utility
The `attribution_accuracy(rows, traces=None)` function provides empirical evaluation for benchmarking:
- Compares predicted handoff against `row.fault.injected_at`.
- Handles handoff aliasing (e.g., mapping `evidence->validator` and `evidence<->critical` to the shared Evidence output handoff).
- Returns total evaluations, correct localizations, overall accuracy, and stratified accuracy by fault type and handoff.

---

## 10. Limitations
1. **Unlogged Intermediates**: Latency can only be calculated between points where `log_message` is called; sub-millisecond agent-internal thinking time is not exposed.
2. **Confounded Multiple Failures**: If both Evidence and Critical make subtle errors simultaneously, the system prioritizes the primary handoff (`evidence->validator`).
3. **Clock Skew in Distributed Settings**: Currently assumes a synchronized system clock across threads/processes.

---

## 11. Test Coverage
- `tests/test_monitoring.py`: 15 comprehensive unit tests:
  - Single run trace loading
  - Multiple run grouping
  - Out-of-order chronological sorting
  - Sequential failure attribution
  - Peer contradiction attribution
  - Dual failure attribution
  - Clean run attribution
  - Detection latency calculation
  - Detection latency on clean runs
  - Corrupt JSON line handling
  - Empty log file handling
  - Missing run ID querying
  - Attribution accuracy statistics
  - Missing message fields robustness
  - Multiple simultaneous failure signals
