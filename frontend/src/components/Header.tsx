import {
  Activity,
  Radio,
  Cpu,
  CheckCircle2,
  XCircle,
  RefreshCw,
  Sparkles,
} from 'lucide-react';
import { SystemHealth } from '../api/client';
import { GeminiConfig } from '../types';

interface HeaderProps {
  health: SystemHealth | null;
  wsStatus: 'connected' | 'reconnecting' | 'disconnected';
  isRunning: boolean;
  activeRunId: string | null;
  provider: string;
  model?: string;
  geminiConfig?: GeminiConfig | null;
  onRefreshHealth: () => void;
  onOpenGeminiModal?: () => void;
}

export function Header({
  health,
  wsStatus,
  isRunning,
  activeRunId,
  provider,
  model,
  geminiConfig,
  onRefreshHealth,
  onOpenGeminiModal,
}: HeaderProps) {
  const isBackendOnline = health?.backend === 'online';

  const providerLabel =
    provider === 'mock'
      ? 'Mock LLM'
      : provider === 'gemini'
      ? `Gemini (${model || 'flash-lite'})`
      : provider;

  return (
    <header className="border-b border-gray-800 bg-[#0e1524] px-4 py-3 sticky top-0 z-50 shadow-md">
      <div className="max-w-7xl mx-auto flex flex-col md:flex-row md:items-center justify-between gap-3">
        {/* Title & Subtitle */}
        <div>
          <div className="flex items-center gap-2">
            <span className="inline-block w-2.5 h-2.5 rounded-full bg-blue-500 animate-pulse"></span>
            <h1 className="text-lg font-bold tracking-tight text-white font-mono">
              MAS RELIABILITY OBSERVATORY
            </h1>
            <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-gray-800 border border-gray-700 text-gray-300">
              Research
            </span>
          </div>
          <p className="text-xs text-gray-400 mt-0.5">
            Runtime Handoff Verification &amp; Guarded Recovery
          </p>
        </div>

        {/* Small Live Indicators */}
        <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
          {/* Backend Status */}
          <div
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded border ${
              isBackendOnline
                ? 'bg-emerald-950/60 border-emerald-800 text-emerald-300'
                : 'bg-rose-950/60 border-rose-800 text-rose-300'
            }`}
          >
            {isBackendOnline ? (
              <span className="w-2 h-2 rounded-full bg-emerald-400 inline-block"></span>
            ) : (
              <span className="w-2 h-2 rounded-full bg-rose-400 inline-block"></span>
            )}
            <span>Backend: {isBackendOnline ? 'ONLINE' : 'OFFLINE'}</span>
          </div>

          {/* WebSocket Status */}
          <div
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded border ${
              wsStatus === 'connected'
                ? 'bg-emerald-950/60 border-emerald-800 text-emerald-300'
                : wsStatus === 'reconnecting'
                ? 'bg-amber-950/60 border-amber-800 text-amber-300'
                : 'bg-rose-950/60 border-rose-800 text-rose-300'
            }`}
          >
            <Radio className="w-3.5 h-3.5" />
            <span>
              WebSocket:{' '}
              {wsStatus === 'connected'
                ? 'LIVE'
                : wsStatus === 'reconnecting'
                ? 'RECONNECTING'
                : 'OFFLINE'}
            </span>
          </div>

          {/* Pipeline Status */}
          <div
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded border ${
              isRunning
                ? 'bg-blue-950/60 border-blue-800 text-blue-300'
                : 'bg-gray-800/80 border-gray-700 text-gray-300'
            }`}
          >
            <Activity className={`w-3.5 h-3.5 ${isRunning ? 'animate-spin' : ''}`} />
            <span>Pipeline: {isRunning ? 'RUNNING' : 'READY'}</span>
          </div>

          {/* Model */}
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded border bg-purple-950/50 border-purple-800 text-purple-300">
            <Cpu className="w-3.5 h-3.5" />
            <span>Model: {providerLabel}</span>
          </div>

          {/* Gemini Cloud Integration */}
          <button
            type="button"
            onClick={onOpenGeminiModal}
            title="Configure Google Gemini Cloud Integration & Test Live API"
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded border transition-colors cursor-pointer ${
              geminiConfig?.available
                ? 'bg-blue-950/60 border-blue-700/80 text-blue-300 hover:bg-blue-900/60 hover:text-white'
                : 'bg-gray-800/80 border-gray-700 text-gray-400 hover:text-white'
            }`}
          >
            <Sparkles className="w-3.5 h-3.5 text-blue-400" />
            <span>Gemini: {geminiConfig?.available ? 'CONNECTED' : 'CONFIG'}</span>
            {geminiConfig?.project_number && (
              <span className="text-[10px] text-gray-400 font-mono hidden sm:inline">
                (#{geminiConfig.project_number})
              </span>
            )}
          </button>

          {/* Active Run ID */}
          {activeRunId && (
            <div className="flex items-center gap-1.5 px-2.5 py-1 rounded border bg-cyan-950/50 border-cyan-800 text-cyan-300 font-semibold">
              <span>Run ID: {activeRunId}</span>
            </div>
          )}

          {/* Refresh Button */}
          <button
            onClick={onRefreshHealth}
            title="Refresh system status"
            className="p-1.5 rounded border border-gray-700 bg-gray-800 hover:bg-gray-700 text-gray-400 hover:text-white transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </header>
  );
}
export default Header;
