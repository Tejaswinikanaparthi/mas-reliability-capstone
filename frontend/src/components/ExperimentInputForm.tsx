import React, { useState } from 'react';
import { Play, Settings2, HelpCircle, AlertTriangle, ShieldCheck, ArrowRight, Sparkles, Send, Key, RefreshCw } from 'lucide-react';
import { ExperimentConfig, GeminiConfig } from '../types';
import { api } from '../api/client';

const SAMPLE_QUESTIONS = [
  {
    label: 'Folate & Homocysteine',
    claim: 'A deficiency of folate increases blood levels of homocysteine.',
  },
  {
    label: 'Vitamin D & Immunity',
    claim: 'What are the biological and physiological effects of vitamin D deficiency on immune response?',
  },
  {
    label: 'Smoking & Lung Cancer',
    claim: 'What is the epidemiological and pathological relationship between cigarette smoking and lung cancer?',
  },
  {
    label: 'Chondrosarcoma (SciFact)',
    claim: 'Does 10-20% of chondrosarcomas arise from secondary chondrosarcomas?',
  },
];

const FAULT_OPTIONS = [
  { value: 'none', label: 'None (Clean Baseline Run)', desc: 'Uncorrupted handoff between agents' },
  { value: 'drop_field', label: 'drop_field (Omission)', desc: 'Strips supporting citations from claims' },
  { value: 'contradict_claim', label: 'contradict_claim (Contradiction)', desc: 'Inverts claim polarity to contradict literature' },
  { value: 'wrong_source', label: 'wrong_source (Misattribution)', desc: 'Points citation to irrelevant real corpus passage' },
  { value: 'fabricated_citation', label: 'fabricated_citation (Fake Citation ID)', desc: 'Synthesizes non-existent citation ID' },
  { value: 'fabricated_detail', label: 'fabricated_detail (Hallucination)', desc: 'Appends ungrounded factual or numerical claims' },
  { value: 'truncate_context', label: 'truncate_context (Truncation)', desc: 'Drops downstream claims prematurely' },
  { value: 'semantic_drift', label: 'semantic_drift (Semantic Drift)', desc: 'Substitutes off-topic text into claim' },
];

const FAULT_LOCATIONS = [
  { value: 'evidence->validator', label: 'Evidence -> Validator (Default)', desc: 'Evidence Agent to Sequential Validator' },
  { value: 'planner->evidence', label: 'Planner -> Evidence', desc: 'Planner Agent to Evidence Agent' },
  { value: 'critical->validator', label: 'Critical -> Validator', desc: 'Critical Agent to Sequential Validator' },
];

const SEVERITY_OPTIONS = [
  { value: 'low', label: 'Low', desc: 'Subtle perturbation' },
  { value: 'medium', label: 'Medium', desc: 'Moderate perturbation' },
  { value: 'high', label: 'High', desc: 'Severe corruption' },
];

const CONDITIONS = [
  { value: 'C_proposed', label: 'C_proposed (Sequential + Peer Check + Guarded Recovery)', desc: 'Full dual-signal proposed architecture' },
  { value: 'B_sequential_only', label: 'B_sequential_only (Sequential Validator Only)', desc: 'Sequential validator active; peer consistency disabled' },
  { value: 'D_peer_only', label: 'D_peer_only (Peer Consistency Only)', desc: 'Peer consistency check active; sequential validator disabled' },
  { value: 'A_baseline', label: 'A_baseline (Unprotected Baseline)', desc: 'Raw baseline execution; no validator or safety guard' },
];

interface ExperimentInputFormProps {
  config: ExperimentConfig;
  onChangeConfig: (updates: Partial<ExperimentConfig>) => void;
  onRun: () => void;
  isRunning: boolean;
  elapsedSeconds: number;
  availableModels?: string[];
  isGeminiConfigured?: boolean;
  geminiConfig?: GeminiConfig | null;
  onOpenGeminiModal?: () => void;
}

export function ExperimentInputForm({
  config,
  onChangeConfig,
  onRun,
  isRunning,
  elapsedSeconds,
  availableModels = ['gemini-3.1-flash-lite', 'gemini-3.5-flash', 'gemini-3.8-flash'],
  isGeminiConfigured = true,
  geminiConfig,
  onOpenGeminiModal,
}: ExperimentInputFormProps) {
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [isQuickTesting, setIsQuickTesting] = useState(false);
  const [quickTestStatus, setQuickTestStatus] = useState<{ success: boolean; latency: number } | null>(null);

  const handleQuickTest = async () => {
    setIsQuickTesting(true);
    setQuickTestStatus(null);
    try {
      const res = await api.testGeminiConnection(config.model || 'gemini-3.1-flash-lite');
      setQuickTestStatus({ success: res.success, latency: res.latency_ms });
      setTimeout(() => setQuickTestStatus(null), 6000);
    } catch {
      setQuickTestStatus({ success: false, latency: 0 });
      setTimeout(() => setQuickTestStatus(null), 6000);
    } finally {
      setIsQuickTesting(false);
    }
  };

  return (
    <section className="obs-panel border-gray-800 bg-[#0d1424]">
      <div className="obs-panel-header flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="font-bold text-white text-sm">SECTION 1 — EXPERIMENT INPUT</span>
          <span className="text-xs text-gray-400 font-mono">(Configure &amp; Execute Experiment)</span>
        </div>
        <div className="text-xs text-gray-400 font-mono">
          {config.provider === 'gemini' ? (
            <span className="text-emerald-400 flex items-center gap-1">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 inline-block"></span>
              Gemini Cloud Connected
            </span>
          ) : (
            <span className="text-cyan-400">Mock Mode Active</span>
          )}
        </div>
      </div>

      <div className="p-4 space-y-4">
        {/* Gemini Integration Banner */}
        <div className="rounded border border-blue-900/50 bg-gradient-to-r from-blue-950/30 via-indigo-950/20 to-[#070b14] p-3 text-xs font-mono">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 mb-2 border-b border-gray-800/80">
            <div className="flex items-center gap-2 flex-wrap">
              <div className="w-5 h-5 rounded bg-blue-600/30 border border-blue-500/50 flex items-center justify-center">
                <Sparkles className="w-3 h-3 text-blue-400" />
              </div>
              <span className="font-bold text-gray-200">GOOGLE GEMINI CLOUD INTEGRATION</span>
              <span className="px-1.5 py-0.5 rounded text-[10px] bg-emerald-950/80 border border-emerald-700 text-emerald-300">
                ACTIVE &amp; READY
              </span>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleQuickTest}
                disabled={isQuickTesting}
                title="Send test round-trip ping to Gemini API"
                className="px-2.5 py-1 rounded bg-gray-800 hover:bg-gray-700 text-blue-400 border border-gray-700 text-[11px] flex items-center gap-1.5 transition disabled:opacity-50"
              >
                {isQuickTesting ? (
                  <RefreshCw className="w-3 h-3 animate-spin text-blue-400" />
                ) : (
                  <Send className="w-3 h-3" />
                )}
                <span>
                  {isQuickTesting
                    ? 'Pinging...'
                    : quickTestStatus
                    ? `${quickTestStatus.latency}ms • ${quickTestStatus.success ? 'VERIFIED' : 'FAILED'}`
                    : 'Test Ping'}
                </span>
              </button>

              {onOpenGeminiModal && (
                <button
                  type="button"
                  onClick={onOpenGeminiModal}
                  title="Configure Gemini API Key & Project"
                  className="px-2.5 py-1 rounded bg-blue-950 hover:bg-blue-900 text-blue-300 border border-blue-700 text-[11px] flex items-center gap-1.5 transition"
                >
                  <Settings2 className="w-3 h-3" />
                  <span>Configure</span>
                </button>
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
            <div>
              <span className="text-gray-500 block text-[10px]">PROJECT NAME</span>
              <span
                className="text-gray-300 font-mono truncate block font-medium"
                title={geminiConfig?.project_name || 'projects/721679594827'}
              >
                {geminiConfig?.project_name || 'projects/721679594827'}
              </span>
            </div>
            <div>
              <span className="text-gray-500 block text-[10px]">PROJECT NUMBER</span>
              <span className="text-cyan-300 font-mono font-bold">
                {geminiConfig?.project_number || '721679594827'}
              </span>
            </div>
            <div>
              <span className="text-gray-500 block text-[10px]">API KEY NAME</span>
              <span className="text-gray-300 font-mono">
                {geminiConfig?.name || 'Gemini API Key'}
              </span>
            </div>
            <div>
              <span className="text-gray-500 block text-[10px]">API KEY (MASKED)</span>
              <span className="text-emerald-400 font-mono">
          {geminiConfig?.api_key_masked || 'AIza...xxxx'}
              </span>
            </div>
          </div>
        </div>
        {/* Research Question */}
        <div>
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 mb-1.5">
            <label className="text-xs font-semibold text-gray-300 uppercase tracking-wider flex items-center gap-1">
              <span>Research Question / Scientific Claim</span>
              <span className="text-rose-400">*</span>
            </label>
            <div className="flex items-center gap-1.5 text-xs text-gray-400 overflow-x-auto">
              <span className="text-[11px] text-gray-500">Quick Samples:</span>
              {SAMPLE_QUESTIONS.map((s) => (
                <button
                  key={s.label}
                  type="button"
                  onClick={() => onChangeConfig({ question: s.claim })}
                  className="px-2 py-0.5 rounded bg-gray-800 hover:bg-gray-700 text-blue-400 hover:text-blue-300 border border-gray-700 text-[11px] whitespace-nowrap transition-colors"
                >
                  {s.label}
                </button>
              ))}
            </div>
          </div>
          <textarea
            rows={3}
            value={config.question}
            onChange={(e) => onChangeConfig({ question: e.target.value })}
            placeholder="Enter any scientific question or research claim to evaluate through multi-agent handoff..."
            disabled={isRunning}
            className="w-full bg-[#070b14] border border-gray-700 rounded p-2.5 text-sm text-gray-200 placeholder-gray-500 focus:outline-none focus:border-blue-500 font-mono leading-relaxed"
          />
        </div>

        {/* Experiment Parameters Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-3 text-xs font-mono">
          {/* 1. Condition */}
          <div>
            <label className="block text-gray-400 font-semibold mb-1">CONDITION</label>
            <select
              value={config.condition}
              onChange={(e) => onChangeConfig({ condition: e.target.value })}
              disabled={isRunning}
              className="w-full bg-[#070b14] border border-gray-700 rounded p-2 text-gray-200 focus:outline-none focus:border-blue-500"
            >
              {CONDITIONS.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
            <span className="text-[10px] text-gray-500 block mt-1 truncate">
              {CONDITIONS.find((c) => c.value === config.condition)?.desc}
            </span>
          </div>

          {/* 2. Fault Injection */}
          <div>
            <label className="block text-gray-400 font-semibold mb-1 flex items-center gap-1">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
              <span>FAULT INJECTION</span>
            </label>
            <select
              value={config.fault_type || 'none'}
              onChange={(e) => onChangeConfig({ fault_type: e.target.value === 'none' ? null : e.target.value })}
              disabled={isRunning}
              className="w-full bg-[#070b14] border border-gray-700 rounded p-2 text-gray-200 focus:outline-none focus:border-blue-500"
            >
              {FAULT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
            <span className="text-[10px] text-gray-500 block mt-1 truncate">
              {FAULT_OPTIONS.find((f) => f.value === (config.fault_type || 'none'))?.desc}
            </span>
          </div>

          {/* 3. Agent-to-Agent Handoff Location (ALWAYS ENABLED) */}
          <div>
            <label className="block text-gray-400 font-semibold mb-1 flex items-center gap-1">
              <ArrowRight className="w-3.5 h-3.5 text-cyan-400" />
              <span>AGENT-TO-AGENT HANDOFF</span>
            </label>
            <select
              value={config.fault_location}
              onChange={(e) => onChangeConfig({ fault_location: e.target.value })}
              disabled={isRunning}
              className="w-full bg-[#070b14] border border-gray-700 rounded p-2 text-gray-200 focus:outline-none focus:border-blue-500 font-mono"
            >
              {FAULT_LOCATIONS.map((loc) => (
                <option key={loc.value} value={loc.value}>
                  {loc.label}
                </option>
              ))}
            </select>
            <span className="text-[10px] text-gray-500 block mt-1 truncate">
              {FAULT_LOCATIONS.find((l) => l.value === config.fault_location)?.desc || 'Target transmission boundary'}
            </span>
          </div>

          {/* 4. Fault Severity (ALWAYS ENABLED) */}
          <div>
            <label className="block text-gray-400 font-semibold mb-1 flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5 text-purple-400" />
              <span>SEVERITY</span>
            </label>
            <select
              value={config.severity}
              onChange={(e) => onChangeConfig({ severity: e.target.value })}
              disabled={isRunning}
              className="w-full bg-[#070b14] border border-gray-700 rounded p-2 text-gray-200 focus:outline-none focus:border-blue-500 font-mono"
            >
              {SEVERITY_OPTIONS.map((sev) => (
                <option key={sev.value} value={sev.value}>
                  {sev.label} ({sev.desc})
                </option>
              ))}
            </select>
            <span className="text-[10px] text-gray-500 block mt-1 truncate">
              Perturbation intensity level
            </span>
          </div>

          {/* 5. Provider & Model */}
          <div>
            <label className="block text-gray-400 font-semibold mb-1">PROVIDER &amp; MODEL</label>
            <div className="grid grid-cols-2 gap-1.5">
              <select
                value={config.provider}
                onChange={(e) => {
                  const prov = e.target.value;
                  onChangeConfig({
                    provider: prov,
                    model: prov === 'gemini' ? (config.model || 'gemini-3.1-flash-lite') : 'MockLLMClient',
                  });
                }}
                disabled={isRunning}
                className="w-full bg-[#070b14] border border-gray-700 rounded p-2 text-gray-200 focus:outline-none focus:border-blue-500"
              >
                <option value="gemini">Gemini</option>
                <option value="mock">Mock</option>
              </select>

              <select
                value={config.provider === 'mock' ? 'MockLLMClient' : (config.model || 'gemini-3.1-flash-lite')}
                onChange={(e) => onChangeConfig({ model: e.target.value })}
                disabled={isRunning || config.provider === 'mock'}
                className="w-full bg-[#070b14] border border-gray-700 rounded p-2 text-gray-200 focus:outline-none focus:border-blue-500"
              >
                {config.provider === 'mock' ? (
                  <option value="MockLLMClient">MockLLMClient</option>
                ) : (
                  availableModels.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))
                )}
              </select>
            </div>
            <span className="text-[10px] text-gray-500 block mt-1 truncate">
              {config.provider === 'gemini'
                ? 'Cloud multi-agent reasoning'
                : 'Deterministic offline execution'}
            </span>
          </div>
        </div>

        {/* Action Controls */}
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 pt-2 border-t border-gray-800">
          <button
            type="button"
            onClick={() => setShowAdvanced(!showAdvanced)}
            className="flex items-center gap-1.5 text-xs text-blue-400 hover:text-blue-300 font-mono transition-colors"
          >
            <Settings2 className="w-3.5 h-3.5" />
            <span>{showAdvanced ? 'Hide Verification Thresholds' : 'Adjust Verification Thresholds'}</span>
          </button>

          <button
            type="button"
            onClick={onRun}
            disabled={isRunning || !config.question.trim()}
            className={`px-6 py-2.5 rounded font-mono font-bold text-xs uppercase tracking-wider flex items-center justify-center gap-2 transition shadow-md ${
              isRunning
                ? 'bg-blue-900/60 text-blue-300 border border-blue-700 cursor-not-allowed animate-pulse'
                : 'bg-blue-600 hover:bg-blue-500 text-white shadow-blue-900/40 hover:shadow-lg'
            }`}
          >
            <Play className={`w-4 h-4 ${isRunning ? 'animate-spin' : ''}`} />
            <span>
              {isRunning
                ? `RUNNING EXPERIMENT (${elapsedSeconds.toFixed(1)}s)...`
                : 'RUN RELIABILITY EXPERIMENT'}
            </span>
          </button>
        </div>

        {/* Advanced Thresholds Panel (Optional drawer) */}
        {showAdvanced && (
          <div className="p-3 rounded bg-[#070b14] border border-gray-800 grid grid-cols-2 md:grid-cols-4 gap-3 text-xs font-mono">
            <div>
              <label className="block text-gray-400 text-[11px] mb-1">
                Peer Disagreement Threshold (&tau; = {config.disagreement_threshold})
              </label>
              <input
                type="number"
                step="0.05"
                min="0.1"
                max="1.0"
                value={config.disagreement_threshold}
                onChange={(e) => onChangeConfig({ disagreement_threshold: parseFloat(e.target.value) || 0.7 })}
                className="w-full bg-[#0e1524] border border-gray-700 rounded p-1.5 text-gray-200"
              />
            </div>
            <div>
              <label className="block text-gray-400 text-[11px] mb-1">
                Semantic Drift Threshold (&tau; = {config.semantic_threshold})
              </label>
              <input
                type="number"
                step="0.05"
                min="0.05"
                max="0.9"
                value={config.semantic_threshold}
                onChange={(e) => onChangeConfig({ semantic_threshold: parseFloat(e.target.value) || 0.25 })}
                className="w-full bg-[#0e1524] border border-gray-700 rounded p-1.5 text-gray-200"
              />
            </div>
            <div>
              <label className="block text-gray-400 text-[11px] mb-1">
                Citation Grounding Threshold (&tau; = {config.grounding_threshold})
              </label>
              <input
                type="number"
                step="0.02"
                min="0.05"
                max="0.8"
                value={config.grounding_threshold}
                onChange={(e) => onChangeConfig({ grounding_threshold: parseFloat(e.target.value) || 0.18 })}
                className="w-full bg-[#0e1524] border border-gray-700 rounded p-1.5 text-gray-200"
              />
            </div>
            <div>
              <label className="block text-gray-400 text-[11px] mb-1">
                SciFact Top-K Passages ({config.top_k})
              </label>
              <input
                type="number"
                min="1"
                max="10"
                value={config.top_k}
                onChange={(e) => onChangeConfig({ top_k: parseInt(e.target.value, 10) || 5 })}
                className="w-full bg-[#0e1524] border border-gray-700 rounded p-1.5 text-gray-200"
              />
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
export default ExperimentInputForm;
