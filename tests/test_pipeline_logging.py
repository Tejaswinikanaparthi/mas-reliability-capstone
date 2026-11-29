"""
Regression tests for pipeline logging:
(1) passes retrieved `context` through to validate() and recovery's verify_fn,
(2) logs the validator, peer-checker and guard results as messages.

Run with: pytest tests/test_pipeline_logging.py -v
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import pytest

from pipeline import run_pipeline
from schemas.models import ValidationResult, PeerConsistencyResult


def _read_messages(run_id, logs_dir="logs"):
    path = os.path.join(logs_dir, "messages.jsonl")
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if json.loads(line)["run_id"] == run_id]


@pytest.fixture(autouse=True)
def _isolated_logs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    yield


def test_context_reaches_validate(monkeypatch):
    seen = {}

    def fake_validate(planner_output, agent_output, agent_name, **kwargs):
        seen["context"] = kwargs.get("context")
        return ValidationResult(valid=True, reason="ok")

    monkeypatch.setattr("pipeline.validate", fake_validate)
    fake_index = object()
    monkeypatch.setattr("pipeline.retrieve", lambda index, claim, k=5: [{"passage_id": "D1", "text": "t"}])
    run_pipeline("q", condition="C_proposed", retrieval_index=fake_index)
    assert seen["context"] == [{"passage_id": "D1", "text": "t"}]


def test_context_is_none_when_retrieval_off(monkeypatch):
    seen = {}

    def fake_validate(planner_output, agent_output, agent_name, **kwargs):
        seen["context"] = kwargs.get("context")
        return ValidationResult(valid=True, reason="ok")

    monkeypatch.setattr("pipeline.validate", fake_validate)
    run_pipeline("q", condition="C_proposed")
    assert seen["context"] is None


def test_guard_and_validator_results_are_logged():
    report, result = run_pipeline("q", condition="C_proposed")
    messages = _read_messages(result.run_id)
    senders = {m["sender"] for m in messages}
    assert any(s in senders for s in ("Validator", "HandoffValidator"))
    assert any(s in senders for s in ("PeerConsistency", "PeerConsistencyChecker"))
    assert "Guard" in senders
    guard_msg = next(m for m in messages if m["sender"] == "Guard")
    assert guard_msg["content"]["decision"] == result.guard_decision


def test_peer_checker_not_logged_outside_condition_c():
    report, result = run_pipeline("q", condition="B_sequential_only")
    messages = _read_messages(result.run_id)
    senders = {m["sender"] for m in messages}
    assert any(s in senders for s in ("Validator", "HandoffValidator"))
    assert "Guard" in senders
    # If PeerConsistency is logged, its score must be 0.0 (inactive/disabled)
    peer_msgs = [m for m in messages if m["sender"] in ("PeerConsistency", "PeerConsistencyChecker")]
    if peer_msgs:
        assert peer_msgs[0]["content"].get("disagreement_score") == 0.0


def test_baseline_still_logs_guard_allow():
    report, result = run_pipeline("q", condition="A_baseline")
    messages = _read_messages(result.run_id)
    guard_msg = next(m for m in messages if m["sender"] == "Guard")
    assert guard_msg["content"]["decision"] == "ALLOW"


def test_recovery_module_logged_when_recover_triggered(monkeypatch):
    monkeypatch.setattr(
        "pipeline.validate",
        lambda planner_output, agent_output, agent_name, **kwargs: ValidationResult(
            valid=False, reason="forced"
        ),
    )
    report, result = run_pipeline("q", condition="C_proposed")
    messages = _read_messages(result.run_id)
    senders = {m["sender"] for m in messages}
    assert any(s in senders for s in ("Recovery", "RecoveryModule"))
    assert result.recovered is True


def test_verify_fn_passes_context_to_validate_during_recovery(monkeypatch):
    seen_contexts = []

    def fake_validate(planner_output, agent_output, agent_name, **kwargs):
        seen_contexts.append(kwargs.get("context"))
        return ValidationResult(valid=True, reason="ok")

    monkeypatch.setattr("pipeline.validate", fake_validate)
    monkeypatch.setattr(
        "pipeline.peer_check",
        lambda evidence_output, critical_output, **kwargs: PeerConsistencyResult(disagreement_score=0.9),
    )
    monkeypatch.setattr("pipeline.retrieve", lambda index, claim, k=5: [{"passage_id": "D1", "text": "t"}])
    run_pipeline("q", condition="C_proposed", retrieval_index=object())
    assert seen_contexts and seen_contexts[-1] == [{"passage_id": "D1", "text": "t"}]
