export type PipelineStageId =
  | 'input'
  | 'planner'
  | 'retrieval'
  | 'evidence'
  | 'critical'
  | 'fault'
  | 'validation'
  | 'peer'
  | 'guard'
  | 'recovery'
  | 'revalidation'
  | 'synthesis';

export type StageStatus = 'idle' | 'running' | 'completed' | 'flagged' | 'recovered' | 'abstained' | 'failed';

export interface StageNode {
  id: PipelineStageId;
  name: string;
  role: string;
  agent: string;
  status: StageStatus;
  detail?: string;
  data?: any;
}

export interface LiveEvent {
  id?: string;
  timestamp: string;
  stage: string;
  agent: string;
  event: string;
  status: string;
  message: string;
  data?: any;
}

export interface ExperimentConfig {
  question: string;
  condition: string;
  fault_type: string | null;
  fault_location: string;
  severity: string;
  provider: string;
  model: string;
  top_k: number;
  seed: number;
  use_nli: boolean;
  disagreement_threshold: number;
  semantic_threshold: number;
  grounding_threshold: number;
}

export interface GeminiConfig {
  status: 'ready' | 'not_configured';
  available: boolean;
  name: string;
  project_name: string;
  project_number: string;
  api_key_masked: string | null;
  model: string;
  models: string[];
}

export interface GeminiTestResult {
  success: boolean;
  latency_ms: number;
  model: string;
  project_name?: string;
  project_number?: string;
  message?: string;
  raw_response?: string;
  error?: string;
}
