import React from 'react';
import { ArrowRight, CheckCircle2, XCircle, AlertTriangle, Target, Clock, ShieldCheck } from 'lucide-react';
import { AttributionInfo } from '../api/client';

interface HandoffInspectorProps {
  evidenceOutput: any;
  faultRecord: any;
  validationResult: any;
  faultLocation: string;
  attribution?: AttributionInfo | null;
  detectionLatency?: number | null;
  detected?: boolean;
  detectedBy?: string;
}

export function HandoffInspector({
  evidenceOutput,
  faultRecord,
  validationResult,
  faultLocation,
  attribution,
  detectionLatency,
  detected,
  detectedBy,
}: HandoffInspectorProps) {
  const hasFault = Boolean(faultRecord && faultRecord.fault_type && faultRecord.fault_type !== 'none');
  const valValid = validationResult?.valid ?? null;
  const failedChecks: string[] = validationResult?.failed_checks || [];
  const valReason: string = validationResult?.reason || '';
  const checksObj = validationResult?.checks || {};
  const claimResults: any[] = validationResult?.claim_results || [];

  // Extract each axis status & actual reason from backend
  const getAxis = (checkKey: string, legacyKey: string, axisTitle: string) => {
    if (!validationResult) {
      return { pass: null, reason: 'Awaiting execution' };
    }
    if (checksObj && checksObj[checkKey] !== undefined) {
      const entry = checksObj[checkKey];
      const pass = Boolean(entry.passed !== undefined ? entry.passed : entry.valid);
      const reason = entry.reason || (pass ? 'Constraint satisfied' : 'Violation detected');
      return { pass, reason };
    }
    const failed = failedChecks.some((c) =>
      c.toLowerCase().includes(checkKey.toLowerCase()) || c.toLowerCase().includes(legacyKey.toLowerCase())
    );
    if (failed) {
      return { pass: false, reason: `Failed check: ${checkKey}` };
    }
    return { pass: true, reason: 'Check passed' };
  };

  const schemaCheck = getAxis('schema', 'structural', 'Schema');
  const contextCheck = getAxis('context', 'structural', 'Context Preservation');
  const intentCheck = getAxis('intent', 'intent', 'Intent Alignment');
  const groundingCheck = getAxis('citation_grounding', 'citation', 'Citation Grounding');
  const supportCheck = getAxis('claim_evidence_support', 'entailment', 'Claim-Evidence Support');
  const contradictionCheck = getAxis('contradiction', 'contradiction', 'Contradiction');
  const semanticCheck = getAxis('semantic_drift', 'semantic', 'Semantic Drift');
  const completenessCheck = getAxis('completeness', 'context', 'Completeness');

  const axes = [
    { name: '1. Schema', status: schemaCheck, desc: 'Pydantic schema contract & required fields' },
    { name: '2. Context Preservation', status: contextCheck, desc: 'Preservation of upstream query constraints' },
    { name: '3. Intent Alignment', status: intentCheck, desc: 'Direct alignment with research query intent' },
    { name: '4. Citation Grounding', status: groundingCheck, desc: 'Valid citation in SciFact corpus registry' },
    { name: '5. Claim-Evidence Support', status: supportCheck, desc: 'Grounded entailment in cited passage text' },
    { name: '6. Contradiction', status: contradictionCheck, desc: 'Absence of logical or polar negation with evidence' },
    { name: '7. Semantic Drift', status: semanticCheck, desc: 'Embedding cosine similarity above threshold' },
    { name: '8. Completeness', status: completenessCheck, desc: 'Substantive non-empty evidence representation' },
  ];

  const fromAgent = (faultLocation || '').startsWith('planner')
    ? 'Planner Agent'
    : (faultLocation || '').startsWith('critical')
    ? 'Critical Agent'
    : 'Evidence Agent';

  const toAgent = (faultLocation || '').startsWith('planner')
    ? 'Evidence Agent'
    : 'Sequential Validator';

  return (
    <section className="obs-panel border-gray-800 bg-[#0d1424]">
      <div className="obs-panel-header flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="font-bold text-white text-sm">SECTION 3 — HANDOFF RELIABILITY INSPECTOR</span>
          <span className="text-xs text-gray-400 font-mono">(Agent-to-Agent Verification)</span>
        </div>
        <div className="text-xs text-gray-400 font-mono">
          Edge: <span className="text-cyan-400 font-semibold">{faultLocation || 'evidence->validator'}</span>
        </div>
      </div>

      <div className="p-4 space-y-4 text-xs font-mono">
        {/* Transmission & Handoff Status Header */}
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 p-3 rounded bg-[#070b14] border border-gray-800">
          <div>
            <span className="text-gray-400 block text-[10px]">FROM:</span>
            <span className="text-sm font-bold text-blue-400">{fromAgent}</span>
          </div>
          <div>
            <span className="text-gray-400 block text-[10px]">TO:</span>
            <span className="text-sm font-bold text-teal-400">{toAgent}</span>
          </div>
          <div>
            <span className="text-gray-400 block text-[10px]">FAULT &amp; SEVERITY:</span>
            <span className={`text-sm font-bold ${hasFault ? 'text-amber-400' : 'text-gray-300'}`}>
              {hasFault ? `${faultRecord.fault_type} (${faultRecord.severity})` : 'None'}
            </span>
          </div>
          <div>
            <span className="text-gray-400 block text-[10px]">HANDOFF STATUS:</span>
            <span
              className={`text-sm font-bold inline-flex items-center gap-1.5 ${
                hasFault ? 'text-rose-400' : 'text-emerald-400'
              }`}
            >
              {hasFault ? (
                <>
                  <AlertTriangle className="w-4 h-4 text-rose-400" />
                  CORRUPTED
                </>
              ) : (
                <>
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  CLEAN
                </>
              )}
            </span>
          </div>
        </div>

        {/* 8-Axis Sequential Validation Grid */}
        <div>
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-gray-300 uppercase tracking-wider">
              8-Axis Sequential Validation Model
            </span>
            {valValid !== null && (
              <span
                className={`px-2 py-0.5 rounded text-[11px] font-bold ${
                  valValid
                    ? 'bg-emerald-950 text-emerald-300 border border-emerald-800'
                    : 'bg-rose-950 text-rose-300 border border-rose-800'
                }`}
              >
                OVERALL VALIDATION: {valValid ? 'PASS' : 'FAIL'}
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
            {axes.map((axis) => {
              const pass = axis.status.pass;
              return (
                <div
                  key={axis.name}
                  className={`p-2.5 rounded border text-left flex flex-col justify-between ${
                    pass === true
                      ? 'bg-emerald-950/20 border-emerald-900/60 text-emerald-300'
                      : pass === false
                      ? 'bg-rose-950/30 border-rose-800/70 text-rose-300'
                      : 'bg-[#070b14] border-gray-800 text-gray-500'
                  }`}
                >
                  <div>
                    <div className="text-[11px] font-semibold text-gray-200 mb-1">{axis.name}</div>
                    <div className="flex items-center gap-1.5 my-1 font-bold text-xs">
                      {pass === true ? (
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                      ) : pass === false ? (
                        <XCircle className="w-3.5 h-3.5 text-rose-400" />
                      ) : (
                        <span className="w-2.5 h-2.5 rounded-full bg-gray-700 inline-block" />
                      )}
                      <span>{pass === true ? 'PASS' : pass === false ? 'FAIL' : 'PENDING'}</span>
                    </div>
                  </div>
                  <div className="text-[10px] text-gray-400 mt-1 leading-snug">
                    {axis.status.reason && axis.status.reason !== 'Check passed' && axis.status.reason !== 'Awaiting execution'
                      ? axis.status.reason
                      : axis.desc}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Actual Validator Diagnostic Reason */}
          {valReason && (
            <div className="mt-3 p-2.5 rounded bg-[#070b14] border border-gray-800 text-[11px]">
              <span className="text-gray-400 font-semibold block mb-0.5">VALIDATOR DIAGNOSTIC REASON:</span>
              <p className="text-gray-200 font-mono whitespace-pre-wrap leading-relaxed">{valReason}</p>
            </div>
          )}
        </div>

        {/* Compact Root-Cause Attribution (Integrated here as instructed) */}
        {attribution && attribution.agent && attribution.agent !== 'none' && (
          <div className="p-3 rounded bg-[#0a1120] border border-blue-900/60 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-blue-300 font-bold text-xs flex items-center gap-1.5">
                <Target className="w-3.5 h-3.5 text-blue-400" />
                ROOT-CAUSE FAILURE ATTRIBUTION
              </span>
              <span className="text-[10px] text-cyan-300">
                Confidence: {attribution.confidence ? `${(attribution.confidence * 100).toFixed(1)}%` : 'N/A'}
              </span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
              <div>
                <span className="text-gray-500 block text-[10px]">ORIGINATING AGENT:</span>
                <span className="text-blue-400 font-bold">{attribution.agent}</span>
              </div>
              <div>
                <span className="text-gray-500 block text-[10px]">FAULTED HANDOFF:</span>
                <span className="text-cyan-300 font-bold">{attribution.handoff}</span>
              </div>
              <div>
                <span className="text-gray-500 block text-[10px]">DETECTION LATENCY:</span>
                <span className="text-purple-300 font-bold">
                  {detectionLatency !== null && detectionLatency !== undefined
                    ? `${(detectionLatency * 1000).toFixed(1)}ms`
                    : 'Real-time'}
                </span>
              </div>
              <div>
                <span className="text-gray-500 block text-[10px]">DETECTED BY:</span>
                <span className="text-amber-300 font-bold">{(detectedBy || 'Validator').toUpperCase()}</span>
              </div>
            </div>

            {attribution.explanation && (
              <p className="text-[11px] text-gray-300 font-mono leading-relaxed bg-[#070b14] p-2 rounded border border-gray-800">
                {attribution.explanation}
              </p>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
export default HandoffInspector;
