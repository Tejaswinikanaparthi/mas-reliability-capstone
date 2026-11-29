import React, { useState, useEffect, useRef, useMemo } from 'react';
import { api, SystemHealth, PipelineRunResponse } from './api/client';
import { Header } from './components/Header';
import { ExperimentInputForm } from './components/ExperimentInputForm';
import { LivePipelineMap } from './components/LivePipelineMap';
import { StageInspector } from './components/StageInspector';
import { HandoffInspector } from './components/HandoffInspector';
import { PeerConsistencyPanel } from './components/PeerConsistencyPanel';
import { SafetyGuardPanel } from './components/SafetyGuardPanel';
import { RecoveryPanel } from './components/RecoveryPanel';
import { RuntimeMonitor } from './components/RuntimeMonitor';
import { FinalResultPanel } from './components/FinalResultPanel';
import { GeminiConfigModal } from './components/GeminiConfigModal';
import { PipelineStageId, StageNode, LiveEvent, ExperimentConfig, GeminiConfig } from './types';
import {
  CanonicalRunState,
  createInitialCanonicalState,
  normalizeRunResult,
  applyWebSocketEvent,
  canonicalToStageNodes,
  verifyRunConsistency,
} from './state/canonicalState';
import { AlertCircle } from 'lucide-react';

const INITIAL_STAGES: Record<PipelineStageId, StageNode> = {
  input: { id: 'input', name: 'Research Question', role: 'Research Query', agent: 'User', status: 'idle' },
  planner: { id: 'planner', name: 'Planner Agent', role: 'Task Decomposition', agent: 'PlannerAgent', status: 'idle' },
  retrieval: { id: 'retrieval', name: 'SciFact Retriever', role: 'Dense Search', agent: 'Retriever', status: 'idle' },
  evidence: { id: 'evidence', name: 'Evidence Agent', role: 'Literature Grounding', agent: 'EvidenceAgent', status: 'idle' },
  critical: { id: 'critical', name: 'Critical Agent', role: 'Counter-Evidence', agent: 'CriticalAgent', status: 'idle' },
  fault: { id: 'fault', name: 'Handoff Intercept', role: 'Fault Injection Point', agent: 'FaultInjector', status: 'idle' },
  validation: { id: 'validation', name: 'Sequential Validator', role: '8-Axis Audit', agent: 'SequentialValidator', status: 'idle' },
  peer: { id: 'peer', name: 'Peer Consistency', role: 'Cross-Agent NLI', agent: 'PeerChecker', status: 'idle' },
  guard: { id: 'guard', name: 'Safety Guard', role: 'Decision Arbitration', agent: 'SafetyGuard', status: 'idle' },
  recovery: { id: 'recovery', name: 'Autonomous Recovery', role: 'Self-Healing Loop', agent: 'RecoveryModule', status: 'idle' },
  revalidation: { id: 'revalidation', name: 'Re-validation', role: 'Cross-Signal Check', agent: 'SequentialValidator / PeerChecker', status: 'idle' },
  synthesis: { id: 'synthesis', name: 'Final Decision', role: 'Release / Abstain', agent: 'Planner / Judge', status: 'idle' },
};

export function App() {
  // System Health & WebSocket
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [wsStatus, setWsStatus] = useState<'connected' | 'reconnecting' | 'disconnected'>('disconnected');
  const wsRef = useRef<WebSocket | null>(null);

  // Available Models & Gemini Cloud State
  const [availableModels, setAvailableModels] = useState<string[]>([
    'gemini-3.1-flash-lite',
    'gemini-3.5-flash',
    'gemini-3.8-flash',
  ]);
  const [geminiConfig, setGeminiConfig] = useState<GeminiConfig | null>(null);
  const [isGeminiModalOpen, setIsGeminiModalOpen] = useState<boolean>(false);

  // Experiment Configuration
  const [config, setConfig] = useState<ExperimentConfig>({
    question: 'A deficiency of folate increases blood levels of homocysteine.',
    condition: 'C_proposed',
    fault_type: null,
    fault_location: 'evidence->validator',
    severity: 'medium',
    provider: 'gemini',
    model: 'gemini-3.1-flash-lite',
    top_k: 5,
    seed: 42,
    use_nli: false,
    disagreement_threshold: 0.70,
    semantic_threshold: 0.25,
    grounding_threshold: 0.18,
  });

  // Execution State
  const [isRunning, setIsRunning] = useState<boolean>(false);
  const [elapsedSeconds, setElapsedSeconds] = useState<number>(0);
  const timerRef = useRef<any>(null);

  // Canonical Run State (Single Source of Truth)
  const [canonicalState, setCanonicalState] = useState<CanonicalRunState>(() =>
    createInitialCanonicalState(config.question, config.disagreement_threshold)
  );
  const currentRunIdRef = useRef<string | null>(null);

  // Derived Pipeline Topology Nodes (Synchronized strictly with canonical state)
  const stages = useMemo(
    () => canonicalToStageNodes(canonicalState, config),
    [canonicalState, config]
  );
  const [selectedStageId, setSelectedStageId] = useState<PipelineStageId | null>(null);

  // Live Results & Telemetry
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [runResponse, setRunResponse] = useState<PipelineRunResponse | null>(null);
  const [events, setEvents] = useState<LiveEvent[]>([]);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // 1. Initial health and data loading on mount
  useEffect(() => {
    loadHealth();
    loadModels();
    loadGeminiConfig();
    connectWebSocket();

    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
      if (timerRef.current) {
        clearInterval(timerRef.current);
      }
    };
  }, []);

  const loadHealth = () => {
    api
      .getHealth()
      .then((h) => {
        setHealth(h);
        setErrorMessage(null);
      })
      .catch((err) => {
        console.warn('Backend currently unreachable:', err);
        setHealth(null);
      });
  };

  const loadGeminiConfig = () => {
    api
      .getGeminiConfig()
      .then((cfg) => {
        setGeminiConfig(cfg);
        if (cfg.models?.length) {
          setAvailableModels(cfg.models);
        }
        if (cfg.model && config.provider === 'gemini') {
          setConfig((prev) => ({ ...prev, model: cfg.model }));
        }
      })
      .catch((err) => {
        console.warn('Could not load Gemini config:', err);
      });
  };

  const loadModels = () => {
    api
      .getModels()
      .then((res) => {
        if (res.models && res.models.length > 0) {
          const geminiModels = res.models
            .filter((m) => m.provider === 'gemini')
            .map((m) => m.model_id);
          if (geminiModels.length > 0) {
            setAvailableModels(geminiModels);
          }
        }
      })
      .catch((err) => {
        console.warn('Could not fetch models:', err);
      });
  };

  // 2. WebSocket management
  const connectWebSocket = () => {
    try {
      setWsStatus('reconnecting');
      const ws = api.connectRunStream(
        (event, data) => handleWebSocketEvent(event, data),
        (err) => {
          console.warn('WebSocket error:', err);
          setWsStatus('disconnected');
        },
        () => {
          setWsStatus('disconnected');
          // Reconnect attempt after delay
          setTimeout(connectWebSocket, 5000);
        }
      );

      ws.onopen = () => {
        setWsStatus('connected');
      };

      wsRef.current = ws;
    } catch {
      setWsStatus('disconnected');
    }
  };

  // 3. Handle live streaming WebSocket events
  const handleWebSocketEvent = (event: string, data: any) => {
    const timestamp = new Date().toISOString();
    const incomingRunId = data?.run_id || data?.data?.run_id || null;

    // PART 11: Ignore events from an old run (stale state isolation)
    if (currentRunIdRef.current && incomingRunId && incomingRunId !== currentRunIdRef.current) {
      console.log(
        `[Observatory] Discarding stale event '${event}' from previous run ${incomingRunId} (active: ${currentRunIdRef.current})`
      );
      return;
    }

    if (incomingRunId && !currentRunIdRef.current) {
      currentRunIdRef.current = incomingRunId;
      setActiveRunId(incomingRunId);
    }

    // Add structured event to live stream
    setEvents((prev) => [
      ...prev,
      {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        timestamp,
        stage: data?.stage || event.replace(/_/g, ' '),
        agent: data?.agent || 'System',
        event,
        status: data?.status || 'INFO',
        message: data?.message || JSON.stringify(data),
        data: data?.data || data,
      },
    ]);

    // PART 10: Apply event to Canonical Run State (with inner data unpacking)
    setCanonicalState((prev) =>
      applyWebSocketEvent(prev, event, data, config.disagreement_threshold)
    );

    // PART 12: REST Reconciliation upon pipeline or run completion
    if (event === 'pipeline_completed' || event === 'run_completed') {
      stopExecution();
      const targetRunId = incomingRunId || currentRunIdRef.current || activeRunId;
      if (targetRunId) {
        api
          .getRun(targetRunId)
          .then((fullRun) => {
            // Guarantee we only reconcile for the active run
            if (currentRunIdRef.current === targetRunId || !currentRunIdRef.current) {
              setRunResponse(fullRun);
              const normalized = normalizeRunResult(fullRun, config.disagreement_threshold);
              setCanonicalState(normalized);
              verifyRunConsistency(normalized, fullRun);
            }
          })
          .catch((err) => {
            console.warn('[Observatory] REST reconciliation error:', err);
            const unwrapped = data?.data || data;
            if (unwrapped?.result) {
              setRunResponse(unwrapped.result);
              const normalized = normalizeRunResult(unwrapped.result, config.disagreement_threshold);
              setCanonicalState(normalized);
            }
          });
      }
    } else if (event === 'run_failed') {
      setErrorMessage(data?.message || data?.data?.message || 'Execution error');
      stopExecution();
    }
  };

  const startTimer = () => {
    setElapsedSeconds(0);
    const start = Date.now();
    timerRef.current = setInterval(() => {
      setElapsedSeconds((Date.now() - start) / 1000);
    }, 100);
  };

  const stopExecution = () => {
    setIsRunning(false);
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  };

  // 4. Primary Run Handler
  const handleRun = async () => {
    setIsRunning(true);
    setErrorMessage(null);
    setRunResponse(null);
    setEvents([]);
    setSelectedStageId(null);
    setActiveRunId(null);
    currentRunIdRef.current = null;

    // PART 13: Completely reset previous run state
    setCanonicalState(createInitialCanonicalState(config.question, config.disagreement_threshold));
    startTimer();

    const payload = {
      question: config.question,
      condition: config.condition,
      fault_type: config.fault_type === 'none' ? null : config.fault_type,
      fault_location: config.fault_location,
      severity: config.severity,
      provider: config.provider,
      model: config.model || undefined,
      top_k: config.top_k,
      seed: config.seed,
      use_nli: config.use_nli,
      disagreement_threshold: config.disagreement_threshold,
      semantic_threshold: config.semantic_threshold,
      grounding_threshold: config.grounding_threshold,
    };

    // Try WebSocket execution if connected
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      try {
        wsRef.current.send(JSON.stringify(payload));
        return;
      } catch (wsErr) {
        console.warn('WebSocket send failed, falling back to HTTP POST:', wsErr);
      }
    }

    // HTTP POST Fallback (Guaranteed execution even if WebSocket drops)
    try {
      const response = await api.runPipeline(payload);
      currentRunIdRef.current = response.run_id;
      setActiveRunId(response.run_id);
      setRunResponse(response);

      // PART 12: Reconcile and normalize authoritative REST response
      const normalized = normalizeRunResult(response, config.disagreement_threshold);
      setCanonicalState(normalized);
      verifyRunConsistency(normalized, response);

      // Fetch structured events for this run
      try {
        const evRes = await api.getRunEvents(response.run_id);
        if (evRes?.events && evRes.events.length > 0) {
          setEvents(evRes.events);
        }
      } catch {
        // Events will display nominal state
      }
    } catch (err: any) {
      setErrorMessage(err.message || 'Pipeline execution failed on backend.');
      setCanonicalState((prev) => ({
        ...prev,
        pipelineStatus: 'failed',
        final: { ...prev.final, status: 'failed' },
      }));
    } finally {
      stopExecution();
    }
  };

  return (
    <div className="min-h-screen bg-[#070b14] text-[#e2e8f0] flex flex-col font-sans pb-16">
      {/* HEADER: Clean Observatory Header */}
      <Header
        health={health}
        wsStatus={wsStatus}
        isRunning={isRunning}
        activeRunId={activeRunId}
        provider={config.provider}
        model={config.model}
        geminiConfig={geminiConfig}
        onRefreshHealth={loadHealth}
        onOpenGeminiModal={() => setIsGeminiModalOpen(true)}
      />

      <main className="max-w-7xl mx-auto w-full px-4 pt-4 space-y-4">
        {/* Error Alert Banner */}
        {errorMessage && (
          <div className="p-3 rounded bg-rose-950/80 border border-rose-800 text-rose-200 text-xs font-mono flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-rose-400 flex-shrink-0" />
              <span>{errorMessage}</span>
            </div>
            <button
              onClick={() => setErrorMessage(null)}
              className="text-rose-400 hover:text-white text-xs underline"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* SECTION 1 — EXPERIMENT INPUT */}
        <ExperimentInputForm
          config={config}
          onChangeConfig={(updates) => setConfig((prev) => ({ ...prev, ...updates }))}
          onRun={handleRun}
          isRunning={isRunning}
          elapsedSeconds={elapsedSeconds}
          availableModels={availableModels}
          isGeminiConfigured={health?.llm?.gemini === 'ready'}
          geminiConfig={geminiConfig}
          onOpenGeminiModal={() => setIsGeminiModalOpen(true)}
        />

        {/* SECTION 2 — LIVE PIPELINE */}
        <LivePipelineMap
          stages={stages}
          selectedStageId={selectedStageId}
          onSelectStage={(id) => setSelectedStageId(id === selectedStageId ? null : id)}
          guardDecision={canonicalState.guard.decision || runResponse?.run_result?.guard_decision}
          recovered={canonicalState.recovery.recovered ?? runResponse?.run_result?.recovered}
          abstained={canonicalState.recovery.abstained ?? runResponse?.run_result?.abstained}
        />

        {/* OPTIONAL COMPACT STAGE INSPECTOR (Opens on stage click) */}
        {selectedStageId && (
          <StageInspector
            selectedStageId={selectedStageId}
            stageNode={stages[selectedStageId]}
            pipelineResponse={runResponse}
            canonicalState={canonicalState}
            onClose={() => setSelectedStageId(null)}
          />
        )}

        {/* SECTION 3 — HANDOFF RELIABILITY INSPECTOR */}
        <HandoffInspector
          evidenceOutput={runResponse?.components?.evidence}
          faultRecord={runResponse?.run_result?.fault}
          validationResult={runResponse?.components?.validation}
          faultLocation={config.fault_location}
          attribution={runResponse?.attribution}
          detectionLatency={runResponse?.detection_latency ?? runResponse?.run_result?.latency_seconds}
          detected={runResponse?.run_result?.detected}
          detectedBy={runResponse?.run_result?.detected_by}
        />

        {/* SECTION 4 & 5 — PEER CONSISTENCY & SAFETY GUARD (Side-by-Side Grid) */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {/* SECTION 4 — PEER CONSISTENCY */}
          <PeerConsistencyPanel
            peerState={canonicalState.peer}
            peerResult={
              runResponse?.components?.peer ||
              runResponse?.peer_check ||
              runResponse?.peer_consistency
            }
            threshold={canonicalState.peer.threshold ?? config.disagreement_threshold}
            fromAgent={canonicalState.peer.fromAgent}
            toAgent={canonicalState.peer.toAgent}
            isRunning={canonicalState.peer.status === 'running'}
          />

          {/* SECTION 5 — SAFETY GUARD */}
          <SafetyGuardPanel
            guardResult={
              runResponse?.components?.guard || {
                decision: canonicalState.guard.decision || runResponse?.run_result?.guard_decision,
                triggered_by: canonicalState.guard.triggeredBy,
                explanation: canonicalState.guard.explanation || runResponse?.run_result?.validation_reason,
              }
            }
          />
        </div>

        {/* SECTION 6 — AUTONOMOUS RECOVERY */}
        <RecoveryPanel
          recoveryEvents={
            canonicalState.recovery.recoveryEvents.length > 0
              ? canonicalState.recovery.recoveryEvents
              : runResponse?.components?.recovery || []
          }
          recovered={canonicalState.recovery.recovered ?? runResponse?.run_result?.recovered ?? false}
          verified={canonicalState.recovery.verified ?? runResponse?.run_result?.verified ?? false}
          abstained={canonicalState.recovery.abstained ?? runResponse?.run_result?.abstained ?? false}
          guardDecision={canonicalState.guard.decision || runResponse?.run_result?.guard_decision || 'ALLOW'}
          recoveryStatus={canonicalState.recovery.status.toUpperCase()}
          finalStatus={canonicalState.final.status.toUpperCase()}
          revalidationReason={canonicalState.revalidation.reason || runResponse?.run_result?.revalidation_reason}
        />

        {/* SECTION 7 — RUNTIME EVENT STREAM */}
        <RuntimeMonitor
          events={events}
          activeRunId={activeRunId}
          onClearEvents={() => setEvents([])}
        />

        {/* SECTION 8 — FINAL RELIABILITY RESULT */}
        <FinalResultPanel
          question={canonicalState.question || runResponse?.question || config.question}
          report={
            runResponse?.report ||
            runResponse?.components?.synthesis || {
              summary: canonicalState.final.summary,
              supporting_claims: canonicalState.final.claims,
            }
          }
          guardDecision={canonicalState.guard.decision || runResponse?.run_result?.guard_decision || 'ALLOW'}
          abstained={
            canonicalState.recovery.abstained ||
            canonicalState.guard.decision === 'ABSTAIN' ||
            runResponse?.run_result?.abstained ||
            false
          }
          runId={canonicalState.runId || runResponse?.run_id || activeRunId || 'PENDING'}
          judge={runResponse?.judge}
          faithfulness={runResponse?.faithfulness}
          runResponse={runResponse}
          config={config}
        />
      </main>

      {/* GEMINI CONFIGURATION MODAL */}
      <GeminiConfigModal
        isOpen={isGeminiModalOpen}
        onClose={() => setIsGeminiModalOpen(false)}
        config={geminiConfig}
        onConfigUpdated={(updated) => {
          setGeminiConfig(updated);
          if (updated.models?.length) setAvailableModels(updated.models);
          if (updated.model) setConfig((prev) => ({ ...prev, model: updated.model }));
          loadHealth();
        }}
      />
    </div>
  );
}
export default App;
