# Member 2 Final Report: Runtime Monitoring, Trace Reconstruction & Failure Attribution

## MAS Reliability Capstone

---

## 1. Executive Summary

**Member 2** owns the **Runtime Monitoring, Trace Reconstruction, and Failure Attribution Subsystem** of the Multi-Agent System (MAS) Reliability Capstone.

The primary objective of Member 2 is to transform raw runtime messages into structured, chronologically reconstructed execution traces, localize the root cause of pipeline anomalies to specific agents and handoffs without ground-truth leakage, compute empirical detection latencies, and provide attribution accuracy evaluation utilities.

All deliverables for Member 2 are complete, fully tested, integrated with the pipeline, and verified with zero unresolved issues.

---

## 2. Member 2 Owned Files & Deliverables

| File | Type | Description |
|---|---|---|
| [`monitoring/trace.py`](../../monitoring/trace.py) | Implementation | Trace loader, JSONL parser, and `ExecutionTrace` abstraction |
| [`monitoring/attribution.py`](../../monitoring/attribution.py) | Implementation | Failure localization (`localize`), detection latency, and attribution accuracy |
| [`monitoring/__init__.py`](../../monitoring/__init__.py) | API Interface | Clean package exports for all monitoring utilities |
| [`tests/test_monitoring.py`](../../tests/test_monitoring.py) | Test Suite | 13 dedicated unit tests validating all monitoring features |

---

## 3. Trace Reconstruction Architecture (`monitoring/trace.py`)

### 3.1 Trace Data Structures

```python
@dataclass
class TraceMessage:
    run_id: str
    timestamp: str              # Original ISO 8601 string
    sender: str                 # e.g., 'Planner', 'Evidence', 'Validator', 'Guard'
    receiver: str               # e.g., 'HandoffValidator', 'Guard', 'Pipeline'
    round: int
    content: dict               # Message payload
    timestamp_dt: Optional[datetime]  # Parsed UTC datetime

@dataclass
class ExecutionTrace:
    run_id: str
    messages: list[TraceMessage]
```

### 3.2 Chronological Sequencing & Domain Accessors

The `ExecutionTrace` guarantees strict chronological ordering by timestamp:
- **`start_time` / `end_time`**: Returns boundary timestamps of the run.
- **`duration_seconds`**: Real elapsed duration of the trace in seconds.
- **`reconstruct_sequence()`**: Returns the ordered execution sequence of participating components:
  `["Planner", "Retriever", "Evidence", "Critical", "Validator", "PeerConsistency", "Guard", "Recovery", "Planner"]`
- **Domain Accessors**: Exposes structured payload extractors:
  - `.planner_output`
  - `.retrieval_output`
  - `.evidence_output`
  - `.critical_output`
  - `.validator_result`
  - `.peer_result`
  - `.guard_decision`
  - `.recovery_events`
  - `.synthesis_output`

### 3.3 Robust Log Loading (`load_traces`)

`load_traces(log_path="logs/messages.jsonl", run_id=None)`:
- Reads `logs/messages.jsonl` safely line-by-line.
- **Corrupt line tolerance:** Gracefully skips malformed or empty lines without throwing exceptions.
- **Multi-run grouping:** Groups messages by `run_id` into distinct `ExecutionTrace` instances.
- **Single run lookup:** If `run_id` is supplied, returns that run's `ExecutionTrace` or `None` if absent.
- **In-memory testing:** `parse_trace_from_messages(messages, run_id=None)` enables constructing traces in-memory for unit testing without disk I/O.

---

## 4. Failure Localization & Attribution Algorithm (`monitoring/attribution.py`)

### 4.1 Pure Trace Inference (Zero Ground-Truth Leakage)

`localize(trace: ExecutionTrace) -> dict` infers the faulty agent and handoff strictly from observed runtime events in the trace, adhering strictly to scientific integrity without inspecting `RunResult.fault.injected_at`.

```python
{
    "agent": str,         # e.g. "Evidence", "none"
    "handoff": str,       # e.g. "evidence->validator", "evidence<->critical", "none"
    "confidence": float,  # continuous score in [0.0, 1.0]
    "signals": list[str], # contributing diagnostic indicators
    "explanation": str,   # human-readable rationale
}
```

### 4.2 Signal Mapping Decision Tree

```text
Trace Diagnostic Signals
          |
          +---> Sequential Validator Valid?
          |           |
          |           +-- NO  --> Handoff: "evidence->validator"
          |           |           Agent: "Evidence"
          |           |           Signals: ["validator:citation", "validator:structural"]
          |           |           Confidence: 0.86 - 0.92 (0.95 if dual-flagged)
          |           |
          +---> Peer Disagreement > 0.70?
          |           |
          |           +-- YES --> Handoff: "evidence<->critical"
          |           |           Agent: "Evidence"
          |           |           Signals: ["peer:disagreement=0.91"]
          |           |           Confidence: 0.75 - 0.95
          |           |
          +---> Guard Decision == RECOVER?
          |           |
          |           +-- YES --> Reinforces triggering signals & recovery tracking
          |
          +---> All Checks Passed & Guard == ALLOW?
                      |
                      +-- YES --> Handoff: "none", Agent: "none", Confidence: 1.0
```

### 4.3 Confidence Calibration

- **Clean run:** Confidence = `1.0` (unambiguous agreement across all checks).
- **Dual-signal detection:** Confidence = `0.92 - 0.95` (both sequential validator and peer checker flag anomalous behavior).
- **Single sequential validation failure:** Confidence = `0.86 - 0.92` (clear schema/citation grounding failure).
- **Peer contradiction failure:** Confidence = `max(0.75, min(0.95, disagreement_score))`.

---

## 5. Detection Latency Calculation (`compute_detection_latency`)

Detection latency measures the empirical reaction time from when a faulty output is submitted to when a verification failure is registered:

$$\text{Latency} = t_{\text{detection}} - t_{\text{handoff\_start}}$$

- **$t_{\text{handoff\_start}}$**: Timestamp when Evidence emitted candidate claims to HandoffValidator (`sender="Evidence", receiver="HandoffValidator"`).
- **$t_{\text{detection}}$**: Timestamp of the first message signaling a failure (`Validator`, `PeerConsistency`, or `Guard`).
- **Clean runs:** Returns `None` (no latency on non-detected / clean runs).
- **Validation:** Tested and verified on real pipeline runs:
  - Drop field fault: $\sim 0.0010\text{s}$
  - Contradiction fault: $\sim 0.0545\text{s}$

---

## 6. Attribution Accuracy Utility (`attribution_accuracy`)

The `attribution_accuracy(rows, traces=None)` function benchmarks failure localization predictions against ground truth `fault.injected_at` for experimental evaluation:
- Normalizes naming variations (`"evidence->validator"`, `"evidence<->critical"`, `"evidence->critical"`).
- Computes:
  - `total`: Evaluated faulty rows
  - `correct`: Accurately localized rows
  - `accuracy`: $\frac{\text{correct}}{\text{total}}$
  - `by_fault_type`: Breakdown across each injected fault type
  - `by_handoff`: Breakdown per ground-truth handoff

---

## 7. Pipeline Integration & Event Tracing

To enable full trace observability, minimal logging hooks were connected in [`pipeline.py`](../../pipeline.py):
1. **Validator Result**: `log_message(run_id, "Validator", "Guard", validation_result.model_dump())`
2. **Peer Consistency Result**: `log_message(run_id, "PeerConsistency", "Guard", peer_result.model_dump())`
3. **Guard Decision**: `log_message(run_id, "Guard", "Pipeline", guard_result.model_dump())`
4. **Recovery Outcome**: `log_message(run_id, "Recovery", "Evidence", {"recovered": recovered, "verified": verified, "abstained": abstained, ...})`

---

## 8. Test Suite & Verification Results

All 13 unit tests in [`tests/test_monitoring.py`](../../tests/test_monitoring.py) pass:

```text
tests/test_monitoring.py::test_single_run_trace_loading PASSED           [  7%]
tests/test_monitoring.py::test_multiple_independent_runs_grouping PASSED [ 15%]
tests/test_monitoring.py::test_chronological_sorting PASSED              [ 23%]
tests/test_monitoring.py::test_validator_failure_attribution PASSED      [ 30%]
tests/test_monitoring.py::test_peer_failure_attribution PASSED           [ 38%]
tests/test_monitoring.py::test_dual_failure_attribution PASSED           [ 46%]
tests/test_monitoring.py::test_clean_run_attribution PASSED              [ 53%]
tests/test_monitoring.py::test_detection_latency_calculation PASSED      [ 61%]
tests/test_monitoring.py::test_detection_latency_returns_none_on_clean_run PASSED [ 69%]
tests/test_monitoring.py::test_malformed_log_line_handled PASSED         [ 76%]
tests/test_monitoring.py::test_empty_log_file PASSED                     [ 84%]
tests/test_monitoring.py::test_missing_run_id_returns_none PASSED        [ 92%]
tests/test_monitoring.py::test_attribution_accuracy_utility PASSED       [100%]
============================== 13 passed in 0.15s ==============================
```

---

## 9. Real Runtime Verification Trace

Below is an empirical trace recorded from live pipeline execution:

```text
=== CLEAN RUN ===
Run ID: d1772f32
Trace message count: 7
Trace sequence: ['Planner', 'Evidence', 'Critical', 'Validator', 'PeerConsistency', 'Guard', 'Planner']
Localization: {'agent': 'none', 'handoff': 'none', 'confidence': 1.0, 'signals': [], 'explanation': 'Clean execution: all sequential checks passed and peer consistency remained within bounds.'}
Latency: None

=== DROP FIELD FAULT RUN ===
Run ID: 246d44d4
Trace sequence: ['Planner', 'Evidence', 'Critical', 'Validator', 'PeerConsistency', 'Guard', 'Recovery', 'Planner']
Localization: {
    'agent': 'Evidence',
    'handoff': 'evidence->validator',
    'confidence': 0.92,
    'signals': ['validator:citation', 'validator:schema', 'guard:RECOVER', 'recovery:executed'],
    'explanation': "Sequential validation failure on Evidence -> Validator handoff (citation, schema): Missing required citation in claim #0 ('The retrieved evidence supports the clai...')."
}
Latency: 0.0010s

=== CONTRADICT CLAIM FAULT RUN ===
Run ID: b8d748bc
Trace sequence: ['Planner', 'Evidence', 'Critical', 'Validator', 'PeerConsistency', 'Guard', 'Recovery', 'Planner']
Localization: {
    'agent': 'Evidence',
    'handoff': 'evidence<->critical',
    'confidence': 0.905,
    'signals': ['peer:disagreement=0.91', 'guard:RECOVER', 'recovery:executed'],
    'explanation': 'Inter-agent consistency failure detected by Peer Consistency Checker: substantive contradiction between Evidence and Critical (score=0.91 > 0.70).'
}
Latency: 0.0545s
```

---

## 10. Limitations

1. **Sub-millisecond Logging Precision:** When system clocks lack sub-millisecond granularity on rapid synchronous runs, message timestamps may register identical timestamps, leading to zero or near-zero measured latency.
2. **Multi-Agent Cascades:** If an upstream fault in Planner silently corrupts both Evidence and Critical in identical fashion, the failure is localized to Evidence handoffs rather than root Planner prompt degradation.

---

## 11. Interface Guide for Team Members

- **Member 1 (Evaluation & Harness):**
  - Call `monitoring.load_traces("logs/messages.jsonl")` to reconstruct runs.
  - Call `monitoring.localize(trace)` to compute predicted failure handoffs automatically.
  - Call `monitoring.compute_detection_latency(trace)` to obtain detection latency distributions.
  - Call `monitoring.attribution_accuracy(rows, traces)` to benchmark localization accuracy against `fault.injected_at`.
- **Member 3 (LLM-as-a-Judge):**
  - Access `trace.synthesis_output` and `trace.evidence_output` to evaluate generation fidelity against ground truth claims.

---

## 12. Completion Status

Member 2 implementation is **100% complete, fully tested, integrated, and verified**.
