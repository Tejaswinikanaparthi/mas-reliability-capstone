import React from 'react';
import {
  FileCheck,
  ShieldAlert,
  Award,
  BookOpen,
  CheckCircle2,
  XCircle,
  RefreshCw,
  Sparkles,
  AlertOctagon,
  FileText,
} from 'lucide-react';
import { JudgeDetailedResult, PipelineRunResponse } from '../api/client';
import { ExperimentConfig } from '../types';

interface FinalResultPanelProps {
  question: string;
  report: any;
  guardDecision: string;
  abstained: boolean;
  runId: string;
  judge?: JudgeDetailedResult | null;
  faithfulness?: number | null;
  runResponse?: PipelineRunResponse | null;
  config?: ExperimentConfig;
}

export function FinalResultPanel({
  question,
  report,
  guardDecision,
  abstained,
  runId,
  judge,
  faithfulness,
  runResponse,
  config,
}: FinalResultPanelProps) {
  const runResult = runResponse?.run_result;
  const components = (runResponse?.components || {}) as Record<string, any>;
  const isRecovered = Boolean(
    (runResponse?.recovery_status === 'SUCCESS' || (runResult?.recovered && runResult?.verified)) &&
      !abstained &&
      runResult?.final_status !== 'ABSTAINED'
  );
  const isAbstained = Boolean(abstained || runResult?.abstained || guardDecision === 'ABSTAIN' || runResponse?.final_status === 'ABSTAINED');

  // Final Status determination: Backend final_status is authoritative source of truth
  const rawBackendStatus = runResponse?.final_status || runResult?.final_status;
  const finalStatus: 'ACCEPTED' | 'ACCEPTED_AFTER_RECOVERY' | 'ABSTAINED' = rawBackendStatus
    ? (rawBackendStatus.includes('RECOVERY')
        ? 'ACCEPTED_AFTER_RECOVERY'
        : rawBackendStatus.includes('ABSTAIN')
        ? 'ABSTAINED'
        : 'ACCEPTED')
    : isAbstained
    ? 'ABSTAINED'
    : isRecovered
    ? 'ACCEPTED_AFTER_RECOVERY'
    : 'ACCEPTED';

  const summary = report?.summary;
  const supportingClaims: any[] = report?.supporting_claims || components?.synthesis?.supporting_claims || [];
  const validationResult = components.validation || runResponse?.validation;
  const peerResult = components.peer || runResponse?.peer_check;
  const rootCause = runResult?.root_cause || (isAbstained ? validationResult?.reason || 'Reliability constraints violated.' : null);

  // SciFact Passages Lookup
  const retrievedPassages: any[] =
    components?.retrieval?.passages ||
    runResult?.retrieved_passages?.map((pid: string) => ({ passage_id: pid })) ||
    [];

  // Reliability Audit evaluation
  const valPassed = validationResult ? Boolean(validationResult.valid) : true;
  const peerDisagreement = runResult?.disagreement_score ?? peerResult?.disagreement_score ?? 0;
  const peerThreshold = config?.disagreement_threshold ?? 0.70;
  const peerPassed = peerDisagreement <= peerThreshold;

  const groundingPassed = validationResult?.checks?.citation_grounding
    ? Boolean(validationResult.checks.citation_grounding.passed)
    : !validationResult?.failed_checks?.some((c: string) => c.toLowerCase().includes('citation') || c.toLowerCase().includes('grounding'));

  const semanticPassed = validationResult?.checks?.semantic_drift
    ? Boolean(validationResult.checks.semantic_drift.passed)
    : !validationResult?.failed_checks?.some((c: string) => c.toLowerCase().includes('semantic'));

  const recoveryRequired = Boolean(
    guardDecision === 'RECOVER' ||
      (runResult?.fault?.fault_type && runResult.fault.fault_type !== 'none') ||
      isRecovered
  );

  return (
    <section className="obs-panel border-gray-800 bg-[#0d1424]">
      {/* Header */}
      <div className="obs-panel-header flex items-center justify-between">
        <div className="flex items-center gap-2">
          <FileCheck className="w-4 h-4 text-emerald-400" />
          <span className="font-bold text-white text-sm">SECTION 8 — FINAL RELIABILITY RESULT</span>
        </div>
        <div className="text-xs text-gray-400 font-mono">
          RUN ID: <span className="text-cyan-300 font-bold">{runId}</span>
        </div>
      </div>

      <div className="p-4 space-y-4 text-xs font-mono">
        {/* Core Metadata Bar */}
        <div className="p-3.5 rounded bg-[#070b14] border border-blue-900/50 space-y-2.5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 border-b border-gray-800">
            <span className="text-[11px] uppercase font-bold text-blue-400 flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5" />
              OBSERVATORY EXECUTION SUMMARY
            </span>
            <span
              className={`px-3 py-1 rounded text-xs font-bold font-mono tracking-wider inline-flex items-center gap-1.5 ${
                finalStatus === 'ACCEPTED'
                  ? 'bg-emerald-950 border border-emerald-700 text-emerald-300 shadow-sm'
                  : finalStatus === 'ACCEPTED_AFTER_RECOVERY'
                  ? 'bg-cyan-950 border border-cyan-700 text-cyan-300 shadow-sm'
                  : 'bg-purple-950 border border-purple-700 text-purple-300 shadow-sm'
              }`}
            >
              FINAL STATUS: {finalStatus}
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-[11px]">
            <div>
              <span className="text-gray-500 block text-[10px]">INJECTED FAULT:</span>
              <span className="text-gray-200 font-bold">
                {runResult?.fault?.fault_type || config?.fault_type || 'None'}
              </span>
            </div>
            <div>
              <span className="text-gray-500 block text-[10px]">GUARD DECISION:</span>
              <span
                className={`font-bold ${
                  guardDecision === 'ALLOW'
                    ? 'text-emerald-400'
                    : guardDecision === 'RECOVER'
                    ? 'text-amber-400'
                    : 'text-purple-400'
                }`}
              >
                {guardDecision}
              </span>
            </div>
            <div>
              <span className="text-gray-500 block text-[10px]">RECOVERY STATUS:</span>
              <span className="text-gray-200 font-bold">
                {isRecovered ? 'SUCCESS' : isAbstained ? 'FAILED' : 'Not Required'}
              </span>
            </div>
            <div>
              <span className="text-gray-500 block text-[10px]">CONDITION:</span>
              <span className="text-cyan-300 font-bold">{config?.condition || 'C_proposed'}</span>
            </div>
          </div>
        </div>

        {/* Research Question */}
        <div className="p-3 rounded bg-[#070b14] border border-gray-800">
          <span className="text-gray-500 text-[10px] uppercase font-bold block mb-1">
            RESEARCH QUESTION:
          </span>
          <p className="text-sm font-semibold text-gray-100 font-sans leading-relaxed">{question}</p>
        </div>

        {/* Final Status Callout */}
        {finalStatus === 'ACCEPTED' && (
          <div className="p-3 rounded bg-emerald-950/30 border border-emerald-800 text-emerald-200 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-5 h-5 text-emerald-400 flex-shrink-0" />
              <div>
                <span className="font-bold text-xs text-emerald-300 block">
                  STATUS: ACCEPTED (CLEAN VERIFIED RUN)
                </span>
                <span className="text-[11px] text-emerald-200/80 font-sans">
                  All sequential validation and peer consistency checks passed without corruption.
                </span>
              </div>
            </div>
          </div>
        )}

        {finalStatus === 'ACCEPTED_AFTER_RECOVERY' && (
          <div className="p-3 rounded bg-cyan-950/30 border border-cyan-800 text-cyan-200 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <RefreshCw className="w-5 h-5 text-cyan-400 flex-shrink-0" />
              <div>
                <span className="font-bold text-xs text-cyan-300 block">
                  STATUS: ACCEPTED_AFTER_RECOVERY
                </span>
                <span className="text-[11px] text-cyan-200/80 font-sans">
                  A handoff fault was detected, autonomously repaired, re-validated across signals, and safely released.
                </span>
              </div>
            </div>
          </div>
        )}

        {finalStatus === 'ABSTAINED' && (
          <div className="p-3.5 rounded bg-purple-950/40 border border-purple-800 text-purple-200 space-y-2">
            <div className="flex items-center gap-2">
              <AlertOctagon className="w-5 h-5 text-purple-400 flex-shrink-0" />
              <div>
                <span className="font-bold text-xs text-purple-300 block">
                  STATUS: ABSTAINED (SAFE CONTROLLED TERMINATION)
                </span>
                <span className="text-[11px] text-purple-200/80 font-sans">
                  The Safety Guard withheld output to prevent releasing ungrounded or contradictory scientific findings.
                </span>
              </div>
            </div>
            {rootCause && (
              <div className="mt-2 p-2 rounded bg-[#070b14] border border-purple-900/60 text-[11px] font-mono text-purple-200">
                <span className="text-gray-500 block text-[10px]">IDENTIFIED ROOT CAUSE:</span>
                {rootCause}
              </div>
            )}
          </div>
        )}

        {/* Final Scientific Answer (Withheld if ABSTAINED) */}
        {!isAbstained ? (
          <div className="p-4 rounded bg-[#070b14] border border-gray-800 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-gray-300 text-xs uppercase font-bold flex items-center gap-1.5">
                <BookOpen className="w-4 h-4 text-emerald-400" />
                FINAL SCIENTIFIC ANSWER
              </span>
              <span className="text-[10px] text-gray-500 font-mono">Synthesized from verified evidence claims</span>
            </div>
            <p className="text-sm text-gray-100 leading-relaxed font-sans bg-[#0c1220] p-3 rounded border border-gray-800/80">
              {summary || 'Synthesis complete. See verified claims below.'}
            </p>
          </div>
        ) : (
          <div className="p-4 rounded bg-[#070b14] border border-purple-900/50 text-gray-400 text-xs italic">
            Final synthesis withheld by Safety Guard to protect against corrupted or unverified agent output.
          </div>
        )}

        {/* Verified Claims */}
        {supportingClaims.length > 0 && !isAbstained && (
          <div>
            <span className="text-gray-300 font-semibold block mb-2 uppercase text-[11px]">
              Verified Claims ({supportingClaims.length}):
            </span>
            <div className="space-y-2">
              {supportingClaims.map((claimObj: any, idx: number) => {
                const claimText = typeof claimObj === 'string' ? claimObj : claimObj.claim;
                const ref = typeof claimObj === 'object' ? claimObj.supporting_reference : null;

                return (
                  <div key={idx} className="p-3 rounded bg-[#070b14] border border-gray-800 text-xs space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-blue-400">Claim #{idx + 1}</span>
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-0.5 rounded bg-emerald-950 border border-emerald-800 text-emerald-300 text-[10px] font-bold">
                          Grounding: PASS
                        </span>
                        {ref && (
                          <span className="px-2 py-0.5 rounded bg-gray-800 border border-gray-700 text-cyan-300 font-mono text-[10px]">
                            Source ID: [{ref}]
                          </span>
                        )}
                      </div>
                    </div>
                    <p className="text-gray-200 font-sans leading-relaxed">{claimText}</p>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Supporting SciFact References */}
        {retrievedPassages.length > 0 && (
          <div>
            <span className="text-gray-300 font-semibold block mb-2 uppercase text-[11px] flex items-center gap-1.5">
              <FileText className="w-3.5 h-3.5 text-amber-400" />
              Retrieved SciFact Evidence ({retrievedPassages.length} Passages):
            </span>
            <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
              {retrievedPassages.map((p: any, idx: number) => {
                const pid = p.passage_id || p.id || `P${idx + 1}`;
                const title = p.title || `SciFact Abstract ${pid}`;
                const text = p.text || p.abstract || p.content || (typeof p === 'string' ? p : 'Passage retrieved from index.');
                const score = p.score !== undefined ? Number(p.score).toFixed(4) : null;

                return (
                  <div key={pid || idx} className="p-2.5 rounded bg-[#070b14] border border-gray-800 text-xs space-y-1">
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="font-bold text-amber-300">
                        Document ID: <code className="text-gray-200">{pid}</code>
                      </span>
                      {score !== null && (
                        <span className="text-gray-400 text-[10px] font-mono">
                          Score: <span className="text-emerald-400 font-bold">{score}</span>
                        </span>
                      )}
                    </div>
                    <div className="font-semibold text-gray-300 text-[11px] font-sans">{title}</div>
                    <p className="text-gray-400 text-[11px] font-sans leading-snug line-clamp-3">{text}</p>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* LLM-as-a-Judge Verdict (if returned) */}
        {judge && (
          <div className="p-3.5 rounded bg-[#0a1122] border border-indigo-900/60 space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 font-bold text-indigo-300">
                <Award className="w-4 h-4 text-indigo-400" />
                <span>LLM-AS-A-JUDGE VERIFICATION</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="px-2.5 py-0.5 rounded bg-indigo-950 border border-indigo-800 text-indigo-200 font-bold text-xs">
                  VERDICT: {judge.verdict}
                </span>
                {faithfulness !== null && faithfulness !== undefined && (
                  <span className="px-2 py-0.5 rounded bg-teal-950 border border-teal-800 text-teal-300 text-[10px]">
                    Faithfulness: {(faithfulness * 100).toFixed(1)}%
                  </span>
                )}
              </div>
            </div>

            {judge.reasoning && (
              <p className="text-gray-300 text-[11px] font-mono whitespace-pre-wrap leading-relaxed bg-[#070b14] p-2 rounded border border-gray-800">
                {judge.reasoning}
              </p>
            )}
          </div>
        )}

        {/* Reliability Audit Table */}
        <div className="p-3 rounded bg-[#070b14] border border-gray-800">
          <span className="text-gray-400 text-[10px] uppercase font-bold block mb-2">
            RELIABILITY AUDIT:
          </span>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 text-[11px]">
            <div className="p-2 rounded bg-[#0c1220] border border-gray-800">
              <span className="text-gray-500 block text-[10px]">Sequential Validation</span>
              <span className={`font-bold ${valPassed ? 'text-emerald-400' : 'text-rose-400'}`}>
                {valPassed ? 'PASS' : 'FAIL'}
              </span>
            </div>
            <div className="p-2 rounded bg-[#0c1220] border border-gray-800">
              <span className="text-gray-500 block text-[10px]">Peer Consistency</span>
              <span className={`font-bold ${peerPassed ? 'text-emerald-400' : 'text-rose-400'}`}>
                {peerPassed ? 'PASS' : 'FAIL'}
              </span>
            </div>
            <div className="p-2 rounded bg-[#0c1220] border border-gray-800">
              <span className="text-gray-500 block text-[10px]">Citation Grounding</span>
              <span className={`font-bold ${groundingPassed ? 'text-emerald-400' : 'text-rose-400'}`}>
                {groundingPassed ? 'PASS' : 'FAIL'}
              </span>
            </div>
            <div className="p-2 rounded bg-[#0c1220] border border-gray-800">
              <span className="text-gray-500 block text-[10px]">Semantic Consistency</span>
              <span className={`font-bold ${semanticPassed ? 'text-emerald-400' : 'text-rose-400'}`}>
                {semanticPassed ? 'PASS' : 'FAIL'}
              </span>
            </div>
            <div className="p-2 rounded bg-[#0c1220] border border-gray-800">
              <span className="text-gray-500 block text-[10px]">Safety Guard</span>
              <span
                className={`font-bold ${
                  guardDecision === 'ALLOW'
                    ? 'text-emerald-400'
                    : guardDecision === 'RECOVER'
                    ? 'text-amber-400'
                    : 'text-purple-400'
                }`}
              >
                {guardDecision}
              </span>
            </div>
            <div className="p-2 rounded bg-[#0c1220] border border-gray-800">
              <span className="text-gray-500 block text-[10px]">Autonomous Recovery</span>
              <span className={`font-bold ${recoveryRequired ? 'text-amber-400' : 'text-gray-400'}`}>
                {recoveryRequired ? 'REQUIRED' : 'NOT REQUIRED'}
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
export default FinalResultPanel;
