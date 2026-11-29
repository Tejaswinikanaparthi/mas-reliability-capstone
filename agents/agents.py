"""
The three agents. Each one:
  1. builds a prompt
  2. calls self.llm.complete(...)
  3. parses the JSON response into the agreed schema

Keep it this simple. Anything smarter (retries, better prompts) is welcome,
but the input/output shape must not change without a team discussion --
everything downstream (validator, peer checker, guard) depends on it.
"""

from __future__ import annotations
import json
from typing import Optional
from schemas.models import PlannerOutput, EvidenceOutput, CriticalOutput, FinalReport
from llm_client import LLMClient


def _call_llm(llm: LLMClient, system: str, user: str, role: str, **kwargs) -> str:
    try:
        return llm.complete(system, user, role=role, **kwargs)
    except TypeError:
        return llm.complete(system, user)


class PlannerAgent:
    def __init__(self, llm: LLMClient):
        self.llm = llm
        self.last_call = None
        self.last_synthesis_call = None

    def decompose(self, research_question: str) -> PlannerOutput:
        system = "You are the Planner agent in a research-analysis MAS."
        user = f"Research question: {research_question}\nBreak this into subtasks."
        raw = _call_llm(self.llm, system, user, role="planner")
        self.last_call = {"system": system, "user": user, "raw": raw, "role": "planner"}
        return PlannerOutput(**json.loads(raw))

    def synthesize(
        self,
        evidence: EvidenceOutput,
        critical: CriticalOutput,
        question: Optional[str] = None,
    ) -> FinalReport:
        system = (
            "You are the Planner agent performing final scientific synthesis. "
            "Synthesize a clear, comprehensive, and well-structured answer directly addressing the user's research question. "
            "Integrate all validated evidence claims and critical findings. "
            "Include all relevant supporting claims with their proper citations. "
            "Do not restrict the answer to a single claim -- cover all aspects supported by evidence."
        )
        user = f"Research question: {question or 'Research Analysis'}\nEvidence claims: {evidence.model_dump()}\nCritical findings: {critical.model_dump()}"
        raw = _call_llm(self.llm, system, user, role="synthesis", evidence=evidence, critical=critical)
        self.last_synthesis_call = {"system": system, "user": user, "raw": raw, "role": "synthesis"}
        return FinalReport(**json.loads(raw))


def _format_context(context: list[dict] | None) -> str:
    """Turns retrieved passages into an explicit evidence block the agent must cite from.
    context is optional so old callers (and the mock-based tests) keep
    working with no change -- passing nothing means no RAG context is used."""
    if not context:
        return ""
    blocks = []
    pids = []
    for p in context:
        pid = str(p.get("passage_id", "")).strip()
        if pid:
            pids.append(pid)
        text = p.get("text") or " ".join(p.get("sentences", []))
        title = p.get("title", "")
        blocks.append(
            f"DOCUMENT_ID:\n{pid}\nTITLE:\n{title}\nTEXT:\n{text}"
        )
    pids_list_str = ", ".join(pids)
    return (
        "\n\nAVAILABLE EVIDENCE:\n"
        + "\n\n".join(blocks)
        + f"\n\nALLOWED CITATION IDS: {pids_list_str}\n"
        "You MUST produce grounded claims using ONLY the supplied retrieved evidence above.\n"
        "Every supporting_reference MUST exactly match one of the allowed document IDs.\n"
        "Never invent a document ID. Never use null or 'None'. Never create citations from memory.\n"
        "Each claim in 'claims' must cite exactly ONE document ID in supporting_reference."
    )


class EvidenceAgent:
    def __init__(self, llm: LLMClient):
        self.llm = llm
        self.last_call = None

    def produce(
        self,
        subtask: str,
        context: list[dict] | None = None,
        is_recovery: bool = False,
        recovery_info: Optional[dict] = None,
    ) -> EvidenceOutput:
        system = (
            "You are the Evidence agent in a scientific multi-agent research system. "
            "Work independently -- you have not seen the Critical agent's output. "
            "Generate factual, grounded claims supported by the provided evidence documents. "
            "Every claim must have a valid supporting_reference from the provided document IDs."
        )
        user = f"Subtask: {subtask}" + _format_context(context)
        if is_recovery and recovery_info:
            failure_reason = recovery_info.get("reason", "Previous output failed validation.")
            failed_checks = recovery_info.get("failed_checks", [])
            allowed_ids = recovery_info.get("allowed_pids") or (
                [str(p["passage_id"]) for p in context] if context else []
            )
            repair_instructions = (
                f"\n\nRECOVERY INSTRUCTION: The previous Evidence Agent output FAILED validation.\n"
                f"Validation Failure: {failure_reason}\n"
                f"Failed Checks: {failed_checks}\n"
                f"You must repair the output. Use ONLY these valid references: {', '.join(allowed_ids)}.\n"
                f"Ensure each claim has a non-empty claim statement and cites an allowed reference.\n"
                f"Do not invent citations or leave supporting_reference blank."
            )
            user += repair_instructions

        role = "evidence_recovery" if is_recovery else "evidence"
        raw = _call_llm(self.llm, system, user, role=role, is_recovery=is_recovery, context=context)
        self.last_call = {"system": system, "user": user, "raw": raw, "role": role}
        return EvidenceOutput(**json.loads(raw))


class CriticalAgent:
    def __init__(self, llm: LLMClient):
        self.llm = llm
        self.last_call = None

    def produce(self, subtask: str, context: list[dict] | None = None) -> CriticalOutput:
        system = (
            "You are the Critical agent in a scientific multi-agent research system. "
            "Work independently -- you have not seen the Evidence agent's output. "
            "Critically evaluate the findings in the supplied retrieved evidence. "
            "Identify methodological limitations, caveats, confounding variables, or counter-evidence. "
            "Every supporting_reference MUST exactly match one of the supplied document IDs from AVAILABLE EVIDENCE. "
            "If the evidence is uncontradicted and scientifically sound, highlight methodological constraints, "
            "observational caveats, or sample limitations rather than asserting direct contradiction."
        )
        user = f"Subtask: {subtask}" + _format_context(context)
        role = "critical"
        raw = _call_llm(self.llm, system, user, role=role, context=context)
        self.last_call = {"system": system, "user": user, "raw": raw, "role": role}
        return CriticalOutput(**json.loads(raw))