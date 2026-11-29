import React from 'react';
import { Users, AlertTriangle, CheckCircle2, Loader2, ArrowRight } from 'lucide-react';
import type { PeerState } from '../state/canonicalState';
import { extractDisagreementScore } from '../state/canonicalState';

export interface PeerConsistencyPanelProps {
  peerState?: PeerState;
  peerResult?: any;
  threshold?: number;
  fromAgent?: string;
  toAgent?: string;
  isRunning?: boolean;
}

export function PeerConsistencyPanel({
  peerState,
  peerResult,
  threshold,
  fromAgent,
  toAgent,
  isRunning = false,
}: PeerConsistencyPanelProps) {
  // Authoritative dynamic score resolution
  const score =
    peerState?.disagreementScore ??
    extractDisagreementScore(peerResult) ??
    null;

  // Authoritative dynamic threshold
  const activeThreshold =
    peerState?.threshold ??
    (typeof threshold === 'number'
      ? threshold
      : typeof peerResult?.threshold === 'number'
      ? peerResult.threshold
      : 0.70);

  // Dynamic agent naming
  const sourceAgent =
    peerState?.fromAgent ||
    fromAgent ||
    peerResult?.from_agent ||
    'Evidence Agent';
  const targetAgent =
    peerState?.toAgent ||
    toAgent ||
    peerResult?.to_agent ||
    'Critical Agent';

  // Dynamic flagged pairs & debug info
  const flaggedPairs: any[] =
    peerState?.flaggedPairs && peerState.flaggedPairs.length > 0
      ? peerState.flaggedPairs
      : Array.isArray(peerResult?.flagged_claim_pairs)
      ? peerResult.flagged_claim_pairs
      : [];

  const debugInfo: any[] =
    peerState?.debugInfo && peerState.debugInfo.length > 0
      ? peerState.debugInfo
      : Array.isArray(peerResult?.debug_info)
      ? peerResult.debug_info
      : [];

  // Dynamic status evaluation
  const isChecking = isRunning || peerState?.status === 'running';
  const isBreached = score !== null && score > activeThreshold;

  return (
    <section className="obs-panel border-gray-800 bg-[#0d1424]">
      <div className="obs-panel-header flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Users className="w-4 h-4 text-pink-400" />
          <span className="font-bold text-white text-sm">SECTION 4 — PEER CONSISTENCY</span>
          <span className="text-xs text-gray-400 font-mono flex items-center gap-1">
            ({sourceAgent} <ArrowRight className="w-3 h-3 inline text-gray-500" /> {targetAgent})
          </span>
        </div>
        <div className="text-xs text-gray-400 font-mono">
          Threshold &tau; ={' '}
          <span className="text-gray-200 font-bold">{Number(activeThreshold).toFixed(3)}</span>
        </div>
      </div>

      <div className="p-4 space-y-4 text-xs font-mono">
        {/* Core Independent Agent Comparison Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 p-3 rounded bg-[#070b14] border border-gray-800">
          <div>
            <span className="text-gray-400 text-[10px] block uppercase">Disagreement Score</span>
            <div className="text-2xl font-bold mt-0.5 flex items-baseline gap-1">
              <span
                className={
                  score === null
                    ? isChecking
                      ? 'text-amber-400 animate-pulse'
                      : 'text-gray-500'
                    : isBreached
                    ? 'text-rose-400'
                    : 'text-emerald-400'
                }
              >
                {score !== null ? Number(score).toFixed(3) : 'N/A'}
              </span>
              <span className="text-xs text-gray-500 font-normal">/ 1.000</span>
            </div>
          </div>

          <div>
            <span className="text-gray-400 text-[10px] block uppercase">Threshold</span>
            <div className="text-2xl font-bold mt-0.5 text-gray-300">
              {Number(activeThreshold).toFixed(3)}
            </div>
          </div>

          <div>
            <span className="text-gray-400 text-[10px] block uppercase">Status</span>
            <div className="mt-1">
              {isChecking ? (
                <span className="px-2.5 py-1 rounded bg-blue-950/80 border border-blue-700 text-blue-300 font-bold text-xs inline-flex items-center gap-1.5 animate-pulse">
                  <Loader2 className="w-3.5 h-3.5 animate-spin text-blue-400" />
                  Checking...
                </span>
              ) : score === null ? (
                <span className="text-gray-500 text-xs font-semibold">Awaiting peer check</span>
              ) : isBreached ? (
                <span className="px-2.5 py-1 rounded bg-amber-950/80 border border-amber-700 text-amber-300 font-bold text-xs inline-flex items-center gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
                  FLAGGED (DISAGREED)
                </span>
              ) : (
                <span className="px-2.5 py-1 rounded bg-emerald-950 border border-emerald-800 text-emerald-300 font-bold text-xs inline-flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                  CONSISTENT
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Flagged Contradictory Claim Pairs (Only real claim pairs from backend) */}
        {flaggedPairs.length > 0 ? (
          <div>
            <div className="font-semibold text-rose-300 text-xs mb-1.5 uppercase flex items-center gap-1.5">
              <AlertTriangle className="w-3.5 h-3.5 text-rose-400" />
              <span>Flagged Contradictory Claim Pairs ({flaggedPairs.length})</span>
            </div>
            <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
              {flaggedPairs.map((pair: any, idx: number) => {
                const evidenceClaim =
                  pair.evidence_claim ||
                  pair[0] ||
                  (typeof pair === 'string' ? pair : JSON.stringify(pair));
                const criticalClaim = pair.critical_claim || pair[1] || '';

                // Locate corresponding debug record if available
                const debugMatch = debugInfo.find(
                  (d) =>
                    (d.evidence_claim && d.evidence_claim === evidenceClaim) ||
                    (d.critical_claim && d.critical_claim === criticalClaim)
                );

                const similarity =
                  pair.similarity ?? debugMatch?.similarity ?? null;
                const contradictionScore =
                  pair.contradiction_score ?? debugMatch?.contradiction_score ?? null;
                const classification =
                  pair.classification ?? debugMatch?.classification ?? 'contradiction';
                const explanation =
                  pair.explanation ?? debugMatch?.explanation ?? null;

                return (
                  <div
                    key={idx}
                    className="p-3 rounded bg-rose-950/20 border border-rose-900/60 text-xs space-y-2"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] font-bold text-rose-300 uppercase">
                        Contradiction Pair #{idx + 1}
                      </span>
                      {classification && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-rose-900/40 text-rose-300 font-mono uppercase">
                          {classification}
                        </span>
                      )}
                    </div>

                    <div className="bg-[#070b14] p-2 rounded border border-gray-800">
                      <span className="text-blue-400 font-bold text-[10px] block mb-0.5">
                        {sourceAgent}:
                      </span>
                      <p className="text-gray-200 font-sans leading-relaxed">{evidenceClaim}</p>
                    </div>

                    {criticalClaim && (
                      <div className="bg-[#070b14] p-2 rounded border border-gray-800">
                        <span className="text-orange-400 font-bold text-[10px] block mb-0.5">
                          {targetAgent}:
                        </span>
                        <p className="text-gray-200 font-sans leading-relaxed">{criticalClaim}</p>
                      </div>
                    )}

                    {(similarity !== null || contradictionScore !== null || explanation) && (
                      <div className="p-2 rounded bg-black/40 border border-gray-800 text-[11px] space-y-1 font-mono">
                        <div className="flex flex-wrap gap-3 text-gray-400">
                          {similarity !== null && (
                            <span>
                              Similarity:{' '}
                              <strong className="text-gray-200">
                                {Number(similarity).toFixed(3)}
                              </strong>
                            </span>
                          )}
                          {contradictionScore !== null && (
                            <span>
                              Contradiction Score:{' '}
                              <strong className="text-rose-400">
                                {Number(contradictionScore).toFixed(3)}
                              </strong>
                            </span>
                          )}
                        </div>
                        {explanation && (
                          <div className="text-gray-300 font-sans text-[11px] pt-0.5">
                            <span className="text-gray-500 font-mono">Explanation: </span>
                            {explanation}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        ) : (
          <div className="p-2.5 rounded bg-[#070b14] border border-gray-800 text-gray-400 text-xs">
            {score !== null
              ? 'No contradictory claim pairs flagged. Both independent agents reached mutually consistent findings.'
              : `Evaluates whether independent ${sourceAgent} and ${targetAgent} agree on scientific findings.`}
          </div>
        )}
      </div>
    </section>
  );
}

export default PeerConsistencyPanel;
