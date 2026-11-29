import React from 'react';
import { RotateCcw, CheckCircle2, XCircle, ArrowRight, ShieldCheck, RefreshCw } from 'lucide-react';

interface RecoveryPanelProps {
  recoveryEvents: any[];
  recovered: boolean;
  verified: boolean;
  abstained: boolean;
  guardDecision: string;
  recoveryStatus?: string;
  finalStatus?: string;
  revalidationReason?: string;
}

export function RecoveryPanel({
  recoveryEvents = [],
  recovered,
  verified,
  abstained,
  guardDecision,
  recoveryStatus,
  finalStatus,
  revalidationReason,
}: RecoveryPanelProps) {
  const attempted = guardDecision === 'RECOVER' || recoveryEvents.length > 0;
  const isSuccess = Boolean(
    (recoveryStatus === 'SUCCESS' || (recovered && verified)) && !abstained && finalStatus !== 'ABSTAINED'
  );

  return (
    <section className="obs-panel border-gray-800 bg-[#0d1424]">
      <div className="obs-panel-header flex items-center justify-between">
        <div className="flex items-center gap-2">
          <RotateCcw className="w-4 h-4 text-cyan-400" />
          <span className="font-bold text-white text-sm">SECTION 6 — AUTONOMOUS RECOVERY</span>
          <span className="text-xs text-gray-400 font-mono">(Self-Healing State Machine)</span>
        </div>
        <div className="text-xs text-gray-400 font-mono">
          Status:{' '}
          <span
            className={`font-bold ${
              !attempted
                ? 'text-gray-400'
                : isSuccess
                ? 'text-emerald-400'
                : abstained
                ? 'text-purple-400'
                : 'text-rose-400'
            }`}
          >
            {!attempted ? 'Recovery not required' : isSuccess ? 'RECOVERED' : abstained ? 'ABSTAINED' : 'FAILED'}
          </span>
        </div>
      </div>

      <div className="p-4 space-y-4 text-xs font-mono">
        {/* Recovery State Machine Diagram */}
        <div className="p-3 rounded bg-[#070b14] border border-gray-800 overflow-x-auto">
          <span className="text-[10px] text-gray-400 uppercase font-semibold block mb-2">
            Recovery State Machine Flow:
          </span>
          <div className="flex items-center gap-2 text-[11px] min-w-[700px]">
            <div className={`px-2 py-1 rounded border ${attempted ? 'bg-amber-950/60 border-amber-800 text-amber-300 font-bold' : 'bg-gray-800 border-gray-700 text-gray-500'}`}>
              Fault Detected
            </div>
            <ArrowRight className="w-3.5 h-3.5 text-gray-600 flex-shrink-0" />
            <div className={`px-2 py-1 rounded border ${guardDecision === 'RECOVER' ? 'bg-amber-950/60 border-amber-800 text-amber-300 font-bold' : 'bg-gray-800 border-gray-700 text-gray-500'}`}>
              Guard &rarr; RECOVER
            </div>
            <ArrowRight className="w-3.5 h-3.5 text-gray-600 flex-shrink-0" />
            <div className={`px-2 py-1 rounded border ${attempted ? 'bg-blue-950/60 border-blue-800 text-blue-300' : 'bg-gray-800 border-gray-700 text-gray-500'}`}>
              Regenerate / Repair
            </div>
            <ArrowRight className="w-3.5 h-3.5 text-gray-600 flex-shrink-0" />
            <div className={`px-2 py-1 rounded border ${attempted ? 'bg-indigo-950/60 border-indigo-800 text-indigo-300' : 'bg-gray-800 border-gray-700 text-gray-500'}`}>
              Cross-Signal Check
            </div>
            <ArrowRight className="w-3.5 h-3.5 text-gray-600 flex-shrink-0" />
            <div className={`px-2 py-1 rounded border ${verified ? 'bg-teal-950/60 border-teal-800 text-teal-300 font-bold' : attempted ? 'bg-rose-950/60 border-rose-800 text-rose-300' : 'bg-gray-800 border-gray-700 text-gray-500'}`}>
              Re-validation
            </div>
            <ArrowRight className="w-3.5 h-3.5 text-gray-600 flex-shrink-0" />
            <div className={`px-2 py-1 rounded border ${isSuccess ? 'bg-emerald-950/80 border-emerald-700 text-emerald-300 font-bold' : abstained ? 'bg-purple-950/80 border-purple-700 text-purple-300 font-bold' : 'bg-gray-800 border-gray-700 text-gray-500'}`}>
              {isSuccess ? 'Recovered' : abstained ? 'Abstained' : 'Final Decision'}
            </div>
          </div>
        </div>

        {/* Actual Backend Values Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 p-3 rounded bg-[#070b14] border border-gray-800">
          <div>
            <span className="text-gray-400 text-[10px] block">RECOVERY STATUS</span>
            <span
              className={`text-xs font-bold ${
                !attempted ? 'text-gray-400' : isSuccess ? 'text-emerald-400' : abstained ? 'text-purple-400' : 'text-rose-400'
              }`}
            >
              {!attempted ? 'Not Required' : isSuccess ? 'SUCCESS' : abstained ? 'ABSTAINED' : 'FAILED'}
            </span>
          </div>

          <div>
            <span className="text-gray-400 text-[10px] block">RECOVERY ATTEMPTED</span>
            <span className={`text-xs font-bold ${attempted ? 'text-amber-400' : 'text-gray-500'}`}>
              {attempted ? 'YES' : 'NO'}
            </span>
          </div>

          <div>
            <span className="text-gray-400 text-[10px] block">REGENERATION RESULT</span>
            <span className={`text-xs font-bold ${recovered ? 'text-emerald-400' : attempted ? 'text-rose-400' : 'text-gray-500'}`}>
              {recovered ? 'REGENERATED' : attempted ? 'FAILED' : 'N/A'}
            </span>
          </div>

          <div>
            <span className="text-gray-400 text-[10px] block">CROSS VALIDATION</span>
            <span className={`text-xs font-bold ${verified ? 'text-emerald-400' : attempted ? 'text-rose-400' : 'text-gray-500'}`}>
              {verified ? 'VERIFIED' : attempted ? 'UNVERIFIED' : 'N/A'}
            </span>
          </div>

          <div>
            <span className="text-gray-400 text-[10px] block">RE-VALIDATION</span>
            <span className={`text-xs font-bold ${verified ? 'text-emerald-400' : attempted ? 'text-rose-400' : 'text-gray-500'}`}>
              {verified ? 'PASS' : attempted ? 'FAIL' : 'N/A'}
            </span>
          </div>

          <div>
            <span className="text-gray-400 text-[10px] block">FINAL DISPOSITION</span>
            <span
              className={`text-xs font-bold ${
                isSuccess ? 'text-emerald-400' : abstained ? 'text-purple-400' : 'text-gray-300'
              }`}
            >
              {isSuccess ? 'RELEASE (RECOVERED)' : abstained ? 'ABSTAIN (SAFE)' : 'ALLOW (CLEAN)'}
            </span>
          </div>
        </div>

        {/* If no recovery happened, show clear message */}
        {!attempted && (
          <div className="p-2.5 rounded bg-[#070b14] border border-gray-800 text-gray-400 text-xs">
            Recovery not required. The handoff passed sequential validation and peer consistency on the initial run.
          </div>
        )}

        {/* Detailed Re-validation rationale when recovery occurred */}
        {attempted && revalidationReason && (
          <div className="p-2.5 rounded bg-[#070b14] border border-gray-800 text-[11px]">
            <span className="text-gray-400 font-semibold block mb-0.5">RE-VALIDATION AUDIT:</span>
            <p className="text-gray-200 font-mono">{revalidationReason}</p>
          </div>
        )}

        {/* Recovery Attempts List */}
        {recoveryEvents.length > 0 && (
          <div>
            <span className="text-gray-300 font-semibold block mb-1.5 uppercase text-[11px]">
              Recovery Cycles Logged ({recoveryEvents.length}):
            </span>
            <div className="space-y-1.5">
              {recoveryEvents.map((ev: any, idx: number) => (
                <div key={idx} className="p-2 rounded bg-[#070b14] border border-gray-800 text-[11px] flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-cyan-400">Attempt #{idx + 1}</span>
                    <span className="text-gray-400">
                      Triggered by: <code className="text-gray-300">{Array.isArray(ev.triggered_by) ? ev.triggered_by.join(', ') : ev.triggered_by}</code>
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className={ev.recovered ? 'text-emerald-400' : 'text-rose-400'}>
                      Regenerated: {ev.recovered ? 'PASS' : 'FAIL'}
                    </span>
                    <span className={ev.verified ? 'text-emerald-400' : 'text-rose-400'}>
                      Re-verified: {ev.verified ? 'PASS' : 'FAIL'}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
export default RecoveryPanel;
