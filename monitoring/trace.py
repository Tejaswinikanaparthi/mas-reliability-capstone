"""
OWNER: Member 2

Execution Trace Reconstruction and Loading.
Parses runtime logs (messages.jsonl) into structured, chronologically sorted
ExecutionTrace objects for runtime analysis, failure localization, and latency calculation.

Handles missing files, corrupted JSON lines, and missing timestamps safely.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import os
from typing import Optional, Any


def _parse_iso_timestamp(ts_str: Optional[str]) -> Optional[datetime]:
    """Safely parses an ISO 8601 timestamp string into a datetime object."""
    if not ts_str:
        return None
    try:
        # datetime.fromisoformat handles formats like "2026-09-29T11:40:00+00:00"
        return datetime.fromisoformat(ts_str)
    except Exception:
        return None


@dataclass
class TraceMessage:
    """Represents a single message exchange recorded in the MAS execution trace."""
    run_id: str
    timestamp: str
    sender: str
    receiver: str
    round: int
    content: dict = field(default_factory=dict)
    timestamp_dt: Optional[datetime] = None

    def __post_init__(self):
        if self.timestamp_dt is None:
            self.timestamp_dt = _parse_iso_timestamp(self.timestamp)


@dataclass
class ExecutionTrace:
    """
    Represents the full reconstructed execution trace for a single run_id.
    Maintains messages in chronological order and exposes convenient domain accessors.
    """
    run_id: str
    messages: list[TraceMessage] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.messages)

    @property
    def start_time(self) -> Optional[datetime]:
        """Timestamp of the first message in the trace."""
        for msg in self.messages:
            if msg.timestamp_dt is not None:
                return msg.timestamp_dt
        return None

    @property
    def end_time(self) -> Optional[datetime]:
        """Timestamp of the last message in the trace."""
        for msg in reversed(self.messages):
            if msg.timestamp_dt is not None:
                return msg.timestamp_dt
        return None

    @property
    def duration_seconds(self) -> Optional[float]:
        """Elapsed time in seconds between first and last message."""
        st = self.start_time
        et = self.end_time
        if st is not None and et is not None:
            return max(0.0, (et - st).total_seconds())
        return None

    def get_messages(
        self,
        sender: Optional[str] = None,
        receiver: Optional[str] = None,
    ) -> list[TraceMessage]:
        """Filters messages by sender, receiver, or both."""
        results = []
        for msg in self.messages:
            if sender is not None and msg.sender != sender:
                continue
            if receiver is not None and msg.receiver != receiver:
                continue
            results.append(msg)
        return results

    @property
    def planner_output(self) -> Optional[dict]:
        """Planner task decomposition output."""
        msgs = self.get_messages(sender="Planner", receiver="Evidence+Critical")
        return msgs[0].content if msgs else None

    @property
    def retrieval_output(self) -> Optional[dict]:
        """Passage retrieval event content."""
        msgs = self.get_messages(sender="Retriever")
        return msgs[0].content if msgs else None

    @property
    def evidence_output(self) -> Optional[dict]:
        """Evidence agent candidate output passed to handoff validator."""
        msgs = self.get_messages(sender="Evidence", receiver="HandoffValidator")
        return msgs[0].content if msgs else None

    @property
    def critical_output(self) -> Optional[dict]:
        """Critical agent output passed to handoff validator."""
        msgs = self.get_messages(sender="Critical", receiver="HandoffValidator")
        return msgs[0].content if msgs else None

    @property
    def validator_result(self) -> Optional[dict]:
        """Sequential validator evaluation result."""
        msgs = self.get_messages(sender="Validator", receiver="Guard")
        return msgs[0].content if msgs else None

    @property
    def peer_result(self) -> Optional[dict]:
        """Peer consistency checker evaluation result."""
        msgs = self.get_messages(sender="PeerConsistency", receiver="Guard")
        return msgs[0].content if msgs else None

    @property
    def guard_decision(self) -> Optional[dict]:
        """Handoff guard decision (ALLOW, RECOVER, ABSTAIN)."""
        msgs = self.get_messages(sender="Guard", receiver="Pipeline")
        return msgs[0].content if msgs else None

    @property
    def recovery_events(self) -> list[dict]:
        """All recovery events logged for this run."""
        return [m.content for m in self.get_messages(sender="Recovery")]

    @property
    def synthesis_output(self) -> Optional[dict]:
        """Final synthesized report."""
        msgs = self.get_messages(sender="Planner", receiver="FinalReport")
        return msgs[0].content if msgs else None

    def reconstruct_sequence(self) -> list[str]:
        """
        Returns the reconstructed chronological sequence of agent / module components.
        e.g. ['Planner', 'Retriever', 'Evidence', 'Critical', 'Validator', 'PeerConsistency', 'Guard', 'Planner']
        """
        return [m.sender for m in self.messages]

    def summary(self) -> dict[str, Any]:
        """Returns a high-level diagnostic summary of the trace."""
        return {
            "run_id": self.run_id,
            "message_count": len(self.messages),
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": self.duration_seconds,
            "sequence": self.reconstruct_sequence(),
            "guard_decision": (self.guard_decision or {}).get("decision"),
            "validator_valid": (self.validator_result or {}).get("valid"),
            "peer_disagreement": (self.peer_result or {}).get("disagreement_score"),
            "recovered": len(self.recovery_events) > 0,
        }


def parse_trace_from_messages(
    messages: list[dict],
    run_id: Optional[str] = None,
) -> ExecutionTrace:
    """
    Constructs an ExecutionTrace in-memory from a list of raw message dictionaries.
    Sorts chronologically and validates shapes safely.
    """
    parsed: list[TraceMessage] = []
    effective_run_id = run_id or "unknown"

    for entry in messages:
        if not isinstance(entry, dict):
            continue
        entry_run_id = str(entry.get("run_id", effective_run_id))
        if run_id is None:
            effective_run_id = entry_run_id
        timestamp_str = str(entry.get("timestamp", ""))
        ts_dt = _parse_iso_timestamp(timestamp_str)
        msg = TraceMessage(
            run_id=entry_run_id,
            timestamp=timestamp_str,
            sender=str(entry.get("sender", "unknown")),
            receiver=str(entry.get("receiver", "unknown")),
            round=int(entry.get("round", 0)),
            content=entry.get("content", {}) if isinstance(entry.get("content"), dict) else {},
            timestamp_dt=ts_dt,
        )
        parsed.append(msg)

    # Sort messages chronologically by timestamp (fallback to stable original order if timestamps missing)
    parsed.sort(key=lambda m: (m.timestamp_dt is None, m.timestamp_dt or datetime.min.replace(tzinfo=timezone.utc)))

    return ExecutionTrace(run_id=effective_run_id, messages=parsed)


def load_traces(
    log_path: str = "logs/messages.jsonl",
    run_id: Optional[str] = None,
) -> dict[str, ExecutionTrace] | Optional[ExecutionTrace]:
    """
    Loads runtime execution traces from a JSONL log file.

    Features:
      1. Parses each JSON entry safely; ignores corrupted or empty lines.
      2. Groups messages by run_id.
      3. Sorts messages in each trace chronologically.
      4. If run_id is provided, returns that specific ExecutionTrace (or None if not found).
      5. If run_id is None, returns a dictionary mapping run_id -> ExecutionTrace.

    Args:
        log_path: Path to the messages.jsonl log file.
        run_id: Optional target run_id to filter.

    Returns:
        dict[str, ExecutionTrace] or Optional[ExecutionTrace]
    """
    if not os.path.exists(log_path):
        return None if run_id is not None else {}

    grouped: dict[str, list[TraceMessage]] = {}

    try:
        with open(log_path, "r", encoding="utf-8") as f:
            for line_no, line in enumerate(f, start=1):
                clean_line = line.strip()
                if not clean_line:
                    continue
                try:
                    data = json.loads(clean_line)
                except Exception:
                    # Skip malformed line without crashing
                    continue

                if not isinstance(data, dict):
                    continue

                entry_run_id = str(data.get("run_id", "unknown"))
                if run_id is not None and entry_run_id != run_id:
                    continue

                ts_str = str(data.get("timestamp", ""))
                msg = TraceMessage(
                    run_id=entry_run_id,
                    timestamp=ts_str,
                    sender=str(data.get("sender", "unknown")),
                    receiver=str(data.get("receiver", "unknown")),
                    round=int(data.get("round", 0)),
                    content=data.get("content", {}) if isinstance(data.get("content"), dict) else {},
                    timestamp_dt=_parse_iso_timestamp(ts_str),
                )
                grouped.setdefault(entry_run_id, []).append(msg)
    except Exception:
        return None if run_id is not None else {}

    # Sort each run's messages chronologically
    traces: dict[str, ExecutionTrace] = {}
    for r_id, msg_list in grouped.items():
        msg_list.sort(
            key=lambda m: (m.timestamp_dt is None, m.timestamp_dt or datetime.min.replace(tzinfo=timezone.utc))
        )
        traces[r_id] = ExecutionTrace(run_id=r_id, messages=msg_list)

    if run_id is not None:
        return traces.get(run_id)

    return traces
