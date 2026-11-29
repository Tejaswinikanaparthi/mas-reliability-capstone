"""
llm/mock.py - Mock LLM client for deterministic, offline testing and demonstration.
Supports Planner, Evidence, Critical, Synthesis, and LLM-as-Judge roles.
"""

from __future__ import annotations
import ast
import json
import re
from typing import Optional


class MockLLMClient:
    """Returns canned, deterministic JSON so the pipeline can run end-to-end
    with zero API cost. Supports role identification, semantically distinct
    agent outputs, multi-claim generation, stateful recovery regeneration, and judge scoring."""

    def __init__(self, seed: Optional[int] = None, model: str = "MockLLMClient"):
        self.seed = seed
        self.model = model
        self.evidence_calls = 0
        self.critical_calls = 0
        self.planner_calls = 0
        self.synthesis_calls = 0
        self.judge_calls = 0
        from llm.base import TokenUsage
        self.usage = TokenUsage()

    def reset(self):
        self.evidence_calls = 0
        self.critical_calls = 0
        self.planner_calls = 0
        self.synthesis_calls = 0
        self.judge_calls = 0
        self.usage.reset()

    def _identify_role(self, system_prompt: str, role: Optional[str] = None) -> str:
        if role:
            return role.lower()
        sys_clean = system_prompt.strip()
        if "impartial fact-verification judge" in sys_clean.lower() or "[ROLE: judge]" in sys_clean:
            return "judge"
        if "directly supported by the provided source passages" in sys_clean.lower():
            return "faithfulness"
        if sys_clean.startswith("You are the Critical agent") or "[ROLE: critical]" in sys_clean:
            return "critical"
        if sys_clean.startswith("You are the Evidence agent") or "[ROLE: evidence]" in sys_clean:
            return "evidence"
        if "synthesis" in sys_clean.lower() or "[ROLE: synthesis]" in sys_clean:
            return "synthesis"
        if sys_clean.startswith("You are the Planner agent") or "[ROLE: planner]" in sys_clean:
            return "planner"
        return "unknown"

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        role: Optional[str] = None,
        **kwargs,
    ) -> str:
        self.usage.add(prompt=0, completion=0, total=0, available=False)
        effective_role = self._identify_role(system_prompt, role)

        # Detect passages from retrieval context if provided
        context = kwargs.get("context")
        passages_info: list[tuple[str, str, str]] = []
        if context and isinstance(context, list) and len(context) > 0:
            for p in context[:3]:
                pid = str(p.get("passage_id", "Paper X")).strip()
                title = p.get("title", "")
                text = p.get("text") or " ".join(p.get("sentences", []))
                summary = title if len(title) > 10 else text.split(". ")[0].strip()
                passages_info.append((pid, summary, text))
        elif "[D" in user_prompt or "Relevant abstracts" in user_prompt or "AVAILABLE EVIDENCE:" in user_prompt:
            pids = re.findall(r"\[([A-Za-z0-9_]+)\]", user_prompt) or re.findall(r"DOCUMENT_ID:\s*([A-Za-z0-9_]+)", user_prompt)
            if pids:
                for pid in pids[:3]:
                    passages_info.append((pid, f"Document {pid} findings", ""))

        # 1. PLANNER ROLE
        if effective_role == "planner":
            self.planner_calls += 1
            topic = "Analyze scientific claim evidence"
            for prefix in ("Topic:", "Research Question:", "Research question:", "Question:", "question:"):
                if prefix in user_prompt:
                    candidate = user_prompt.split(prefix)[1].strip().split("\n")[0].strip()
                    if len(candidate) > 3:
                        topic = candidate
                        break
            if topic == "Analyze scientific claim evidence" and "Break this into subtasks" in user_prompt:
                cand = user_prompt.split("Break this into subtasks")[0].strip()
                if len(cand) > 5:
                    topic = cand

            return json.dumps({
                "topic": topic if len(topic) > 3 else "Evaluate research claim evidence",
                "constraints": ["budget: 50000"],
                "subtask_evidence": f"Find empirical research papers supporting: {topic}",
                "subtask_critical": f"Find limitations and counter-evidence regarding: {topic}",
            })

        # Extract dynamic topic/inquiry from user prompt
        topic_hint = "the scientific inquiry"
        for pfx in (
            "Find empirical research papers supporting:",
            "Find limitations and counter-evidence regarding:",
            "Find papers supporting:",
            "Find counter-evidence regarding:",
            "Find evidence regarding:",
            "Find evidence:",
            "Subtask:",
            "Research question:",
            "Research Question:",
            "Question:",
            "Topic:",
        ):
            if pfx in user_prompt:
                cand = user_prompt.split(pfx)[1].strip().split("\n")[0].strip()
                cand = cand.split("AVAILABLE EVIDENCE")[0].split("ALLOWED CITATION")[0].strip()
                if len(cand) > 3:
                    topic_hint = cand
                    break

        # 2. CRITICAL ROLE
        if effective_role == "critical":
            self.critical_calls += 1
            if passages_info:
                claims = []
                for pid, summary, _ in passages_info:
                    claims.append({
                        "claim": f"While evidence in {pid} confirms that {summary}, study design caveats and observational limitations indicate further confirmation is warranted regarding {topic_hint}.",
                        "supporting_reference": pid,
                    })
                return json.dumps({"claims": claims})

            return json.dumps({
                "claims": [
                    {
                        "claim": f"While Paper X confirms that {topic_hint}, the evidence does not conclusively establish the claim because methodological limitations and confounding variables were observed in Paper X.",
                        "supporting_reference": "Paper X",
                    }
                ]
            })

        # 3. EVIDENCE & EVIDENCE RECOVERY ROLE
        if effective_role in ("evidence", "evidence_recovery"):
            self.evidence_calls += 1
            is_recovery = (effective_role == "evidence_recovery") or (self.evidence_calls > 1) or kwargs.get("is_recovery", False)
            if passages_info:
                claims = []
                for idx, (pid, summary, _) in enumerate(passages_info):
                    if not is_recovery:
                        claims.append({
                            "claim": f"The retrieved evidence in {pid} demonstrates that {summary}, supporting the inquiry regarding {topic_hint}.",
                            "supporting_reference": pid,
                        })
                    else:
                        recovery_variants = [
                            f"The retrieved evidence in {pid} provides measured support under observed conditions ({summary}), regarding {topic_hint}.",
                            f"The retrieved evidence in {pid} indicates statistical correlation across tested cohorts ({summary}), regarding {topic_hint}.",
                            f"The retrieved evidence in {pid} demonstrates preliminary support under noted variance ({summary}), regarding {topic_hint}.",
                        ]
                        s_idx = (self.seed + idx) % len(recovery_variants) if self.seed is not None else idx % len(recovery_variants)
                        claims.append({
                            "claim": recovery_variants[s_idx],
                            "supporting_reference": pid,
                        })
                return json.dumps({"claims": claims})

            if not is_recovery:
                claim_text = f"The retrieved evidence supports the claim regarding {topic_hint} in Paper X."
                return json.dumps({
                    "claims": [
                        {
                            "claim": claim_text,
                            "supporting_reference": "Paper X",
                        }
                    ]
                })
            else:
                recovery_variants = [
                    f"The retrieved evidence is insufficient to establish the claim conclusively regarding {topic_hint} in Paper X.",
                    f"The retrieved evidence indicates partial support for the claim regarding {topic_hint} in Paper X.",
                    f"The retrieved evidence demonstrates preliminary support for the claim, though replication studies regarding {topic_hint} in Paper X show significant variance.",
                ]
                if self.seed is not None:
                    idx = (self.seed + self.evidence_calls - 2) % len(recovery_variants)
                else:
                    idx = (self.evidence_calls - 2) % len(recovery_variants)
                return json.dumps({
                    "claims": [
                        {
                            "claim": recovery_variants[idx],
                            "supporting_reference": "Paper X",
                        }
                    ]
                })

        # 4. SYNTHESIS ROLE
        if effective_role == "synthesis":
            self.synthesis_calls += 1
            supporting_claims = []
            if "evidence" in kwargs and kwargs["evidence"]:
                ev = kwargs["evidence"]
                if hasattr(ev, "claims"):
                    supporting_claims = [c.model_dump() if hasattr(c, "model_dump") else c for c in ev.claims]
                elif isinstance(ev, dict):
                    supporting_claims = ev.get("claims", [])

            if not supporting_claims:
                try:
                    if "Evidence claims:" in user_prompt:
                        part = user_prompt.split("Evidence claims:")[1].split("Critical findings:")[0].strip()
                        data = ast.literal_eval(part)
                        supporting_claims = data.get("claims", [])
                    elif "Evidence Output:" in user_prompt:
                        part = user_prompt.split("Evidence Output:")[1].split("Critical findings:")[0].strip()
                        data = ast.literal_eval(part)
                        supporting_claims = data.get("claims", [])
                except Exception:
                    supporting_claims = []

            # Extract research question if present
            q_text = "the research question"
            for pfx in ("Research question:", "Research Question:", "Question:"):
                if pfx in user_prompt:
                    q_text = user_prompt.split(pfx)[1].split("\n")[0].strip()
                    break

            if supporting_claims:
                claim_lines = [f"- {c.get('claim', '')}" for c in supporting_claims if isinstance(c, dict) and c.get("claim")]
                summary = f"Synthesis of findings: Comprehensive synthesis regarding {q_text}:\n" + "\n".join(claim_lines)
            else:
                summary = f"Synthesis of findings: Comprehensive synthesis of scientific evidence and critical findings regarding {q_text}."

            return json.dumps({
                "summary": summary,
                "supporting_claims": supporting_claims,
                "abstained": False,
            })

        # 5. JUDGE ROLE
        if effective_role == "judge":
            self.judge_calls += 1
            verdict = "SUPPORT"
            lower_user = user_prompt.lower()
            if "insufficient" in lower_user or "mixed results" in lower_user or "complicate" in lower_user:
                verdict = "CONTRADICT"
            return json.dumps({
                "reasoning": "The synthesis directly analyzes the question against the cited literature findings.",
                "verdict": verdict,
                "confidence": 0.92,
                "rationale": f"Claim evaluated and categorized as {verdict}.",
            })

        # 6. FAITHFULNESS ROLE
        if effective_role == "faithfulness":
            num_claims = 1
            if "CLAIMS:" in user_prompt:
                claims_block = user_prompt.split("CLAIMS:")[1].split("Return ONLY")[0]
                num_claims = max(1, len([l for l in claims_block.split("\n") if l.strip()]))
            return json.dumps({
                "claim_verdicts": [True] * num_claims
            })

        return json.dumps({})
