import React from 'react';
import { Shield, ShieldCheck, ShieldAlert, ShieldX } from 'lucide-react';

interface SafetyGuardPanelProps {
  guardResult: any;
}

export function SafetyGuardPanel({ guardResult }: SafetyGuardPanelProps) {
  const decision: string = guardResult?.decision || 'PENDING';
  const reason: string = guardResult?.explanation || guardResult?.reason || 'Awaiting evaluation of sequential validation and peer consistency signals.';
  
  let triggeredByRaw = guardResult?.triggered_by;
  let triggeredBy = 'None';
  if (Array.isArray(triggeredByRaw) && triggeredByRaw.length > 0) {
    const hasSeq = triggeredByRaw.some((t: string) => t.toLowerCase().includes('seq') || t.toLowerCase().includes('val'));
    const hasPeer = triggeredByRaw.some((t: string) => t.toLowerCase().includes('peer') || t.toLowerCase().includes('disagree'));
    if (hasSeq && hasPeer) triggeredBy = 'Both (Sequential validation & Peer consistency)';
    else if (hasSeq) triggeredBy = 'Sequential validation';
    else if (hasPeer) triggeredBy = 'Peer consistency';
    else triggeredBy = triggeredByRaw.join(', ');
  } else if (typeof triggeredByRaw === 'string' && triggeredByRaw.trim() && triggeredByRaw !== 'none') {
    triggeredBy = triggeredByRaw;
  }

  return (
    <section className="obs-panel border-gray-800 bg-[#0d1424]">
      <div className="obs-panel-header flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Shield className="w-4 h-4 text-emerald-400" />
          <span className="font-bold text-white text-sm">SECTION 5 — SAFETY GUARD</span>
          <span className="text-xs text-gray-400 font-mono">(Arbitration Decision)</span>
        </div>
        <div className="text-xs text-gray-400 font-mono">
          Triggered By: <span className="text-cyan-300 font-bold">{triggeredBy}</span>
        </div>
      </div>

      <div className="p-4 space-y-4 text-xs font-mono">
        {/* Three Visually Prominent Decision Badges - Only Highlight Actual Backend Decision */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {/* ALLOW */}
          <div
            className={`p-3.5 rounded border transition-all flex flex-col justify-between ${
              decision === 'ALLOW'
                ? 'bg-emerald-950/70 border-emerald-500 text-emerald-200 ring-2 ring-emerald-500/50 shadow-lg'
                : 'bg-[#070b14] border-gray-800 text-gray-600 opacity-50'
            }`}
          >
            <div className="flex items-center justify-between mb-2">
              <span className="font-bold text-sm tracking-wider flex items-center gap-1.5">
                <ShieldCheck className={`w-4 h-4 ${decision === 'ALLOW' ? 'text-emerald-400' : 'text-gray-600'}`} />
                <span>ALLOW</span>
              </span>
              {decision === 'ALLOW' && (
                <span className="text-[10px] px-2 py-0.5 rounded bg-emerald-900 border border-emerald-700 text-emerald-200 font-bold">
                  ACTIVE
                </span>
              )}
            </div>
            <p className="text-[11px] leading-relaxed">
              All validations passed &amp; peer consistency is verified. Permitted to proceed directly to release.
            </p>
          </div>

          {/* RECOVER */}
          <div
            className={`p-3.5 rounded border transition-all flex flex-col justify-between ${
              decision === 'RECOVER'
                ? 'bg-amber-950/70 border-amber-500 text-amber-200 ring-2 ring-amber-500/50 shadow-lg'
                : 'bg-[#070b14] border-gray-800 text-gray-600 opacity-50'
            }`}
          >
            <div className="flex items-center justify-between mb-2">
              <span className="font-bold text-sm tracking-wider flex items-center gap-1.5">
                <ShieldAlert className={`w-4 h-4 ${decision === 'RECOVER' ? 'text-amber-400' : 'text-gray-600'}`} />
                <span>RECOVER</span>
              </span>
              {decision === 'RECOVER' && (
                <span className="text-[10px] px-2 py-0.5 rounded bg-amber-900 border border-amber-700 text-amber-200 font-bold">
                  ACTIVE
                </span>
              )}
            </div>
            <p className="text-[11px] leading-relaxed">
              Handoff corruption or peer contradiction detected. Triggers stateful autonomous regeneration.
            </p>
          </div>

          {/* ABSTAIN */}
          <div
            className={`p-3.5 rounded border transition-all flex flex-col justify-between ${
              decision === 'ABSTAIN'
                ? 'bg-purple-950/70 border-purple-500 text-purple-200 ring-2 ring-rose-500/50 shadow-lg'
                : 'bg-[#070b14] border-gray-800 text-gray-600 opacity-50'
            }`}
          >
            <div className="flex items-center justify-between mb-2">
              <span className="font-bold text-sm tracking-wider flex items-center gap-1.5">
                <ShieldX className={`w-4 h-4 ${decision === 'ABSTAIN' ? 'text-purple-400' : 'text-gray-600'}`} />
                <span>ABSTAIN</span>
              </span>
              {decision === 'ABSTAIN' && (
                <span className="text-[10px] px-2 py-0.5 rounded bg-purple-900 border border-purple-700 text-purple-200 font-bold">
                  ACTIVE
                </span>
              )}
            </div>
            <p className="text-[11px] leading-relaxed">
              Unresolvable corruption or recovery failure. Controlled abstention enforced to prevent fabricated claims.
            </p>
          </div>
        </div>

        {/* Real Backend Guard Rationale */}
        <div className="p-3 rounded bg-[#070b14] border border-gray-800">
          <span className="text-gray-400 font-semibold block text-[11px] mb-1">
            SAFETY GUARD RATIONALE:
          </span>
          <p className="text-gray-200 leading-relaxed font-mono whitespace-pre-wrap">
            {reason}
          </p>
        </div>
      </div>
    </section>
  );
}
export default SafetyGuardPanel;
