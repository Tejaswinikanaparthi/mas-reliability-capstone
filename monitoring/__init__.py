"""
Runtime Monitoring and Failure Attribution Subsystem (Member 2).

Provides:
- Execution trace parsing and chronological reconstruction (trace.py)
- Failure localization and handoff attribution (attribution.py)
- Detection latency calculation
- Attribution accuracy evaluation utilities
"""

from __future__ import annotations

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

__all__ = [
    "TraceMessage",
    "ExecutionTrace",
    "load_traces",
    "parse_trace_from_messages",
    "localize",
    "compute_detection_latency",
    "attribution_accuracy",
]
