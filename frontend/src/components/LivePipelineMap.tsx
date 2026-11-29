import React from 'react';
import {
  FileText,
  Workflow,
  Search,
  BookOpen,
  Scale,
  AlertTriangle,
  CheckCircle,
  Users,
  Shield,
  RotateCcw,
  CheckCheck,
  Award,
  ChevronRight,
} from 'lucide-react';
import { PipelineStageId, StageNode, StageStatus } from '../types';

interface LivePipelineMapProps {
  stages: Record<PipelineStageId, StageNode>;
  selectedStageId: PipelineStageId | null;
  onSelectStage: (id: PipelineStageId) => void;
  guardDecision?: string;
  recovered?: boolean;
  abstained?: boolean;
}

export function LivePipelineMap({
  stages,
  selectedStageId,
  onSelectStage,
  guardDecision,
  recovered,
  abstained,
}: LivePipelineMapProps) {
  const getNodeBorder = (status: StageStatus, isSelected: boolean) => {
    const base = isSelected ? 'ring-2 ring-blue-400 ' : '';
    switch (status) {
      case 'running':
        return base + 'border-blue-500 bg-blue-950/40 text-blue-200 animate-pulse';
      case 'completed':
        return base + 'border-emerald-600 bg-emerald-950/30 text-emerald-200';
      case 'flagged':
        return base + 'border-amber-500 bg-amber-950/40 text-amber-200';
      case 'failed':
        return base + 'border-rose-600 bg-rose-950/40 text-rose-200';
      case 'recovered':
        return base + 'border-teal-500 bg-teal-950/40 text-teal-200';
      case 'abstained':
        return base + 'border-purple-600 bg-purple-950/30 text-purple-200';
      default:
        return base + 'border-gray-800 bg-[#070b14] text-gray-400 hover:border-gray-700';
    }
  };

  const getStatusBadge = (status: StageStatus) => {
    switch (status) {
      case 'running':
        return <span className="text-[9px] px-1.5 py-0.2 rounded bg-blue-900/80 border border-blue-700 text-blue-300 font-mono font-bold">RUNNING</span>;
      case 'completed':
        return <span className="text-[9px] px-1.5 py-0.2 rounded bg-emerald-900/80 border border-emerald-700 text-emerald-300 font-mono font-bold">PASS</span>;
      case 'flagged':
        return <span className="text-[9px] px-1.5 py-0.2 rounded bg-amber-900/80 border border-amber-700 text-amber-300 font-mono font-bold">FLAGGED</span>;
      case 'failed':
        return <span className="text-[9px] px-1.5 py-0.2 rounded bg-rose-900/80 border border-rose-700 text-rose-300 font-mono font-bold">FAIL</span>;
      case 'recovered':
        return <span className="text-[9px] px-1.5 py-0.2 rounded bg-teal-900/80 border border-teal-700 text-teal-300 font-mono font-bold">RECOVERED</span>;
      case 'abstained':
        return <span className="text-[9px] px-1.5 py-0.2 rounded bg-purple-900/80 border border-purple-700 text-purple-300 font-mono font-bold">ABSTAINED</span>;
      default:
        return <span className="text-[9px] px-1.5 py-0.2 rounded bg-gray-800 text-gray-500 font-mono">IDLE</span>;
    }
  };

  return (
    <section className="obs-panel border-gray-800 bg-[#0d1424]">
      <div className="obs-panel-header flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Workflow className="w-4 h-4 text-blue-400" />
          <span className="font-bold text-white text-sm">SECTION 2 — LIVE PIPELINE</span>
          <span className="text-xs text-gray-400 font-mono">(Runtime Multi-Agent Topology)</span>
        </div>
        <div className="text-xs text-gray-400 font-mono">
          Click any stage node to inspect real runtime inputs and outputs
        </div>
      </div>

      <div className="p-4 overflow-x-auto">
        <div className="flex items-stretch justify-between gap-1.5 min-w-[1100px]">
          {/* 1. Research Question */}
          <button
            type="button"
            onClick={() => onSelectStage('input')}
            className={`flex-1 p-2 rounded border text-left flex flex-col justify-between transition-all ${getNodeBorder(
              stages.input?.status || 'idle',
              selectedStageId === 'input'
            )}`}
          >
            <div>
              <div className="flex items-center justify-between mb-1">
                <FileText className="w-3.5 h-3.5 text-gray-400" />
                {getStatusBadge(stages.input?.status || 'idle')}
              </div>
              <div className="font-semibold text-xs text-white">Research Question</div>
              <div className="text-[10px] text-gray-400">Query Input</div>
            </div>
            <div className="text-[10px] font-mono text-gray-400 truncate mt-1.5">
              {stages.input?.detail || 'Input Claim'}
            </div>
          </button>

          <div className="flex items-center text-gray-600">
            <ChevronRight className="w-3.5 h-3.5" />
          </div>

          {/* 2. Planner */}
          <button
            type="button"
            onClick={() => onSelectStage('planner')}
            className={`flex-1 p-2 rounded border text-left flex flex-col justify-between transition-all ${getNodeBorder(
              stages.planner?.status || 'idle',
              selectedStageId === 'planner'
            )}`}
          >
            <div>
              <div className="flex items-center justify-between mb-1">
                <Workflow className="w-3.5 h-3.5 text-indigo-400" />
                {getStatusBadge(stages.planner?.status || 'idle')}
              </div>
              <div className="font-semibold text-xs text-white">Planner</div>
              <div className="text-[10px] text-gray-400">Decomposition</div>
            </div>
            <div className="text-[10px] font-mono text-gray-400 truncate mt-1.5">
              {stages.planner?.detail || 'Subtasks'}
            </div>
          </button>

          <div className="flex items-center text-gray-600">
            <ChevronRight className="w-3.5 h-3.5" />
          </div>

          {/* 3. SciFact Retriever */}
          <button
            type="button"
            onClick={() => onSelectStage('retrieval')}
            className={`flex-1 p-2 rounded border text-left flex flex-col justify-between transition-all ${getNodeBorder(
              stages.retrieval?.status || 'idle',
              selectedStageId === 'retrieval'
            )}`}
          >
            <div>
              <div className="flex items-center justify-between mb-1">
                <Search className="w-3.5 h-3.5 text-amber-400" />
                {getStatusBadge(stages.retrieval?.status || 'idle')}
              </div>
              <div className="font-semibold text-xs text-white">SciFact Retriever</div>
              <div className="text-[10px] text-gray-400">Dense Index</div>
            </div>
            <div className="text-[10px] font-mono text-gray-400 truncate mt-1.5">
              {stages.retrieval?.detail || 'Dense Search'}
            </div>
          </button>

          <div className="flex items-center text-gray-600">
            <ChevronRight className="w-3.5 h-3.5" />
          </div>

          {/* 4 & 5. Evidence & Critical Agents (Parallel) */}
          <div className="flex flex-col gap-1 flex-1">
            <button
              type="button"
              onClick={() => onSelectStage('evidence')}
              className={`p-1.5 rounded border text-left flex items-center justify-between transition-all ${getNodeBorder(
                stages.evidence?.status || 'idle',
                selectedStageId === 'evidence'
              )}`}
            >
              <div>
                <div className="font-semibold text-[11px] text-white flex items-center gap-1">
                  <BookOpen className="w-3 h-3 text-blue-400" />
                  <span>Evidence Agent</span>
                </div>
                <div className="text-[9px] text-gray-400">Grounded Claims</div>
              </div>
              {getStatusBadge(stages.evidence?.status || 'idle')}
            </button>

            <button
              type="button"
              onClick={() => onSelectStage('critical')}
              className={`p-1.5 rounded border text-left flex items-center justify-between transition-all ${getNodeBorder(
                stages.critical?.status || 'idle',
                selectedStageId === 'critical'
              )}`}
            >
              <div>
                <div className="font-semibold text-[11px] text-white flex items-center gap-1">
                  <Scale className="w-3 h-3 text-orange-400" />
                  <span>Critical Agent</span>
                </div>
                <div className="text-[9px] text-gray-400">Counter-Evidence</div>
              </div>
              {getStatusBadge(stages.critical?.status || 'idle')}
            </button>
          </div>

          <div className="flex items-center text-gray-600">
            <ChevronRight className="w-3.5 h-3.5" />
          </div>

          {/* 6. Handoff */}
          <button
            type="button"
            onClick={() => onSelectStage('fault')}
            className={`flex-1 p-2 rounded border text-left flex flex-col justify-between transition-all ${getNodeBorder(
              stages.fault?.status || 'idle',
              selectedStageId === 'fault'
            )}`}
          >
            <div>
              <div className="flex items-center justify-between mb-1">
                <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
                {getStatusBadge(stages.fault?.status || 'idle')}
              </div>
              <div className="font-semibold text-xs text-white">Handoff</div>
              <div className="text-[10px] text-gray-400">Fault Injection</div>
            </div>
            <div className="text-[10px] font-mono text-gray-400 truncate mt-1.5">
              {stages.fault?.detail || 'Handoff Boundary'}
            </div>
          </button>

          <div className="flex items-center text-gray-600">
            <ChevronRight className="w-3.5 h-3.5" />
          </div>

          {/* 7. Sequential Validator */}
          <button
            type="button"
            onClick={() => onSelectStage('validation')}
            className={`flex-1 p-2 rounded border text-left flex flex-col justify-between transition-all ${getNodeBorder(
              stages.validation?.status || 'idle',
              selectedStageId === 'validation'
            )}`}
          >
            <div>
              <div className="flex items-center justify-between mb-1">
                <CheckCircle className="w-3.5 h-3.5 text-teal-400" />
                {getStatusBadge(stages.validation?.status || 'idle')}
              </div>
              <div className="font-semibold text-xs text-white">Sequential Validator</div>
              <div className="text-[10px] text-gray-400">8-Axis Audit</div>
            </div>
            <div className="text-[10px] font-mono text-gray-400 truncate mt-1.5">
              {stages.validation?.detail || 'Validation'}
            </div>
          </button>

          <div className="flex items-center text-gray-600">
            <ChevronRight className="w-3.5 h-3.5" />
          </div>

          {/* 8. Peer Consistency */}
          <button
            type="button"
            onClick={() => onSelectStage('peer')}
            className={`flex-1 p-2 rounded border text-left flex flex-col justify-between transition-all ${getNodeBorder(
              stages.peer?.status || 'idle',
              selectedStageId === 'peer'
            )}`}
          >
            <div>
              <div className="flex items-center justify-between mb-1">
                <Users className="w-3.5 h-3.5 text-pink-400" />
                {getStatusBadge(stages.peer?.status || 'idle')}
              </div>
              <div className="font-semibold text-xs text-white">Peer Consistency</div>
              <div className="text-[10px] text-gray-400">Cross-Agent NLI</div>
            </div>
            <div className="text-[10px] font-mono text-gray-400 truncate mt-1.5">
              {stages.peer?.detail || 'Peer Check'}
            </div>
          </button>

          <div className="flex items-center text-gray-600">
            <ChevronRight className="w-3.5 h-3.5" />
          </div>

          {/* 9. Safety Guard */}
          <button
            type="button"
            onClick={() => onSelectStage('guard')}
            className={`flex-1 p-2 rounded border text-left flex flex-col justify-between transition-all ${getNodeBorder(
              stages.guard?.status || 'idle',
              selectedStageId === 'guard'
            )}`}
          >
            <div>
              <div className="flex items-center justify-between mb-1">
                <Shield className="w-3.5 h-3.5 text-emerald-400" />
                {getStatusBadge(stages.guard?.status || 'idle')}
              </div>
              <div className="font-semibold text-xs text-white">Safety Guard</div>
              <div className="text-[10px] text-gray-400">Arbitration</div>
            </div>
            <div className="text-[10px] font-mono text-gray-300 font-bold truncate mt-1.5">
              {stages.guard?.detail || (guardDecision ? `Guard: ${guardDecision}` : 'Deciding')}
            </div>
          </button>

          <div className="flex items-center text-gray-600">
            <ChevronRight className="w-3.5 h-3.5" />
          </div>

          {/* 10. Recovery */}
          <button
            type="button"
            onClick={() => onSelectStage('recovery')}
            className={`flex-1 p-2 rounded border text-left flex flex-col justify-between transition-all ${getNodeBorder(
              stages.recovery?.status || 'idle',
              selectedStageId === 'recovery'
            )}`}
          >
            <div>
              <div className="flex items-center justify-between mb-1">
                <RotateCcw className="w-3.5 h-3.5 text-cyan-400" />
                {getStatusBadge(stages.recovery?.status || 'idle')}
              </div>
              <div className="font-semibold text-xs text-white">Recovery</div>
              <div className="text-[10px] text-gray-400">Self-Healing</div>
            </div>
            <div className="text-[10px] font-mono text-gray-400 truncate mt-1.5">
              {stages.recovery?.detail || (recovered ? 'Recovered' : 'Not Required')}
            </div>
          </button>

          <div className="flex items-center text-gray-600">
            <ChevronRight className="w-3.5 h-3.5" />
          </div>

          {/* 11. Re-validation */}
          <button
            type="button"
            onClick={() => onSelectStage('revalidation')}
            className={`flex-1 p-2 rounded border text-left flex flex-col justify-between transition-all ${getNodeBorder(
              stages.revalidation?.status || 'idle',
              selectedStageId === 'revalidation'
            )}`}
          >
            <div>
              <div className="flex items-center justify-between mb-1">
                <CheckCheck className="w-3.5 h-3.5 text-teal-300" />
                {getStatusBadge(stages.revalidation?.status || 'idle')}
              </div>
              <div className="font-semibold text-xs text-white">Re-validation</div>
              <div className="text-[10px] text-gray-400">Cross-Signal Check</div>
            </div>
            <div className="text-[10px] font-mono text-gray-400 truncate mt-1.5">
              {stages.revalidation?.detail || 'Re-verify Repair'}
            </div>
          </button>

          <div className="flex items-center text-gray-600">
            <ChevronRight className="w-3.5 h-3.5" />
          </div>

          {/* 12. Final Decision */}
          <button
            type="button"
            onClick={() => onSelectStage('synthesis')}
            className={`flex-1 p-2 rounded border text-left flex flex-col justify-between transition-all ${getNodeBorder(
              stages.synthesis?.status || 'idle',
              selectedStageId === 'synthesis'
            )}`}
          >
            <div>
              <div className="flex items-center justify-between mb-1">
                <Award className="w-3.5 h-3.5 text-green-400" />
                {getStatusBadge(stages.synthesis?.status || 'idle')}
              </div>
              <div className="font-semibold text-xs text-white">Final Decision</div>
              <div className="text-[10px] text-gray-400">Release / Abstain</div>
            </div>
            <div className="text-[10px] font-mono text-gray-400 truncate mt-1.5">
              {stages.synthesis?.detail || (abstained ? 'Abstained' : 'Decision')}
            </div>
          </button>
        </div>
      </div>
    </section>
  );
}
export default LivePipelineMap;
