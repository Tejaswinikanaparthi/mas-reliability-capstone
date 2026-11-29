/**
 * frontend/src/api/client.ts
 * Typed HTTP & WebSocket client for the MAS Reliability Observatory API.
 */

const getBaseUrls = () => {
  if (typeof window !== 'undefined' && window.location) {
    const host = window.location.host;
    const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const apiUrl = (import.meta as any).env?.VITE_API_URL || `${window.location.origin}/api`;
    const wsUrl = (import.meta as any).env?.VITE_WS_URL || `${wsProto}//${host}/api/ws/run`;
    return { apiUrl, wsUrl };
  }
  return {
    apiUrl: 'http://127.0.0.1:8000/api',
    wsUrl: 'ws://127.0.0.1:8000/api/ws/run',
  };
};

const { apiUrl: API_BASE, wsUrl: WS_BASE } = getBaseUrls();

import { GeminiConfig, GeminiTestResult } from '../types';

// ---------------------------------------------------------------------------
// Type Definitions
// ---------------------------------------------------------------------------

export interface SystemHealth {
  status: string;
  backend: string;
  pipeline: string;
  retrieval: {
    status: string;
    passages_indexed: number;
    embedding_dimension: number;
  };
  validator: string;
  peer_checker: string;
  guard: string;
  recovery: string;
  monitoring: string;
  attribution: string;
  judge: string;
  dataset: {
    status: string;
    questions_count: number;
    corpus_count: number;
  };
  llm: {
    mock: string;
    gemini: string;
    grok?: string;
  };
}

export interface LLMProvider {
  id: string;
  name: string;
  status: string;
  available: boolean;
  models: string[];
  default_model: string;
  description: string;
}

export interface RunResultRecord {
  run_id: string;
  condition: string;
  fault?: {
    fault_type: string;
    target: string;
    severity: string;
    timestamp: string;
    injected_at?: string;
    target_field?: string;
  } | null;
  detected: boolean;
  detected_by: string;
  guard_decision: string;
  recovered: boolean;
  verified: boolean;
  abstained: boolean;
  disagreement_score: number;
  validation_reason: string;
  model: string;
  seed?: number;
  latency_seconds: number;
  retrieved_passages?: string[];
  final_status?: string;
  recovery_status?: string;
  root_cause?: string;
  revalidation_reason?: string;
  revalidation_valid?: boolean;
}

export interface AttributionInfo {
  agent: string;
  handoff: string;
  confidence: number;
  signals: string[];
  explanation: string;
}

export interface JudgeDetailedResult {
  abstained: boolean;
  verdict: string;
  matches_gold: boolean | null;
  gold_label?: string | null;
  confidence: number | null;
  reasoning: string;
  rationale: string;
}

export interface TraceMessage {
  run_id?: string;
  timestamp: string;
  sender: string;
  receiver: string;
  round: number;
  content: Record<string, any>;
}

export interface PipelineRunResponse {
  run_id: string;
  status: string;
  final_status?: string;
  recovery_status?: string;
  root_cause?: string;
  question: string;
  condition: string;
  model: string;
  report: {
    summary: string | null;
    supporting_claims: Array<{ claim: string; supporting_reference?: string }>;
    abstained: boolean;
  };
  run_result: RunResultRecord;
  validation?: any;
  peer_check?: any;
  peer_consistency?: any;
  guard?: any;
  recovery?: any[];
  trace_messages?: TraceMessage[];
  trace_summary?: {
    run_id: string;
    message_count: number;
    start_time: string;
    end_time: string;
    duration_seconds: number;
    sequence: string[];
    guard_decision: string;
    validator_valid: boolean;
    peer_disagreement: number;
    recovered: boolean;
  };
  attribution?: AttributionInfo;
  detection_latency?: number | null;
  judge?: JudgeDetailedResult;
  faithfulness?: number | null;
  components?: {
    planner?: any;
    retrieval?: any;
    evidence?: any;
    critical?: any;
    handoff?: any;
    validation?: any;
    peer?: any;
    guard?: any;
    recovery?: any[];
    synthesis?: any;
  };
  propagation?: {
    fault_injected: boolean;
    injected_at: string | null;
    fault_type: string | null;
    severity: string;
    detected: boolean;
    detected_by: string;
    detected_at: string | null;
    stopped_by_guard: boolean;
    guard_decision: string;
    recovered: boolean;
    verified: boolean;
    abstained: boolean;
    reached_synthesis: boolean;
  };
  total_latency_seconds?: number;
  stages?: any;
  config?: any;
  trace?: TraceMessage[];
}

// ---------------------------------------------------------------------------
// HTTP Client Methods
// ---------------------------------------------------------------------------

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Bypass-Tunnel-Reminder': 'true',
    },
  });
  if (!res.ok) {
    const errorText = await res.text();
    throw new Error(`API Error [${res.status}]: ${errorText || res.statusText}`);
  }
  return res.json();
}

async function post<T>(path: string, body: any): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Bypass-Tunnel-Reminder': 'true',
    },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const errorText = await res.text();
    throw new Error(`API Error [${res.status}]: ${errorText || res.statusText}`);
  }
  return res.json();
}

export const api = {
  // System Health & Models
  getHealth: () => get<SystemHealth>('/health'),
  getModels: () => get<{ providers: LLMProvider[]; models: Array<{ model_id: string; provider: string; name: string }>; default_provider: string }>('/models'),

  // Google Gemini Configuration & Live Testing
  getGeminiConfig: () => get<GeminiConfig>('/gemini/config'),
  saveGeminiConfig: (data: { api_key?: string; project_name?: string; project_number?: string; model?: string }) =>
    post<GeminiConfig>('/gemini/config', data),
  testGeminiConnection: (model?: string) => post<GeminiTestResult>('/gemini/test', { model }),

  // Pipeline Runs
  listRuns: (params?: { limit?: number; offset?: number; condition?: string; fault_type?: string }) => {
    const query = new URLSearchParams();
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.offset) query.set('offset', String(params.offset));
    if (params?.condition) query.set('condition', params.condition);
    if (params?.fault_type) query.set('fault_type', params.fault_type);
    return get<{ runs: RunResultRecord[]; total: number; limit: number; offset: number }>(`/runs?${query.toString()}`);
  },
  getRun: (runId: string) => get<PipelineRunResponse>(`/runs/${runId}`),
  getRunEvents: (runId: string) => get<{ run_id: string; events: any[]; total: number }>(`/runs/${runId}/events`),
  runPipeline: (params: {
    question: string;
    condition?: string;
    fault_type?: string | null;
    fault_location?: string;
    severity?: string;
    provider?: string;
    model?: string;
    top_k?: number;
    seed?: number;
    use_nli?: boolean;
    disagreement_threshold?: number;
    semantic_threshold?: number;
    grounding_threshold?: number;
  }) => post<PipelineRunResponse>('/runs', params),
  runTestPipeline: () => post<PipelineRunResponse>('/runs/test', {}),

  // WebSocket for Streaming Execution
  connectRunStream: (
    onEvent: (event: string, data: any) => void,
    onError: (err: any) => void,
    onClose: () => void,
  ) => {
    const ws = new WebSocket(WS_BASE);
    ws.onmessage = (msg) => {
      try {
        const payload = jsonParseSafe(msg.data);
        if (payload?.event) {
          onEvent(payload.event, payload.data || payload);
        }
      } catch (e) {
        console.error('Failed to parse WS payload', e);
      }
    };
    ws.onerror = (e) => onError(e);
    ws.onclose = () => onClose();
    return ws;
  },
};

function jsonParseSafe(data: string) {
  try {
    return JSON.parse(data);
  } catch {
    return null;
  }
}
