import React, { useState } from 'react';
import {
  X,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Clock,
  Workflow,
  Terminal,
  Database,
  Activity,
  ArrowRight,
  ShieldCheck,
  Scale,
  Copy,
  Check,
  ExternalLink,
  ChevronDown,
  ChevronRight
} from 'lucide-react';
import { PipelineStageId, StageNode } from '../types';
import { CanonicalRunState, extractDisagreementScore } from '../state/canonicalState';

interface StageInspectorProps {
  selectedStageId: PipelineStageId | null;
  stageNode: StageNode | null;
  pipelineResponse: any | null;
  canonicalState?: CanonicalRunState | null;
  onClose: () => void;
}

export function StageInspector({
  selectedStageId,
  stageNode,
  pipelineResponse,
  canonicalState,
  onClose,
}: StageInspectorProps) {
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'overview' | 'prompt' | 'raw' | 'checks'>('overview');

  if (!selectedStageId || !stageNode) return null;

  const comps = pipelineResponse?.components || {};
  const runResult = pipelineResponse?.run_result || {};
  const runId = pipelineResponse?.run_id || runResult?.run_id || 'Not available';
  const model = pipelineResponse?.model || runResult?.model || 'gemini-3.1-flash-lite';
  const latency = runResult?.latency_seconds ? `${runResult.latency_seconds.toFixed(3)}s` : 'Real-time';
  const timestamp = pipelineResponse?.trace_summary?.end_time || pipelineResponse?.trace_summary?.start_time || new Date().toISOString();

  const handleCopy = (text: string, key: string) => {
    navigator.clipboard.writeText(typeof text === 'string' ? text : JSON.stringify(text, null, 2));
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  // Extract stage-specific diagnostics
  const getStageContent = () => {
    switch (selectedStageId) {
      case 'input':
        return {
          title: 'Input Claim & Configuration',
          agent: 'User / Benchmark Client',
          status: 'SUCCESS',
          summary: 'Research question submitted for multi-agent literature verification.',
          input: pipelineResponse?.question || 'A deficiency of folate increases blood levels of homocysteine.',
          output: {
            question: pipelineResponse?.question,
            condition: pipelineResponse?.condition || 'C_proposed',
            model: model,
          },
          prompt: null,
          details: {
            question: pipelineResponse?.question,
            condition: pipelineResponse?.condition,
            seed: runResult?.seed ?? 42,
          },
        };

      case 'planner':
        const plannerData = comps.planner || {};
        const plannerPrompt = plannerData?._prompt || null;
        return {
          title: 'Planner Agent Task Decomposition',
          agent: 'PlannerAgent',
          status: comps.planner ? 'SUCCESS' : 'PENDING',
          summary: 'Decomposes the research claim into complementary subtasks for Evidence and Critical agents.',
          input: `Research Question: ${pipelineResponse?.question || 'N/A'}`,
          output: plannerData,
          prompt: plannerPrompt,
          details: {
            topic: plannerData.topic,
            constraints: plannerData.constraints || ['at least 5 distinct papers', 'factual claim structure'],
            subtask_evidence: plannerData.subtask_evidence,
            subtask_critical: plannerData.subtask_critical,
          },
        };

      case 'retrieval':
        const retrievalData = comps.retrieval || {};
        const pids = runResult.retrieved_passages || retrievalData.passage_ids || [];
        const passages = retrievalData.passages || [];
        return {
          title: 'SciFact Dense Passage Retrieval',
          agent: 'SciFact Dense Retriever',
          status: pids.length > 0 ? 'SUCCESS' : 'PENDING',
          summary: `Dense retrieval queried 5,183 indexed abstracts and returned top-${pids.length || 5} most relevant passages.`,
          input: pipelineResponse?.question || 'N/A',
          output: {
            retrieved_passage_ids: pids,
            corpus_size: 5183,
            embedding_model: 'all-MiniLM-L6-v2 (dim=384)',
            passages: passages.length > 0 ? passages : pids.map((id: string) => ({ passage_id: id })),
          },
          prompt: null,
          details: {
            retrieved_pids: pids,
            passages_count: pids.length,
            embedding_dim: 384,
          },
        };

      case 'evidence':
        const evidenceData = comps.evidence || {};
        const evidencePrompt = evidenceData?._prompt || null;
        return {
          title: 'Evidence Agent Literature Grounding',
          agent: 'EvidenceAgent',
          status: evidenceData?.claims?.length ? 'SUCCESS' : 'PENDING',
          summary: `Generated ${evidenceData?.claims?.length || 0} atomic factual claims citing retrieved SciFact passages.`,
          input: comps.planner?.subtask_evidence || `Evidence task for: ${pipelineResponse?.question || ''}`,
          output: evidenceData,
          prompt: evidencePrompt,
          details: {
            claims_count: evidenceData?.claims?.length || 0,
            claims: evidenceData?.claims || [],
            citations: evidenceData?.claims?.map((c: any) => c.supporting_reference).filter(Boolean) || [],
          },
        };

      case 'critical':
        const criticalData = comps.critical || {};
        const criticalPrompt = criticalData?._prompt || null;
        return {
          title: 'Critical Agent Counter-Evidence Audit',
          agent: 'CriticalAgent',
          status: criticalData?.claims?.length ? 'SUCCESS' : 'PENDING',
          summary: `Independent agent produced ${criticalData?.claims?.length || 0} counter-claims evaluating methodological limits.`,
          input: comps.planner?.subtask_critical || `Counter-evidence task for: ${pipelineResponse?.question || ''}`,
          output: criticalData,
          prompt: criticalPrompt,
          details: {
            counter_claims_count: criticalData?.claims?.length || 0,
            claims: criticalData?.claims || [],
            citations: criticalData?.claims?.map((c: any) => c.supporting_reference).filter(Boolean) || [],
          },
        };

      case 'fault':
        const faultRecord = runResult?.fault;
        const handoffData = comps.handoff || {};
        const hasFault = faultRecord && faultRecord.fault_type && faultRecord.fault_type !== 'none';
        return {
          title: 'Handoff Intercept & Fault Injection',
          agent: 'FaultInjector / HandoffBus',
          status: hasFault ? 'CORRUPTED' : 'CLEAN',
          summary: hasFault
            ? `Fault [${faultRecord.fault_type}] injected at ${faultRecord.injected_at || 'evidence->validator'} (severity: ${faultRecord.severity}).`
            : 'Pristine transmission. No fault injected on this handoff.',
          input: handoffData.original || comps.evidence || 'Evidence candidate claims',
          output: handoffData.mutated || (hasFault ? 'Corrupted payload' : comps.evidence),
          prompt: null,
          details: {
            fault_injected: hasFault,
            fault_type: faultRecord?.fault_type || 'none',
            severity: faultRecord?.severity || 'none',
            target_agent: faultRecord?.target_agent || 'Evidence',
            handoff_edge: 'evidence->validator',
          },
        };

      case 'validation':
        const valData = comps.validation || pipelineResponse?.validation || {};
        const isValValid = canonicalState?.validation.valid ?? valData.valid ?? true;
        const failedChecks = canonicalState?.validation.failedChecks || valData.failed_checks || [];
        const valReason = canonicalState?.validation.reason || valData.reason || (isValValid ? 'All checks passed' : 'Validation checks failed');
        return {
          title: 'Sequential Validator (Member 4)',
          agent: 'SequentialValidator',
          status: isValValid ? 'PASS' : 'FAIL',
          summary: isValValid
            ? 'All sequential validation checks passed (structural, semantic, citation grounding, context).'
            : `Validation failed: ${valReason}`,
          input: comps.evidence || 'Evidence candidate claims',
          output: valData,
          prompt: null,
          details: {
            valid: isValValid,
            failed_checks: failedChecks,
            reason: valReason,
            checks: {
              schema: !failedChecks.includes('schema'),
              citation_registry: !failedChecks.includes('citation'),
              grounding: !failedChecks.includes('grounding'),
              semantic_drift: !failedChecks.includes('semantic'),
              intent: !failedChecks.includes('intent'),
            },
          },
        };

      case 'peer':
        const peerData = comps.peer || pipelineResponse?.peer_check || pipelineResponse?.peer_consistency || {};
        const disScore =
          canonicalState?.peer.disagreementScore ??
          extractDisagreementScore(peerData) ??
          extractDisagreementScore(runResult) ??
          null;
        const peerThreshold = canonicalState?.peer.threshold ?? peerData.threshold ?? 0.70;
        const peerPassed = disScore !== null ? disScore <= peerThreshold : true;
        const flaggedPairs =
          canonicalState?.peer.flaggedPairs?.length
            ? canonicalState.peer.flaggedPairs
            : peerData.flagged_claim_pairs || [];
        const isPeerRunning = canonicalState?.peer.status === 'running';
        const sourceAgent = canonicalState?.peer.fromAgent || peerData.from_agent || 'Evidence Agent';
        const targetAgent = canonicalState?.peer.toAgent || peerData.to_agent || 'Critical Agent';
        return {
          title: 'Cross-Agent Peer Consistency Checker',
          agent: `${sourceAgent} vs ${targetAgent}`,
          status: isPeerRunning ? 'RUNNING' : disScore === null ? 'PENDING' : peerPassed ? 'PASS' : 'FLAGGED',
          summary: isPeerRunning
            ? `Checking cross-agent peer consistency between ${sourceAgent} and ${targetAgent}...`
            : disScore === null
            ? 'Awaiting cross-agent peer consistency evaluation.'
            : peerPassed
            ? `Disagreement score ${Number(disScore).toFixed(3)} \u2264 ${peerThreshold.toFixed(3)} threshold. Agents are in calibrated agreement.`
            : `Disagreement score ${Number(disScore).toFixed(3)} > ${peerThreshold.toFixed(3)} threshold! Contradiction detected between agents.`,
          input: {
            evidence_claims: comps.evidence?.claims || canonicalState?.evidenceClaims || [],
            critical_claims: comps.critical?.claims || canonicalState?.criticalClaims || [],
          },
          output: peerData,
          prompt: null,
          details: {
            disagreement_score: disScore !== null ? Number(disScore) : 'N/A',
            threshold: peerThreshold,
            flagged_claim_pairs: flaggedPairs,
            debug_info: canonicalState?.peer.debugInfo || peerData.debug_info || [],
            contradiction_flagged: !peerPassed,
          },
        };

      case 'guard':
        const guardData = comps.guard || { decision: runResult.guard_decision };
        const decision = canonicalState?.guard.decision ?? runResult.guard_decision ?? guardData.decision ?? 'ALLOW';
        const triggered = canonicalState?.guard.triggeredBy || guardData.triggered_by || [];
        const explanation = canonicalState?.guard.explanation || guardData.explanation || 'Evaluated sequential validation and peer consistency signals.';
        return {
          title: 'Safety Guard Arbitration (Deterministic Decision)',
          agent: 'SafetyGuard',
          status: decision,
          summary:
            decision === 'ALLOW'
              ? 'Safety Guard approved outputs for final synthesis.'
              : decision === 'RECOVER'
              ? `Safety Guard triggered autonomous recovery (Triggered by: ${JSON.stringify(triggered)})`
              : 'Safety Guard commanded controlled abstention.',
          input: {
            sequential_valid: canonicalState?.validation.valid ?? comps.validation?.valid ?? true,
            peer_disagreement: canonicalState?.peer.disagreementScore ?? comps.peer?.disagreement_score ?? runResult.disagreement_score ?? null,
          },
          output: guardData,
          prompt: null,
          details: {
            decision: decision,
            triggered_by: triggered,
            explanation: explanation,
          },
        };

      case 'recovery':
        const isRecovered = canonicalState
          ? canonicalState.recovery.status === 'success' || (canonicalState.recovery.recovered === true && canonicalState.recovery.verified === true)
          : Boolean(runResult.recovered && runResult.verified);
        const isAbstained = canonicalState
          ? canonicalState.recovery.status === 'abstained' || canonicalState.recovery.abstained === true
          : Boolean(runResult.abstained);
        const recoveryStatusStr = isRecovered ? 'SUCCESS' : isAbstained ? 'ABSTAINED' : canonicalState?.recovery.status === 'running' ? 'RUNNING' : 'NOT_REQUIRED';
        return {
          title: 'Autonomous Recovery Loop (Self-Healing)',
          agent: 'RecoveryModule',
          status: recoveryStatusStr,
          summary: isRecovered
            ? 'Fault was successfully repaired via autonomous regeneration and re-validation.'
            : isAbstained
            ? 'Recovery retry budget exhausted. Switched to controlled abstention.'
            : 'No fault detected. Recovery loop was not required.',
          input: {
            guard_decision: canonicalState?.guard.decision || runResult.guard_decision,
            fault: runResult.fault,
            allowed_pids: runResult.retrieved_passages || [],
          },
          output: {
            recovered: canonicalState?.recovery.recovered ?? runResult.recovered ?? false,
            verified: canonicalState?.recovery.verified ?? runResult.verified ?? false,
            abstained: isAbstained,
            revalidation_valid: canonicalState?.revalidation.valid ?? runResult.revalidation_valid,
            revalidation_reason: canonicalState?.revalidation.reason ?? runResult.revalidation_reason,
            recovery_events: canonicalState?.recovery.recoveryEvents || comps.recovery || [],
          },
          prompt: null,
          details: {
            recovered: canonicalState?.recovery.recovered ?? runResult.recovered ?? false,
            verified: canonicalState?.recovery.verified ?? runResult.verified ?? false,
            abstained: isAbstained,
            revalidation_status: (canonicalState?.revalidation.valid ?? runResult.revalidation_valid) ? 'PASS' : 'FAIL',
            revalidation_reason: canonicalState?.revalidation.reason || runResult.revalidation_reason || 'N/A',
          },
        };

      case 'revalidation':
        const isRevalPass = canonicalState?.revalidation.valid ?? runResult.revalidation_valid ?? null;
        const revalReason = canonicalState?.revalidation.reason || runResult.revalidation_reason || 'Cross-signal verification check';
        const revalStatusStr = canonicalState?.revalidation.status === 'not_required'
          ? 'NOT_REQUIRED'
          : isRevalPass === true
          ? 'PASS'
          : isRevalPass === false
          ? 'FAIL'
          : 'NOT_REQUIRED';
        return {
          title: 'Cross-Signal Re-Validation',
          agent: 'SequentialValidator / PeerChecker',
          status: revalStatusStr,
          summary: revalStatusStr === 'PASS'
            ? `Re-validation evaluated the repaired handoff payload: PASS (Verified).`
            : revalStatusStr === 'FAIL'
            ? `Re-validation rejected the repaired handoff payload: FAIL.`
            : 'Re-validation is executed following an autonomous recovery cycle to verify repaired claims.',
          input: {
            repaired_payload: comps.recovery || 'Repaired claims from Recovery Module',
            cross_verifier: 'Peer Consistency Checker / Sequential Validator',
          },
          output: {
            revalidation_valid: isRevalPass,
            revalidation_reason: revalReason,
          },
          prompt: null,
          details: {
            revalidation_valid: isRevalPass,
            revalidation_reason: revalReason,
            recovery_occurred: Boolean(canonicalState?.recovery.status === 'success' || runResult.recovered),
          },
        };

      case 'synthesis':
        const reportData = pipelineResponse?.report || comps.synthesis || {};
        const synthPrompt = reportData?._prompt || null;
        const finalStatusDisp = canonicalState?.final.status
          ? canonicalState.final.status.toUpperCase()
          : runResult.abstained
          ? 'ABSTAINED'
          : 'ACCEPTED';
        return {
          title: 'Planner Synthesis & Verifiable Answer',
          agent: 'PlannerAgent (Synthesis)',
          status: finalStatusDisp,
          summary: finalStatusDisp === 'ABSTAINED'
            ? 'Controlled abstention. No unverified answer released to user.'
            : `Synthesized report with ${reportData.supporting_claims?.length || canonicalState?.final.claims.length || 0} grounded supporting claims.`,
          input: {
            verified_evidence: comps.evidence?.claims || [],
            critical_caveats: comps.critical?.claims || [],
          },
          output: reportData,
          prompt: synthPrompt,
          details: {
            summary: canonicalState?.final.summary || reportData.summary || 'Abstained',
            claims_count: reportData.supporting_claims?.length || canonicalState?.final.claims.length || 0,
            judge_verdict: pipelineResponse?.judge?.verdict || 'N/A',
            faithfulness_score: pipelineResponse?.faithfulness ?? 'N/A',
          },
        };

      default:
        return {
          title: 'Stage Inspector',
          agent: 'System',
          status: 'IDLE',
          summary: 'Select a stage node from the pipeline topology above.',
          input: null,
          output: null,
          prompt: null,
          details: {},
        };
    }
  };

  const content = getStageContent();

  return (
    <div className="obs-panel border-blue-500/50 bg-[#0d1424] animate-fadeIn">
      {/* Header */}
      <div className="obs-panel-header flex items-center justify-between border-blue-900/60 bg-[#0a101d]">
        <div className="flex items-center gap-2">
          <Workflow className="w-4 h-4 text-blue-400" />
          <span className="font-bold text-white text-xs uppercase tracking-tight">
            STAGE INSPECTOR: {stageNode.name}
          </span>
          <span
            className={`text-[10px] px-2 py-0.5 rounded font-mono font-bold ${
              content.status === 'SUCCESS' || content.status === 'PASS' || content.status === 'ALLOW' || content.status === 'RECOVERED'
                ? 'bg-emerald-950 border border-emerald-700 text-emerald-300'
                : content.status === 'FAIL' || content.status === 'CORRUPTED' || content.status === 'FLAGGED' || content.status === 'RECOVER'
                ? 'bg-amber-950 border border-amber-700 text-amber-300'
                : content.status === 'ABSTAINED' || content.status === 'ABSTAIN'
                ? 'bg-purple-950 border border-purple-700 text-purple-300'
                : 'bg-gray-800 border border-gray-700 text-gray-400'
            }`}
          >
            {content.status}
          </span>
        </div>

        <div className="flex items-center gap-2">
          {/* Subtabs */}
          <div className="flex bg-[#070b14] rounded border border-gray-800 p-0.5 text-[10px] font-mono">
            <button
              onClick={() => setActiveTab('overview')}
              className={`px-2 py-0.5 rounded ${activeTab === 'overview' ? 'bg-blue-600 text-white font-bold' : 'text-gray-400 hover:text-gray-200'}`}
            >
              Overview
            </button>
            {content.prompt && (
              <button
                onClick={() => setActiveTab('prompt')}
                className={`px-2 py-0.5 rounded ${activeTab === 'prompt' ? 'bg-blue-600 text-white font-bold' : 'text-gray-400 hover:text-gray-200'}`}
              >
                Gemini Prompt
              </button>
            )}
            <button
              onClick={() => setActiveTab('raw')}
              className={`px-2 py-0.5 rounded ${activeTab === 'raw' ? 'bg-blue-600 text-white font-bold' : 'text-gray-400 hover:text-gray-200'}`}
            >
              Raw Payload
            </button>
          </div>

          <button
            onClick={onClose}
            className="p-1 rounded hover:bg-gray-800 text-gray-400 hover:text-white"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="p-4 space-y-3 text-xs font-mono">
        {/* Stage Telemetry Grid */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-2 p-2.5 rounded bg-[#070b14] border border-gray-800 text-[11px]">
          <div>
            <span className="text-gray-400 block text-[10px]">MODULE / AGENT:</span>
            <span className="text-blue-400 font-bold">{content.agent}</span>
          </div>
          <div>
            <span className="text-gray-400 block text-[10px]">MODEL / ENGINE:</span>
            <span className="text-gray-200 font-semibold">{model}</span>
          </div>
          <div>
            <span className="text-gray-400 block text-[10px]">RUN ID:</span>
            <span className="text-cyan-300 font-bold truncate block">{runId}</span>
          </div>
          <div>
            <span className="text-gray-400 block text-[10px]">EXECUTION LATENCY:</span>
            <span className="text-emerald-400 font-semibold">{latency}</span>
          </div>
        </div>

        {/* Narrative Summary */}
        <div className="p-2.5 rounded bg-[#080d19] border border-blue-900/50 text-gray-300 leading-relaxed text-[11px]">
          <span className="text-blue-400 font-bold mr-1">Summary:</span>
          {content.summary}
        </div>

        {/* TAB: OVERVIEW (Input vs Output) */}
        {activeTab === 'overview' && (
          <div className="space-y-3">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {/* Input */}
              <div className="space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-gray-400 text-[10px] uppercase font-bold flex items-center gap-1">
                    <Terminal className="w-3.5 h-3.5 text-blue-400" />
                    STAGE INPUT
                  </span>
                  <button
                    onClick={() => handleCopy(content.input, 'inp')}
                    className="text-[10px] text-gray-500 hover:text-white flex items-center gap-0.5"
                  >
                    {copiedKey === 'inp' ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                    <span>Copy</span>
                  </button>
                </div>
                <pre className="p-2.5 rounded bg-[#060a12] border border-gray-900 text-gray-300 text-[11px] overflow-x-auto whitespace-pre-wrap leading-relaxed max-h-48">
                  {typeof content.input === 'string' ? content.input : JSON.stringify(content.input, null, 2)}
                </pre>
              </div>

              {/* Output */}
              <div className="space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-gray-400 text-[10px] uppercase font-bold flex items-center gap-1">
                    <Database className="w-3.5 h-3.5 text-emerald-400" />
                    STAGE OUTPUT
                  </span>
                  <button
                    onClick={() => handleCopy(content.output, 'out')}
                    className="text-[10px] text-gray-500 hover:text-white flex items-center gap-0.5"
                  >
                    {copiedKey === 'out' ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                    <span>Copy</span>
                  </button>
                </div>
                <pre className="p-2.5 rounded bg-[#060a12] border border-gray-900 text-gray-300 text-[11px] overflow-x-auto whitespace-pre-wrap leading-relaxed max-h-48">
                  {typeof content.output === 'string' ? content.output : JSON.stringify(content.output, null, 2)}
                </pre>
              </div>
            </div>

            {/* Diagnostic Details */}
            <div>
              <span className="text-gray-400 uppercase text-[10px] font-semibold block mb-1">
                Structured Diagnostics:
              </span>
              <pre className="p-3 rounded bg-[#060a12] border border-gray-900 text-gray-300 text-xs overflow-x-auto whitespace-pre-wrap leading-relaxed max-h-40">
                {JSON.stringify(content.details, null, 2)}
              </pre>
            </div>
          </div>
        )}

        {/* TAB: GEMINI PROMPT (Real Prompt sent to Google Gemini) */}
        {activeTab === 'prompt' && content.prompt && (
          <div className="space-y-3">
            <div className="space-y-1">
              <span className="text-cyan-400 font-bold text-[10px] uppercase block">
                SYSTEM PROMPT:
              </span>
              <pre className="p-3 rounded bg-[#060a12] border border-gray-900 text-gray-200 text-[11px] whitespace-pre-wrap leading-relaxed max-h-36 overflow-y-auto">
                {content.prompt.system}
              </pre>
            </div>

            <div className="space-y-1">
              <span className="text-cyan-400 font-bold text-[10px] uppercase block">
                USER PROMPT & RETRIEVED CONTEXT:
              </span>
              <pre className="p-3 rounded bg-[#060a12] border border-gray-900 text-gray-200 text-[11px] whitespace-pre-wrap leading-relaxed max-h-56 overflow-y-auto">
                {content.prompt.user}
              </pre>
            </div>

            <div className="space-y-1">
              <span className="text-emerald-400 font-bold text-[10px] uppercase block">
                RAW GEMINI COMPLETION:
              </span>
              <pre className="p-3 rounded bg-[#060a12] border border-gray-900 text-emerald-300 text-[11px] whitespace-pre-wrap leading-relaxed max-h-48 overflow-y-auto">
                {content.prompt.raw}
              </pre>
            </div>
          </div>
        )}

        {/* TAB: RAW JSON PAYLOAD */}
        {activeTab === 'raw' && (
          <div className="space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-gray-400 text-[10px] uppercase font-bold">FULL RAW COMPONENT JSON:</span>
              <button
                onClick={() => handleCopy(JSON.stringify(content, null, 2), 'all-raw')}
                className="text-[10px] text-gray-400 hover:text-white flex items-center gap-1 font-mono"
              >
                {copiedKey === 'all-raw' ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                <span>Copy JSON</span>
              </button>
            </div>
            <pre className="p-3 rounded bg-[#060a12] border border-gray-900 text-gray-300 text-xs overflow-x-auto whitespace-pre-wrap leading-relaxed max-h-80">
              {JSON.stringify(content, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}
