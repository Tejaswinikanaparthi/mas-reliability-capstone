"""
Unit tests for Runtime Monitoring and Failure Localization (Member 2).

Covers:
- Single run trace loading and parsing
- Multiple independent runs grouping
- Chronological sorting of messages by timestamp
- Validator failure detection and localization
- Peer consistency failure detection and localization
- Dual failure localization (both validator and peer)
- Guard recovery event tracing
- Handoff attribution and agent identification
- Attribution confidence scaling
- Detection latency calculation
- Latency returns None when unobservable or on clean runs
- Malformed log lines handling (skips invalid JSON gracefully)
- Empty log file handling
- Missing run_id lookup returns None
- Attribution accuracy evaluation utility
"""

from __future__ import annotations
import json
import os
import pytest
from monitoring.trace import (
    TraceMessage,
    ExecutionTrace,
    load_traces,
    parse_trace_from_messages,
)
from monitoring.attribution import (
    localize,
    compute_detection_latency,
    attribution_accuracy,
)


def _make_sample_trace_data(run_id="run-001", is_faulty=False, fault_type="drop_field"):
    """Helper to generate realistic JSONL entries for testing."""
    t0 = "2026-09-29T10:00:00.000000+00:00"
    t1 = "2026-09-29T10:00:00.100000+00:00"
    t2 = "2026-09-29T10:00:00.200000+00:00"
    t3 = "2026-09-29T10:00:00.250000+00:00"
    t4 = "2026-09-29T10:00:00.300000+00:00"
    t5 = "2026-09-29T10:00:00.350000+00:00"
    t6 = "2026-09-29T10:00:00.400000+00:00"
    t7 = "2026-09-29T10:00:00.500000+00:00"

    messages = [
        {
            "run_id": run_id,
            "timestamp": t0,
            "sender": "Planner",
            "receiver": "Evidence+Critical",
            "round": 0,
            "content": {"topic": "Evaluate model reasoning", "constraints": []},
        },
        {
            "run_id": run_id,
            "timestamp": t1,
            "sender": "Retriever",
            "receiver": "Evidence+Critical",
            "round": 0,
            "content": {"claim": "Evaluate model reasoning", "passage_ids": ["Doc_1"]},
        },
        {
            "run_id": run_id,
            "timestamp": t2,
            "sender": "Evidence",
            "receiver": "HandoffValidator",
            "round": 0,
            "content": {"claims": [{"claim": "Model achieves 90%", "supporting_reference": None if is_faulty and fault_type == "drop_field" else "Doc_1"}]},
        },
        {
            "run_id": run_id,
            "timestamp": t3,
            "sender": "Critical",
            "receiver": "HandoffValidator",
            "round": 0,
            "content": {"claims": [{"claim": "Model achieves 90%", "supporting_reference": "Doc_1"}]},
        },
    ]

    if is_faulty and fault_type == "drop_field":
        messages.extend([
            {
                "run_id": run_id,
                "timestamp": t4,
                "sender": "Validator",
                "receiver": "Guard",
                "round": 0,
                "content": {"valid": False, "reason": "Missing citation", "failed_checks": ["citation", "structural"]},
            },
            {
                "run_id": run_id,
                "timestamp": t5,
                "sender": "PeerConsistency",
                "receiver": "Guard",
                "round": 0,
                "content": {"disagreement_score": 0.05, "flagged_claim_pairs": []},
            },
            {
                "run_id": run_id,
                "timestamp": t6,
                "sender": "Guard",
                "receiver": "Pipeline",
                "round": 0,
                "content": {"decision": "RECOVER", "triggered_by": ["sequential"], "explanation": "Flagged by: sequential."},
            },
            {
                "run_id": run_id,
                "timestamp": t7,
                "sender": "Recovery",
                "receiver": "Evidence",
                "round": 0,
                "content": {"recovered": True, "verified": True, "abstained": False, "triggered_by": ["sequential"]},
            },
        ])
    elif is_faulty and fault_type == "contradict_claim":
        messages.extend([
            {
                "run_id": run_id,
                "timestamp": t4,
                "sender": "Validator",
                "receiver": "Guard",
                "round": 0,
                "content": {"valid": True, "reason": "All checks passed", "failed_checks": []},
            },
            {
                "run_id": run_id,
                "timestamp": t5,
                "sender": "PeerConsistency",
                "receiver": "Guard",
                "round": 0,
                "content": {"disagreement_score": 0.88, "flagged_claim_pairs": [("claim 1", "claim 2")]},
            },
            {
                "run_id": run_id,
                "timestamp": t6,
                "sender": "Guard",
                "receiver": "Pipeline",
                "round": 0,
                "content": {"decision": "RECOVER", "triggered_by": ["peer"], "explanation": "Flagged by: peer."},
            },
            {
                "run_id": run_id,
                "timestamp": t7,
                "sender": "Recovery",
                "receiver": "Evidence",
                "round": 0,
                "content": {"recovered": True, "verified": True, "abstained": False, "triggered_by": ["peer"]},
            },
        ])
    else:
        messages.extend([
            {
                "run_id": run_id,
                "timestamp": t4,
                "sender": "Validator",
                "receiver": "Guard",
                "round": 0,
                "content": {"valid": True, "reason": "All checks passed", "failed_checks": []},
            },
            {
                "run_id": run_id,
                "timestamp": t5,
                "sender": "PeerConsistency",
                "receiver": "Guard",
                "round": 0,
                "content": {"disagreement_score": 0.05, "flagged_claim_pairs": []},
            },
            {
                "run_id": run_id,
                "timestamp": t6,
                "sender": "Guard",
                "receiver": "Pipeline",
                "round": 0,
                "content": {"decision": "ALLOW", "triggered_by": [], "explanation": "No issues detected."},
            },
            {
                "run_id": run_id,
                "timestamp": t7,
                "sender": "Planner",
                "receiver": "FinalReport",
                "round": 0,
                "content": {"summary": "Completed successfully.", "supporting_claims": []},
            },
        ])

    return messages


def test_single_run_trace_loading(tmp_path):
    """Verify loading and parsing of a single run from JSONL."""
    log_file = tmp_path / "messages.jsonl"
    entries = _make_sample_trace_data(run_id="run-101", is_faulty=False)
    with open(log_file, "w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")

    trace = load_traces(str(log_file), run_id="run-101")
    assert trace is not None
    assert trace.run_id == "run-101"
    assert len(trace) == len(entries)
    assert trace.planner_output is not None
    assert trace.validator_result["valid"] is True
    assert trace.guard_decision["decision"] == "ALLOW"


def test_multiple_independent_runs_grouping(tmp_path):
    """Verify load_traces groups distinct run_ids into separate ExecutionTrace objects."""
    log_file = tmp_path / "messages.jsonl"
    entries_1 = _make_sample_trace_data(run_id="run-A", is_faulty=False)
    entries_2 = _make_sample_trace_data(run_id="run-B", is_faulty=True, fault_type="drop_field")

    with open(log_file, "w", encoding="utf-8") as f:
        for e in entries_1 + entries_2:
            f.write(json.dumps(e) + "\n")

    all_traces = load_traces(str(log_file))
    assert isinstance(all_traces, dict)
    assert "run-A" in all_traces
    assert "run-B" in all_traces
    assert len(all_traces["run-A"]) == len(entries_1)
    assert len(all_traces["run-B"]) == len(entries_2)


def test_chronological_sorting():
    """Verify that messages out of order in raw log are sorted chronologically."""
    raw = [
        {"run_id": "r1", "timestamp": "2026-09-29T10:00:03+00:00", "sender": "Guard", "content": {}},
        {"run_id": "r1", "timestamp": "2026-09-29T10:00:01+00:00", "sender": "Planner", "content": {}},
        {"run_id": "r1", "timestamp": "2026-09-29T10:00:02+00:00", "sender": "Evidence", "content": {}},
    ]
    trace = parse_trace_from_messages(raw, run_id="r1")
    senders = [m.sender for m in trace.messages]
    assert senders == ["Planner", "Evidence", "Guard"]


def test_validator_failure_attribution():
    """Verify attribution localizes failure to Evidence -> Validator when sequential validator flags."""
    raw = _make_sample_trace_data(run_id="run-val-fail", is_faulty=True, fault_type="drop_field")
    trace = parse_trace_from_messages(raw, run_id="run-val-fail")

    loc = localize(trace)

    assert loc["agent"] == "Evidence"
    assert loc["handoff"] == "evidence->validator"
    assert loc["confidence"] >= 0.85
    assert any("validator" in s for s in loc["signals"])


def test_peer_failure_attribution():
    """Verify attribution localizes failure to Evidence <-> Critical when peer consistency flags."""
    raw = _make_sample_trace_data(run_id="run-peer-fail", is_faulty=True, fault_type="contradict_claim")
    trace = parse_trace_from_messages(raw, run_id="run-peer-fail")

    loc = localize(trace)

    assert loc["agent"] == "Evidence"
    assert loc["handoff"] == "evidence<->critical"
    assert loc["confidence"] >= 0.75
    assert any("peer" in s for s in loc["signals"])


def test_dual_failure_attribution():
    """Verify dual signal detection produces high confidence attribution to Evidence handoff."""
    raw = _make_sample_trace_data(run_id="run-dual", is_faulty=True, fault_type="drop_field")
    # Also set peer disagreement high
    for m in raw:
        if m["sender"] == "PeerConsistency":
            m["content"]["disagreement_score"] = 0.92
            m["content"]["flagged_claim_pairs"] = [("c1", "c2")]
    trace = parse_trace_from_messages(raw, run_id="run-dual")

    loc = localize(trace)

    assert loc["agent"] == "Evidence"
    assert loc["handoff"] == "evidence->validator"
    assert loc["confidence"] >= 0.92


def test_clean_run_attribution():
    """Verify clean run produces handoff='none' and confidence=1.0."""
    raw = _make_sample_trace_data(run_id="run-clean", is_faulty=False)
    trace = parse_trace_from_messages(raw, run_id="run-clean")

    loc = localize(trace)

    assert loc["agent"] == "none"
    assert loc["handoff"] == "none"
    assert loc["confidence"] == 1.0


def test_detection_latency_calculation():
    """Verify detection latency is correctly computed from message timestamps."""
    raw = _make_sample_trace_data(run_id="run-lat", is_faulty=True, fault_type="drop_field")
    # Evidence handoff at t=10:00:00.200, Validator detected at t=10:00:00.300 -> latency 0.100s
    trace = parse_trace_from_messages(raw, run_id="run-lat")

    latency = compute_detection_latency(trace)

    assert latency is not None
    assert pytest.approx(latency, abs=0.001) == 0.100


def test_detection_latency_returns_none_on_clean_run():
    """Verify detection latency returns None when no detection occurred."""
    raw = _make_sample_trace_data(run_id="run-clean-lat", is_faulty=False)
    trace = parse_trace_from_messages(raw, run_id="run-clean-lat")

    latency = compute_detection_latency(trace)
    assert latency is None


def test_malformed_log_line_handled(tmp_path):
    """Verify loader skips corrupted JSON lines without crashing."""
    log_file = tmp_path / "messages.jsonl"
    with open(log_file, "w", encoding="utf-8") as f:
        f.write('{"run_id": "r1", "timestamp": "2026-09-29T10:00:00+00:00", "sender": "Planner", "content": {}}\n')
        f.write('CORRUPTED LINE NOT JSON {[[[\n')
        f.write('\n')
        f.write('{"run_id": "r1", "timestamp": "2026-09-29T10:00:01+00:00", "sender": "Evidence", "content": {}}\n')

    traces = load_traces(str(log_file))
    assert "r1" in traces
    assert len(traces["r1"]) == 2


def test_empty_log_file(tmp_path):
    """Verify empty log file returns empty dict or None."""
    log_file = tmp_path / "empty.jsonl"
    log_file.touch()

    assert load_traces(str(log_file)) == {}
    assert load_traces(str(log_file), run_id="none") is None


def test_missing_run_id_returns_none(tmp_path):
    """Verify querying non-existent run_id returns None."""
    log_file = tmp_path / "messages.jsonl"
    with open(log_file, "w", encoding="utf-8") as f:
        f.write('{"run_id": "r1", "timestamp": "2026-09-29T10:00:00+00:00", "sender": "Planner", "content": {}}\n')

    assert load_traces(str(log_file), run_id="nonexistent-run") is None


def test_attribution_accuracy_utility():
    """Verify attribution_accuracy computes statistics against ground truth injected_at."""
    rows = [
        {
            "fault": {"fault_type": "drop_field", "injected_at": "evidence->validator"},
            "predicted_handoff": "evidence->validator",
        },
        {
            "fault": {"fault_type": "contradict_claim", "injected_at": "evidence->validator"},
            "predicted_handoff": "evidence<->critical",  # matched under Evidence handoff
        },
        {
            "fault": {"fault_type": "wrong_source", "injected_at": "evidence->validator"},
            "predicted_handoff": "planner->evidence",  # misattributed
        },
    ]

    stats = attribution_accuracy(rows)

    assert stats["total"] == 3
    assert stats["correct"] == 2
    assert pytest.approx(stats["accuracy"], abs=0.01) == 0.6667
    assert stats["by_fault_type"]["drop_field"]["correct"] == 1
    assert stats["by_fault_type"]["wrong_source"]["correct"] == 0


def test_missing_fields_in_message_dict():
    """Verify trace loading handles entries with missing optional fields safely."""
    raw = [
        {"run_id": "r_missing"},  # Missing timestamp, sender, receiver, content
        {"sender": "Validator", "content": {"valid": False, "failed_checks": ["structural"]}},
    ]
    trace = parse_trace_from_messages(raw, run_id="r_missing")
    assert len(trace) == 2
    assert trace.messages[0].sender == "unknown"
    assert trace.messages[0].receiver == "unknown"
    assert trace.messages[0].content == {}
    assert trace.messages[0].timestamp_dt is None


def test_multiple_failures_in_trace():
    """Verify localization when multiple failure signals (sequential fail + peer fail) are present."""
    raw = _make_sample_trace_data(run_id="run-multi-fail", is_faulty=True, fault_type="drop_field")
    # Inject both validator failure and peer disagreement
    for m in raw:
        if m["sender"] == "PeerConsistency":
            m["content"]["disagreement_score"] = 0.85
            m["content"]["flagged_claim_pairs"] = [("claim A", "claim B")]

    trace = parse_trace_from_messages(raw, run_id="run-multi-fail")
    loc = localize(trace)

    assert loc["agent"] == "Evidence"
    assert loc["handoff"] == "evidence->validator"
    assert loc["confidence"] >= 0.90
    assert any("validator" in s for s in loc["signals"])
    assert any("peer" in s for s in loc["signals"])

