import React, { useState, useEffect } from 'react';
import { X, Key, ShieldCheck, Cpu, CheckCircle2, AlertCircle, RefreshCw, Send, Sparkles } from 'lucide-react';
import { GeminiConfig, GeminiTestResult } from '../types';
import { api } from '../api/client';

interface GeminiConfigModalProps {
  isOpen: boolean;
  onClose: () => void;
  config: GeminiConfig | null;
  onConfigUpdated: (updated: GeminiConfig) => void;
}

export function GeminiConfigModal({
  isOpen,
  onClose,
  config,
  onConfigUpdated,
}: GeminiConfigModalProps) {
  const [apiKey, setApiKey] = useState('');
  const [projectName, setProjectName] = useState(config?.project_name || 'projects/721679594827');
  const [projectNumber, setProjectNumber] = useState(config?.project_number || '721679594827');
  const [model, setModel] = useState(config?.model || 'gemini-3.1-flash-lite');
  const [showKey, setShowKey] = useState(false);

  const [isTesting, setIsTesting] = useState(false);
  const [testResult, setTestResult] = useState<GeminiTestResult | null>(null);

  const [isSaving, setIsSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (config) {
      setProjectName(config.project_name || 'projects/721679594827');
      setProjectNumber(config.project_number || '721679594827');
      setModel(config.model || 'gemini-3.1-flash-lite');
      if (config.api_key_masked) {
        setApiKey(config.api_key_masked);
      }
    }
  }, [config]);

  if (!isOpen) return null;

  const handleTest = async () => {
    setIsTesting(true);
    setTestResult(null);
    setErrorMsg(null);
    try {
      const res = await api.testGeminiConnection(model);
      setTestResult(res);
      if (!res.success) {
        setErrorMsg(res.error || 'Connection verification failed');
      }
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to ping Gemini endpoint');
      setTestResult({
        success: false,
        latency_ms: 0,
        model,
        error: err.message,
      });
    } finally {
      setIsTesting(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    setErrorMsg(null);
    setSaveSuccess(false);

    try {
      const payload: any = {
        project_name: projectName.trim(),
        project_number: projectNumber.trim(),
        model,
      };
      if (apiKey && !apiKey.includes('...')) {
        payload.api_key = apiKey.trim();
      }

      const updated = await api.saveGeminiConfig(payload);
      onConfigUpdated(updated);
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to update Gemini settings');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm animate-fade-in">
      <div className="bg-[#0b1222] border border-gray-700 rounded-lg max-w-lg w-full shadow-2xl overflow-hidden font-sans">
        {/* Header */}
        <div className="bg-[#0f172a] border-b border-gray-800 px-5 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-blue-600 via-indigo-500 to-purple-500 flex items-center justify-center shadow-md">
              <Sparkles className="w-4 h-4 text-white" />
            </div>
            <div>
              <h3 className="font-mono font-bold text-white text-sm tracking-wide">
                GOOGLE GEMINI CONFIGURATION
              </h3>
              <p className="text-[11px] text-gray-400">
                Live Cloud LLM Integration &amp; Real Multi-Agent Orchestration
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-white p-1 rounded hover:bg-gray-800 transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <form onSubmit={handleSave} className="p-5 space-y-4">
          {/* Status Badge */}
          <div className="flex items-center justify-between p-3 rounded bg-[#070d19] border border-gray-800 text-xs font-mono">
            <div className="flex items-center gap-2">
              <span
                className={`w-2.5 h-2.5 rounded-full ${
                  config?.available ? 'bg-emerald-400 shadow-emerald-500/50 shadow-sm animate-pulse' : 'bg-rose-500'
                }`}
              />
              <span className="text-gray-300">
                Status:{' '}
                <strong className={config?.available ? 'text-emerald-400' : 'text-rose-400'}>
                  {config?.available ? 'CONNECTED & READY' : 'NOT CONFIGURED'}
                </strong>
              </span>
            </div>
            <span className="text-[11px] text-gray-500">
              Provider: <code className="text-blue-400">gemini</code>
            </span>
          </div>

          {/* Form Fields */}
          <div className="space-y-3 text-xs font-mono">
            {/* API Key */}
            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="text-gray-300 font-semibold flex items-center gap-1.5">
                  <Key className="w-3.5 h-3.5 text-blue-400" />
                  <span>GEMINI API KEY</span>
                </label>
                <button
                  type="button"
                  onClick={() => setShowKey(!showKey)}
                  className="text-[10px] text-gray-500 hover:text-gray-300"
                >
                  {showKey ? 'Hide' : 'Reveal'}
                </button>
              </div>
              <input
                type={showKey ? 'text' : 'password'}
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="AIza..."
                className="w-full bg-[#070b14] border border-gray-700 rounded p-2 text-gray-200 placeholder-gray-600 focus:outline-none focus:border-blue-500 text-xs"
              />
              <span className="text-[10px] text-gray-500 mt-0.5 block">
                Key Name: <strong className="text-gray-400">Gemini API Key</strong>
              </span>
            </div>

            {/* Project Name & Number */}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-gray-300 font-semibold mb-1">PROJECT NAME</label>
                <input
                  type="text"
                  value={projectName}
                  onChange={(e) => setProjectName(e.target.value)}
                  placeholder="projects/721679594827"
                  className="w-full bg-[#070b14] border border-gray-700 rounded p-2 text-gray-200 focus:outline-none focus:border-blue-500 text-xs"
                />
              </div>
              <div>
                <label className="block text-gray-300 font-semibold mb-1">PROJECT NUMBER</label>
                <input
                  type="text"
                  value={projectNumber}
                  onChange={(e) => setProjectNumber(e.target.value)}
                  placeholder="721679594827"
                  className="w-full bg-[#070b14] border border-gray-700 rounded p-2 text-gray-200 focus:outline-none focus:border-blue-500 text-xs"
                />
              </div>
            </div>

            {/* Target Model */}
            <div>
              <label className="block text-gray-300 font-semibold mb-1 flex items-center gap-1.5">
                <Cpu className="w-3.5 h-3.5 text-purple-400" />
                <span>DEFAULT MODEL</span>
              </label>
              <select
                value={model}
                onChange={(e) => setModel(e.target.value)}
                className="w-full bg-[#070b14] border border-gray-700 rounded p-2 text-gray-200 focus:outline-none focus:border-blue-500 text-xs"
              >
                <option value="gemini-3.1-flash-lite">gemini-3.1-flash-lite (Ultra Fast, Default)</option>
                <option value="gemini-3.5-flash">gemini-3.5-flash (Balanced Reasoning)</option>
                <option value="gemini-3.8-flash">gemini-3.8-flash (High Capability)</option>
              </select>
            </div>
          </div>

          {/* Live Test Feedback Box */}
          {testResult && (
            <div
              className={`p-3 rounded border text-xs font-mono space-y-1 ${
                testResult.success
                  ? 'bg-emerald-950/40 border-emerald-800 text-emerald-300'
                  : 'bg-rose-950/40 border-rose-800 text-rose-300'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 font-bold">
                  {testResult.success ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  ) : (
                    <AlertCircle className="w-4 h-4 text-rose-400" />
                  )}
                  {testResult.success ? 'VERIFICATION SUCCESSFUL' : 'VERIFICATION FAILED'}
                </span>
                <span className="text-[11px] px-1.5 py-0.5 rounded bg-black/40 border border-current">
                  {testResult.latency_ms} ms
                </span>
              </div>
              <p className="text-[11px] leading-relaxed opacity-90">
                {testResult.message || testResult.error}
              </p>
              {testResult.raw_response && (
                <div className="text-[10px] text-gray-400 bg-black/50 p-1.5 rounded mt-1 overflow-x-auto truncate">
                  Response: {testResult.raw_response}
                </div>
              )}
            </div>
          )}

          {errorMsg && !testResult && (
            <div className="p-2.5 rounded bg-rose-950/40 border border-rose-800 text-rose-300 text-xs font-mono flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-rose-400 flex-shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          {saveSuccess && (
            <div className="p-2.5 rounded bg-emerald-950/40 border border-emerald-800 text-emerald-300 text-xs font-mono flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
              <span>Gemini configuration saved and loaded into backend!</span>
            </div>
          )}

          {/* Action Buttons */}
          <div className="flex items-center justify-between pt-2 border-t border-gray-800">
            <button
              type="button"
              onClick={handleTest}
              disabled={isTesting || !config?.available}
              className="px-3 py-1.5 rounded bg-gray-800 hover:bg-gray-700 text-blue-400 border border-gray-700 font-mono text-xs font-semibold flex items-center gap-1.5 transition disabled:opacity-50"
            >
              {isTesting ? (
                <RefreshCw className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Send className="w-3.5 h-3.5" />
              )}
              <span>{isTesting ? 'Testing...' : 'Test Connection'}</span>
            </button>

            <div className="flex items-center gap-2 font-mono text-xs">
              <button
                type="button"
                onClick={onClose}
                className="px-3 py-1.5 rounded text-gray-400 hover:text-gray-200 transition"
              >
                Close
              </button>
              <button
                type="submit"
                disabled={isSaving}
                className="px-4 py-1.5 rounded bg-blue-600 hover:bg-blue-500 text-white font-semibold flex items-center gap-1.5 transition shadow"
              >
                <ShieldCheck className="w-3.5 h-3.5" />
                <span>{isSaving ? 'Saving...' : 'Save Settings'}</span>
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
export default GeminiConfigModal;
