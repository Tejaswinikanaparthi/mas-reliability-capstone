"""
OWNER: Person D

Runs when the Guard decides RECOVER. Regenerates the flagged output and
verifies it independently -- IMPORTANT: verification must use a DIFFERENT
mechanism than whatever flagged the fault in the first place (never let a
module verify its own detection -- that's circular, and was flagged
explicitly as a design risk earlier in the project).

  - If the sequential validator flagged it, verify using the peer-
    consistency check (or against the original source documents).
  - If the peer check flagged it, verify using the sequential validator
    (or against the original source documents).

CONTRACT: recover(...) returns (final_output, recovered: bool, verified: bool, abstained: bool).
Retry budget is fixed and small -- don't let this loop indefinitely.
"""

from __future__ import annotations
from typing import Callable, Any

MAX_RETRIES = 2


def recover(
    agent_output: Any,
    regenerate_fn: Callable,
    verify_fn: Callable[[Any], bool],
    triggered_by: list[str],
    max_retries: int = MAX_RETRIES,
) -> tuple[Any, bool, bool, bool]:
    """
    Executes the recovery loop: regenerates faulty output and validates via
    an independent verification signal.

    agent_output: the flagged output to fix
    regenerate_fn: callable that asks the originating agent to redo its output
    verify_fn: callable that independently checks the new output
               (must use a different signal than `triggered_by`)
    triggered_by: which signal(s) flagged this, so verify_fn can pick a
                  different one
    max_retries: maximum regeneration attempts before abstaining

    Returns:
        (final_output, recovered, verified, abstained)
    """
    for attempt in range(max_retries):
        try:
            new_output = regenerate_fn(agent_output, attempt=attempt)
        except TypeError:
            new_output = regenerate_fn(agent_output)

        if verify_fn(new_output):
            return new_output, True, True, False

    # Retries exhausted, correctness still not established -> ABSTAIN
    return agent_output, True, False, True
