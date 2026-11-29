/**
 * frontend/src/state/canonicalState.ts
 *
 * CANONICAL FRONTEND RUN STATE & AUTHORITATIVE NORMALIZER
 * Single source of truth for MAS Reliability Observatory runtime state.
 *
 * All stage representations, panels, and telemetry derive strictly from this state.
 */

import type { PipelineStageId, StageNode, ExperimentConfig } from '../types.ts';

export interface ValidationState {
  status: 'idle' | 'running' | 'pass' | 'fail';
  valid: boolean | null;
  failedChecks: string[];
  reason: string;
  checks?: Record<string, { passed?: boolean; valid?: boolean; reason?: string }>;
  claimResults?: any[];
}

export interface PeerState {
  status: 'idle' | 'running' | 'consistent' | 'flagged';
  disagreementScore: number | null;
  threshold: number;
  flaggedPairs: any[];
  debugInfo?: any[];
  fromAgent?: string;
  toAgent?: string;
  completed: boolean;
  classification?: string;
  explanation?: string;
}

/**
 * Safely and authoritatively extracts disagreement score from diverse backend shapes.
 * Handles 0.00 as a valid score, returning null only when genuinely absent.
 * NEVER coerces missing data to 0.00.
 */
export function extractDisagreementScore(payload: any): number | null {
  if (payload === null || payload === undefined) return null;

  if (typeof payload === 'number') {
    return isNaN(payload) ? null : payload;
  }

  const candidates = [
    payload.disagreement_score,
    payload.disagreementScore,
    payload.data?.disagreement_score,
    payload.data?.data?.disagreement_score,
    payload.metadata?.disagreement_score,
    payload.components?.peer?.disagreement_score,
    payload.peer_check?.disagreement_score,
    payload.peer_consistency?.disagreement_score,
    payload.peer?.disagreement_score,
    payload.run_result?.disagreement_score,
  ];

  for (const c of candidates) {
    if (c !== null && c !== undefined && c !== '') {
      const num = Number(c);
      if (!isNaN(num)) return num;
    }
  }

  // Regex string fallback on messages like "Peer check completed | Disagreement = 0.821"
  const messageCandidates = [
    payload.message,
    payload.data?.message,
    payload.detail,
    payload.data?.detail,
  ];
  for (const m of messageCandidates) {
    if (typeof m === 'string') {
      const match = m.match(/Disagreement\s*=\s*([0-9.]+)/i);
      if (match && match[1]) {
        const num = parseFloat(match[1]);
        if (!isNaN(num)) return num;
      }
    }
  }

  return null;
}

export interface GuardState {
  status: 'idle' | 'running' | 'decided';
  decision: 'ALLOW' | 'RECOVER' | 'ABSTAIN' | null;
  triggeredBy: string[];
  explanation: string;
}

export interface RecoveryState {
  status: 'idle' | 'running' | 'success' | 'failed' | 'not_required' | 'abstained';
  recovered: boolean | null;
  verified: boolean | null;
  abstained: boolean | null;
  attempts: number;
  recoveryEvents: any[];
}

export interface RevalidationState {
  status: 'idle' | 'running' | 'pass' | 'fail' | 'not_required';
  valid: boolean | null;
  reason: string;
}

export interface FinalState {
  status: 'idle' | 'running' | 'accepted' | 'accepted_after_recovery' | 'abstained' | 'failed';
  summary: string | null;
  claims: any[];
  citations: string[];
  rootCause: string | null;
}

export interface CanonicalRunState {
  runId: string | null;
  question: string;
  condition: string;
  pipelineStatus: 'idle' | 'running' | 'completed' | 'failed';
  retrievedPassages: string[];
  evidenceClaims: any[];
  criticalClaims: any[];
  faultInjected: boolean;
  faultType: string | null;
  faultSeverity: string | null;

  validation: ValidationState;
  peer: PeerState;
  guard: GuardState;
  recovery: RecoveryState;
  revalidation: RevalidationState;
  final: FinalState;

  // Raw authoritative result attached when available
  rawResult: any | null;
}

export function createInitialCanonicalState(
  question: string = '',
  initialThreshold: number = 0.70
): CanonicalRunState {
  return {
    runId: null,
    question,
    condition: 'C_proposed',
    pipelineStatus: 'idle',
    retrievedPassages: [],
    evidenceClaims: [],
    criticalClaims: [],
    faultInjected: false,
    faultType: null,
    faultSeverity: null,

    validation: {
      status: 'idle',
      valid: null,
      failedChecks: [],
      reason: '',
    },
    peer: {
      status: 'idle',
      disagreementScore: null,
      threshold: initialThreshold,
      flaggedPairs: [],
      debugInfo: [],
      fromAgent: 'Evidence Agent',
      toAgent: 'Critical Agent',
      completed: false,
    },
    guard: {
      status: 'idle',
      decision: null,
      triggeredBy: [],
      explanation: '',
    },
    recovery: {
      status: 'idle',
      recovered: null,
      verified: null,
      abstained: null,
      attempts: 0,
      recoveryEvents: [],
    },
    revalidation: {
      status: 'idle',
      valid: null,
      reason: '',
    },
    final: {
      status: 'idle',
      summary: null,
      claims: [],
      citations: [],
      rootCause: null,
    },
    rawResult: null,
  };
}

/**
 * Extracts inner data object from nested WebSocket / REST envelopes.
 */
function unwrapEnvelope(data: any): any {
  if (!data || typeof data !== 'object') return {};
  const innerData = data.data && typeof data.data === 'object' ? data.data : {};
  const innerMeta = data.metadata && typeof data.metadata === 'object' ? data.metadata : {};
  const innerOutput = data.output && typeof data.output === 'object' ? data.output : {};
  return { ...data, ...innerData, ...innerMeta, ...innerOutput };
}

/**
 * Normalizes any backend response (REST full response, REST run_result, or WebSocket result)
 * into the CanonicalRunState.
 */
export function normalizeRunResult(
  backendResult: any,
  defaultThreshold: number = 0.70
): CanonicalRunState {
  if (!backendResult || typeof backendResult !== 'object') {
    return createInitialCanonicalState();
  }

  const rr = backendResult.run_result || {};
  const comps = backendResult.components || {};
  const runId = backendResult.run_id || rr.run_id || null;
  const question = backendResult.question || rr.question || '';
  const condition = backendResult.condition || rr.condition || 'C_proposed';

  // 1. Retrieved passages & Claims
  const retrieval = comps.retrieval || backendResult.retrieval || {};
  const pids: string[] =
    rr.retrieved_passages ||
    retrieval.passage_ids ||
    (Array.isArray(backendResult.retrieved_passages) ? backendResult.retrieved_passages : []);

  const evData = comps.evidence || backendResult.evidence || {};
  const evidenceClaims = evData.claims || [];

  const crData = comps.critical || backendResult.critical || {};
  const criticalClaims = crData.claims || [];

  // Fault details
  const faultRecord = rr.fault || backendResult.fault || null;
  const faultInjected = Boolean(
    faultRecord && faultRecord.fault_type && faultRecord.fault_type !== 'none'
  );
  const faultType = faultRecord?.fault_type || null;
  const faultSeverity = faultRecord?.severity || null;

  // 2. Sequential Validation
  const valObj = comps.validation || backendResult.validation || rr.validation || null;
  let valValid: boolean | null = null;
  let valReason = '';
  let failedChecks: string[] = [];
  let checksObj: any = undefined;
  let claimResults: any[] = [];

  if (valObj) {
    valValid = typeof valObj.valid === 'boolean' ? valObj.valid : null;
    valReason = valObj.reason || '';
    failedChecks = Array.isArray(valObj.failed_checks) ? valObj.failed_checks : [];
    checksObj = valObj.checks;
    claimResults = Array.isArray(valObj.claim_results) ? valObj.claim_results : [];
  } else if (typeof rr.validation_reason === 'string') {
    valReason = rr.validation_reason;
    if (rr.detected && rr.detected_by === 'sequential') {
      valValid = false;
    } else if (!rr.detected) {
      valValid = true;
    }
  }

  let valStatus: 'idle' | 'running' | 'pass' | 'fail' = 'idle';
  if (valValid === true) {
    valStatus = 'pass';
  } else if (valValid === false) {
    valStatus = 'fail';
  }

  // 3. Peer Consistency
  const peerObj = comps.peer || backendResult.peer_check || backendResult.peer_consistency || null;
  const rawScore =
    extractDisagreementScore(peerObj) ??
    extractDisagreementScore(rr) ??
    extractDisagreementScore(backendResult);
  const disagreementScore: number | null =
    rawScore !== null && rawScore !== undefined ? Number(rawScore) : null;
  
  const threshold =
    typeof backendResult.threshold === 'number'
      ? backendResult.threshold
      : typeof rr.disagreement_threshold === 'number'
      ? rr.disagreement_threshold
      : typeof peerObj?.threshold === 'number'
      ? peerObj.threshold
      : defaultThreshold;

  const rawPairs =
    peerObj?.flagged_claim_pairs ??
    backendResult.flagged_claim_pairs ??
    rr.flagged_claim_pairs ??
    [];
  const flaggedPairs = Array.isArray(rawPairs) ? rawPairs : [];

  const rawDebug =
    peerObj?.debug_info ??
    backendResult.debug_info ??
    rr.debug_info ??
    [];
  const debugInfo = Array.isArray(rawDebug) ? rawDebug : [];

  let peerStatus: 'idle' | 'running' | 'consistent' | 'flagged' = 'idle';
  if (disagreementScore !== null) {
    peerStatus = disagreementScore > threshold ? 'flagged' : 'consistent';
  }

  // 4. Safety Guard
  const guardObj = comps.guard || backendResult.guard || null;
  const rawDecision =
    backendResult.guard_decision ||
    rr.guard_decision ||
    guardObj?.decision ||
    null;
  const decision: 'ALLOW' | 'RECOVER' | 'ABSTAIN' | null = rawDecision
    ? (String(rawDecision).toUpperCase() as 'ALLOW' | 'RECOVER' | 'ABSTAIN')
    : null;
  const triggeredBy = Array.isArray(guardObj?.triggered_by)
    ? guardObj.triggered_by
    : rr.detected_by && rr.detected_by !== 'none'
    ? [rr.detected_by]
    : [];
  const guardExplanation = guardObj?.explanation || rr.validation_reason || '';

  let guardStatus: 'idle' | 'running' | 'decided' = 'idle';
  if (decision !== null) {
    guardStatus = 'decided';
  }

  // 5. Autonomous Recovery
  const recovered = typeof rr.recovered === 'boolean' ? rr.recovered : null;
  const verified = typeof rr.verified === 'boolean' ? rr.verified : null;
  const abstained = typeof rr.abstained === 'boolean' ? rr.abstained : null;
  const rawRecoveryStatus = backendResult.recovery_status || rr.recovery_status || null;
  const recoveryEvents = comps.recovery || backendResult.recovery || [];

  let recoveryStatus: 'idle' | 'running' | 'success' | 'failed' | 'not_required' | 'abstained' = 'not_required';
  if (decision === 'ALLOW') {
    recoveryStatus = 'not_required';
  } else if (rawRecoveryStatus === 'SUCCESS' || (recovered === true && verified === true)) {
    recoveryStatus = 'success';
  } else if (abstained === true || rawRecoveryStatus === 'ABSTAINED') {
    recoveryStatus = 'abstained';
  } else if (rawRecoveryStatus === 'FAILED' || (recovered === false && verified === false)) {
    recoveryStatus = 'failed';
  } else if (decision === 'RECOVER') {
    recoveryStatus = 'running';
  }

  // 6. Re-validation
  let revalValid: boolean | null = null;
  let revalReason = rr.revalidation_reason || '';
  if (typeof rr.revalidation_valid === 'boolean') {
    revalValid = rr.revalidation_valid;
  }

  let revalStatus: 'idle' | 'running' | 'pass' | 'fail' | 'not_required' = 'not_required';
  if (decision === 'ALLOW') {
    revalStatus = 'not_required';
  } else if (revalValid === true || (recoveryStatus === 'success' && verified === true)) {
    revalStatus = 'pass';
    revalValid = true;
  } else if (revalValid === false) {
    revalStatus = 'fail';
  } else if (recoveryStatus === 'running') {
    revalStatus = 'running';
  } else if (recoveryStatus === 'failed') {
    revalStatus = 'fail';
  }

  // 7. Final Status
  const rawFinal = backendResult.final_status || rr.final_status || null;
  let finalStatus: 'idle' | 'running' | 'accepted' | 'accepted_after_recovery' | 'abstained' | 'failed' = 'accepted';

  if (rawFinal) {
    const norm = String(rawFinal).toLowerCase();
    if (norm.includes('recovery')) {
      finalStatus = 'accepted_after_recovery';
    } else if (norm.includes('abstain')) {
      finalStatus = 'abstained';
    } else if (norm.includes('fail')) {
      finalStatus = 'failed';
    } else if (norm.includes('accept')) {
      finalStatus = 'accepted';
    }
  } else {
    if (abstained === true || decision === 'ABSTAIN') {
      finalStatus = 'abstained';
    } else if (recoveryStatus === 'success') {
      finalStatus = 'accepted_after_recovery';
    } else {
      finalStatus = 'accepted';
    }
  }

  const report = backendResult.report || comps.synthesis || {};
  const summary = report.summary || backendResult.answer || null;
  const claims = backendResult.claims || report.supporting_claims || [];
  const citations = Array.isArray(backendResult.citations) ? backendResult.citations : [];
  const rootCause = backendResult.root_cause || rr.root_cause || null;

  return {
    runId,
    question,
    condition,
    pipelineStatus: 'completed',
    retrievedPassages: pids,
    evidenceClaims,
    criticalClaims,
    faultInjected,
    faultType,
    faultSeverity,

    validation: {
      status: valStatus,
      valid: valValid,
      failedChecks,
      reason: valReason,
      checks: checksObj,
      claimResults,
    },
    peer: {
      status: peerStatus,
      disagreementScore,
      threshold,
      flaggedPairs,
      debugInfo,
      fromAgent: peerObj?.from_agent || 'Evidence Agent',
      toAgent: peerObj?.to_agent || 'Critical Agent',
      classification:
        peerObj?.classification ||
        (disagreementScore !== null
          ? disagreementScore > threshold
            ? 'contradiction'
            : 'agreement'
          : undefined),
      explanation: peerObj?.explanation,
      completed: disagreementScore !== null,
    },
    guard: {
      status: guardStatus,
      decision,
      triggeredBy,
      explanation: guardExplanation,
    },
    recovery: {
      status: recoveryStatus,
      recovered,
      verified,
      abstained,
      attempts: typeof rr.recovery_attempts === 'number' ? rr.recovery_attempts : 0,
      recoveryEvents: Array.isArray(recoveryEvents) ? recoveryEvents : [],
    },
    revalidation: {
      status: revalStatus,
      valid: revalValid,
      reason: revalReason,
    },
    final: {
      status: finalStatus,
      summary,
      claims,
      citations,
      rootCause,
    },
    rawResult: backendResult,
  };
}

/**
 * Updates CanonicalRunState incrementally when a WebSocket runtime event arrives.
 */
export function applyWebSocketEvent(
  prevState: CanonicalRunState,
  event: string,
  eventData: any,
  threshold: number = 0.70
): CanonicalRunState {
  const unwrapped = unwrapEnvelope(eventData);
  const next: CanonicalRunState = {
    ...prevState,
    validation: { ...prevState.validation },
    peer: { ...prevState.peer },
    guard: { ...prevState.guard },
    recovery: { ...prevState.recovery },
    revalidation: { ...prevState.revalidation },
    final: { ...prevState.final },
  };

  if (unwrapped.run_id && !next.runId) {
    next.runId = unwrapped.run_id;
  }

  switch (event) {
    case 'pipeline_started':
    case 'run_started':
      next.pipelineStatus = 'running';
      if (unwrapped.question) next.question = unwrapped.question;
      if (unwrapped.condition) next.condition = unwrapped.condition;
      if (unwrapped.fault_type) {
        next.faultInjected = unwrapped.fault_type !== 'none';
        next.faultType = unwrapped.fault_type;
        next.faultSeverity = unwrapped.severity || 'medium';
      }
      break;

    case 'retrieval_completed':
      if (Array.isArray(unwrapped.passage_ids)) {
        next.retrievedPassages = unwrapped.passage_ids;
      }
      break;

    case 'evidence_completed':
      if (Array.isArray(unwrapped.claims)) {
        next.evidenceClaims = unwrapped.claims;
      }
      break;

    case 'critical_completed':
      if (Array.isArray(unwrapped.claims)) {
        next.criticalClaims = unwrapped.claims;
      }
      break;

    case 'fault_injected':
      next.faultInjected = true;
      next.faultType = unwrapped.fault_type || next.faultType;
      next.faultSeverity = unwrapped.severity || next.faultSeverity;
      break;

    case 'validation_started':
      next.validation.status = 'running';
      break;

    case 'validation_completed': {
      const valid = typeof unwrapped.valid === 'boolean' ? unwrapped.valid : (eventData.status === 'SUCCESS');
      next.validation.valid = valid;
      next.validation.status = valid ? 'pass' : 'fail';
      next.validation.reason = unwrapped.reason || '';
      next.validation.failedChecks = Array.isArray(unwrapped.failed_checks) ? unwrapped.failed_checks : [];
      next.validation.checks = unwrapped.checks;
      break;
    }

    case 'peer_check_started':
      next.peer.status = 'running';
      next.peer.completed = false;
      next.peer.threshold = threshold;
      if (unwrapped.from_agent) next.peer.fromAgent = unwrapped.from_agent;
      if (unwrapped.to_agent) next.peer.toAgent = unwrapped.to_agent;
      break;

    case 'peer_check_completed': {
      const score =
        extractDisagreementScore(eventData) ??
        extractDisagreementScore(unwrapped);
      next.peer.disagreementScore = score;
      next.peer.threshold = threshold;

      const rawPairs = unwrapped.flagged_claim_pairs ?? eventData.data?.flagged_claim_pairs ?? [];
      next.peer.flaggedPairs = Array.isArray(rawPairs) ? rawPairs : [];

      const rawDebug = unwrapped.debug_info ?? eventData.data?.debug_info ?? [];
      next.peer.debugInfo = Array.isArray(rawDebug) ? rawDebug : [];

      if (unwrapped.from_agent) next.peer.fromAgent = unwrapped.from_agent;
      if (unwrapped.to_agent) next.peer.toAgent = unwrapped.to_agent;

      if (score !== null) {
        next.peer.status = score > threshold ? 'flagged' : 'consistent';
      }
      next.peer.completed = true;
      break;
    }

    case 'guard_started':
      next.guard.status = 'running';
      break;

    case 'guard_decision': {
      const dec = unwrapped.decision || eventData.status;
      if (dec) {
        next.guard.decision = String(dec).toUpperCase() as 'ALLOW' | 'RECOVER' | 'ABSTAIN';
        next.guard.status = 'decided';
        next.guard.triggeredBy = Array.isArray(unwrapped.triggered_by) ? unwrapped.triggered_by : [];
        next.guard.explanation = unwrapped.explanation || '';

        if (next.guard.decision === 'RECOVER') {
          next.recovery.status = 'running';
          next.revalidation.status = 'running';
        } else if (next.guard.decision === 'ALLOW') {
          next.recovery.status = 'not_required';
          next.revalidation.status = 'not_required';
        }
      }
      break;
    }

    case 'recovery_started':
      next.recovery.status = 'running';
      next.revalidation.status = 'running';
      break;

    case 'revalidation_completed': {
      const revalOk = typeof unwrapped.valid === 'boolean' ? unwrapped.valid : (eventData.status === 'SUCCESS');
      next.revalidation.valid = revalOk;
      next.revalidation.status = revalOk ? 'pass' : 'fail';
      next.revalidation.reason = unwrapped.reason || '';
      break;
    }

    case 'recovery_completed': {
      const rec = Boolean(unwrapped.recovered);
      const ver = Boolean(unwrapped.verified);
      const abs = Boolean(unwrapped.abstained);
      next.recovery.recovered = rec;
      next.recovery.verified = ver;
      next.recovery.abstained = abs;

      if (rec && ver) {
        next.recovery.status = 'success';
        next.revalidation.status = 'pass';
        next.revalidation.valid = true;
      } else if (abs) {
        next.recovery.status = 'abstained';
      } else {
        next.recovery.status = 'failed';
        next.revalidation.status = 'fail';
      }
      break;
    }

    case 'synthesis_completed': {
      const abs = Boolean(unwrapped.abstained);
      if (abs) {
        next.final.status = 'abstained';
      } else if (next.recovery.status === 'success') {
        next.final.status = 'accepted_after_recovery';
      } else {
        next.final.status = 'accepted';
      }
      next.final.summary = unwrapped.summary || null;
      next.final.claims = unwrapped.supporting_claims || [];
      break;
    }

    case 'run_completed': {
      next.pipelineStatus = 'completed';
      const fullRes = unwrapped.result || eventData.result;
      if (fullRes && typeof fullRes === 'object') {
        return normalizeRunResult(fullRes, threshold);
      }
      break;
    }

    case 'run_failed':
      next.pipelineStatus = 'failed';
      next.final.status = 'failed';
      break;
  }

  return next;
}

/**
 * Transforms CanonicalRunState into 12 visual StageNode models for the LivePipelineMap.
 */
export function canonicalToStageNodes(
  state: CanonicalRunState,
  config: ExperimentConfig
): Record<PipelineStageId, StageNode> {
  const isRunning = state.pipelineStatus === 'running';

  // 1. Input
  const inputNode: StageNode = {
    id: 'input',
    name: 'Research Question',
    role: 'Query Input',
    agent: 'User',
    status: state.pipelineStatus === 'idle' ? 'idle' : 'completed',
    detail: state.pipelineStatus === 'idle' ? 'Awaiting Input' : 'Received',
  };

  // 2. Planner
  const plannerNode: StageNode = {
    id: 'planner',
    name: 'Planner Agent',
    role: 'Task Decomposition',
    agent: 'PlannerAgent',
    status: state.pipelineStatus === 'idle' ? 'idle' : 'completed',
    detail: state.pipelineStatus === 'idle' ? 'Idle' : 'Decomposed',
  };

  // 3. Retrieval
  const retrievalNode: StageNode = {
    id: 'retrieval',
    name: 'SciFact Retriever',
    role: 'Dense Search',
    agent: 'Retriever',
    status: state.pipelineStatus === 'idle' ? 'idle' : 'completed',
    detail: state.retrievedPassages.length > 0 ? `${state.retrievedPassages.length} passages` : '5 passages',
  };

  // 4. Evidence
  const evidenceNode: StageNode = {
    id: 'evidence',
    name: 'Evidence Agent',
    role: 'Literature Grounding',
    agent: 'EvidenceAgent',
    status: state.pipelineStatus === 'idle' ? 'idle' : 'completed',
    detail: state.evidenceClaims.length > 0 ? `${state.evidenceClaims.length} claims` : 'Claims produced',
  };

  // 5. Critical
  const criticalNode: StageNode = {
    id: 'critical',
    name: 'Critical Agent',
    role: 'Counter-Evidence',
    agent: 'CriticalAgent',
    status: state.pipelineStatus === 'idle' ? 'idle' : 'completed',
    detail: state.criticalClaims.length > 0 ? `${state.criticalClaims.length} counter-claims` : 'Counter-claims produced',
  };

  // 6. Fault Intercept
  const faultNode: StageNode = {
    id: 'fault',
    name: 'Handoff Intercept',
    role: 'Fault Injection Point',
    agent: 'FaultInjector',
    status:
      state.pipelineStatus === 'idle'
        ? 'idle'
        : state.faultInjected
        ? 'flagged'
        : 'completed',
    detail: state.faultInjected
      ? `${state.faultType || config.fault_type || 'Injected'}`
      : 'Pristine (Clean)',
  };

  // 7. Sequential Validator
  let valNodeStatus: StageNode['status'] = 'idle';
  let valDetail = '8-Axis Audit';
  if (state.validation.status === 'running') {
    valNodeStatus = 'running';
    valDetail = 'Auditing...';
  } else if (state.validation.status === 'pass') {
    valNodeStatus = 'completed';
    valDetail = 'PASS';
  } else if (state.validation.status === 'fail') {
    valNodeStatus = 'failed';
    valDetail = 'FAIL';
  }

  const validationNode: StageNode = {
    id: 'validation',
    name: 'Sequential Validator',
    role: '8-Axis Audit',
    agent: 'SequentialValidator',
    status: valNodeStatus,
    detail: valDetail,
  };

  // 8. Peer Consistency
  let peerNodeStatus: StageNode['status'] = 'idle';
  let peerDetail = 'Cross-Agent NLI';
  if (state.peer.status === 'running') {
    peerNodeStatus = 'running';
    peerDetail = 'Checking NLI...';
  } else if (state.peer.status === 'flagged') {
    peerNodeStatus = 'flagged';
    peerDetail = `Score: ${state.peer.disagreementScore !== null ? state.peer.disagreementScore.toFixed(3) : 'FLAGGED'}`;
  } else if (state.peer.status === 'consistent') {
    peerNodeStatus = 'completed';
    peerDetail = `Score: ${state.peer.disagreementScore !== null ? state.peer.disagreementScore.toFixed(3) : 'CONSISTENT'}`;
  }

  const peerNode: StageNode = {
    id: 'peer',
    name: 'Peer Consistency',
    role: 'Cross-Agent NLI',
    agent: 'PeerChecker',
    status: peerNodeStatus,
    detail: peerDetail,
  };

  // 9. Safety Guard
  let guardNodeStatus: StageNode['status'] = 'idle';
  let guardDetail = 'Arbitration';
  if (state.guard.status === 'running') {
    guardNodeStatus = 'running';
    guardDetail = 'Deciding...';
  } else if (state.guard.decision === 'ALLOW') {
    guardNodeStatus = 'completed';
    guardDetail = 'ALLOW';
  } else if (state.guard.decision === 'RECOVER') {
    guardNodeStatus = 'flagged';
    guardDetail = 'RECOVER';
  } else if (state.guard.decision === 'ABSTAIN') {
    guardNodeStatus = 'abstained';
    guardDetail = 'ABSTAIN';
  }

  const guardNode: StageNode = {
    id: 'guard',
    name: 'Safety Guard',
    role: 'Decision Arbitration',
    agent: 'SafetyGuard',
    status: guardNodeStatus,
    detail: guardDetail,
  };

  // 10. Autonomous Recovery
  let recNodeStatus: StageNode['status'] = 'idle';
  let recDetail = 'Self-Healing Loop';
  if (state.recovery.status === 'running') {
    recNodeStatus = 'running';
    recDetail = 'Regenerating...';
  } else if (state.recovery.status === 'success') {
    recNodeStatus = 'recovered';
    recDetail = 'SUCCESS';
  } else if (state.recovery.status === 'failed') {
    recNodeStatus = 'failed';
    recDetail = 'FAILED';
  } else if (state.recovery.status === 'abstained') {
    recNodeStatus = 'abstained';
    recDetail = 'ABSTAINED';
  } else if (state.recovery.status === 'not_required') {
    recNodeStatus = 'idle';
    recDetail = 'Not Required';
  }

  const recoveryNode: StageNode = {
    id: 'recovery',
    name: 'Autonomous Recovery',
    role: 'Self-Healing Loop',
    agent: 'RecoveryModule',
    status: recNodeStatus,
    detail: recDetail,
  };

  // 11. Re-validation
  let revalNodeStatus: StageNode['status'] = 'idle';
  let revalDetail = 'Cross-Signal Check';
  if (state.revalidation.status === 'running') {
    revalNodeStatus = 'running';
    revalDetail = 'Verifying...';
  } else if (state.revalidation.status === 'pass') {
    revalNodeStatus = 'completed';
    revalDetail = 'PASS';
  } else if (state.revalidation.status === 'fail') {
    revalNodeStatus = 'failed';
    revalDetail = 'FAIL';
  } else if (state.revalidation.status === 'not_required') {
    revalNodeStatus = 'idle';
    revalDetail = 'Not Required';
  }

  const revalidationNode: StageNode = {
    id: 'revalidation',
    name: 'Re-validation',
    role: 'Cross-Signal Check',
    agent: 'SequentialValidator / PeerChecker',
    status: revalNodeStatus,
    detail: revalDetail,
  };

  // 12. Final Synthesis
  let synthNodeStatus: StageNode['status'] = 'idle';
  let synthDetail = 'Release / Abstain';
  if (state.final.status === 'running') {
    synthNodeStatus = 'running';
    synthDetail = 'Synthesizing...';
  } else if (state.final.status === 'accepted_after_recovery') {
    synthNodeStatus = 'recovered';
    synthDetail = 'ACCEPTED AFTER RECOVERY';
  } else if (state.final.status === 'accepted') {
    synthNodeStatus = 'completed';
    synthDetail = 'ACCEPTED';
  } else if (state.final.status === 'abstained') {
    synthNodeStatus = 'abstained';
    synthDetail = 'ABSTAINED';
  } else if (state.final.status === 'failed') {
    synthNodeStatus = 'failed';
    synthDetail = 'FAILED';
  }

  const synthesisNode: StageNode = {
    id: 'synthesis',
    name: 'Final Decision',
    role: 'Release / Abstain',
    agent: 'Planner / Judge',
    status: synthNodeStatus,
    detail: synthDetail,
  };

  return {
    input: inputNode,
    planner: plannerNode,
    retrieval: retrievalNode,
    evidence: evidenceNode,
    critical: criticalNode,
    fault: faultNode,
    validation: validationNode,
    peer: peerNode,
    guard: guardNode,
    recovery: recoveryNode,
    revalidation: revalidationNode,
    synthesis: synthesisNode,
  };
}

/**
 * Development-time automated consistency checker.
 * Detects any discrepancies between normalized frontend state and authoritative backend result.
 */
export function verifyRunConsistency(
  canonicalState: CanonicalRunState,
  backendResult: any
): { consistent: boolean; mismatches: string[] } {
  const mismatches: string[] = [];
  if (!backendResult) return { consistent: true, mismatches: [] };

  const rr = backendResult.run_result || {};
  const comps = backendResult.components || {};

  // 1. Validation valid
  const expectedValValid = comps.validation?.valid ?? backendResult.validation?.valid ?? null;
  if (expectedValValid !== null && canonicalState.validation.valid !== expectedValValid) {
    mismatches.push(
      `Validation mismatch: frontend valid=${canonicalState.validation.valid} vs backend valid=${expectedValValid}`
    );
  }

  // 2. Peer Consistency Assertions (Requirement 26)
  const expectedPeerScore =
    comps.peer?.disagreement_score ??
    rr.disagreement_score ??
    backendResult.peer_check?.disagreement_score ??
    null;
  if (
    expectedPeerScore !== null &&
    canonicalState.peer.disagreementScore !== null &&
    Math.abs(canonicalState.peer.disagreementScore - Number(expectedPeerScore)) > 0.001
  ) {
    mismatches.push(
      `Peer score mismatch: frontend score=${canonicalState.peer.disagreementScore} vs backend score=${expectedPeerScore}`
    );
  }

  const expectedThreshold =
    typeof backendResult.threshold === 'number'
      ? backendResult.threshold
      : typeof rr.disagreement_threshold === 'number'
      ? rr.disagreement_threshold
      : typeof comps.peer?.threshold === 'number'
      ? comps.peer.threshold
      : null;
  if (
    expectedThreshold !== null &&
    canonicalState.peer.threshold !== null &&
    Math.abs(canonicalState.peer.threshold - Number(expectedThreshold)) > 0.001
  ) {
    mismatches.push(
      `Peer threshold mismatch: frontend threshold=${canonicalState.peer.threshold} vs backend threshold=${expectedThreshold}`
    );
  }

  if (expectedPeerScore !== null && canonicalState.peer.threshold !== null) {
    const expectedStatus =
      Number(expectedPeerScore) > canonicalState.peer.threshold ? 'flagged' : 'consistent';
    if (canonicalState.peer.status !== expectedStatus) {
      mismatches.push(
        `Peer status mismatch: frontend status=${canonicalState.peer.status} vs derived backend status=${expectedStatus}`
      );
    }
  }

  // 3. Guard Decision
  const expectedGuard =
    backendResult.guard_decision ||
    rr.guard_decision ||
    comps.guard?.decision ||
    null;
  if (expectedGuard && canonicalState.guard.decision !== String(expectedGuard).toUpperCase()) {
    mismatches.push(
      `Guard decision mismatch: frontend decision=${canonicalState.guard.decision} vs backend decision=${expectedGuard}`
    );
  }

  // 4. Final Status
  const expectedFinal = backendResult.final_status || rr.final_status || null;
  if (expectedFinal) {
    const normExpected = String(expectedFinal).toLowerCase();
    const normActual = String(canonicalState.final.status).toLowerCase();
    if (
      (normExpected.includes('recovery') && !normActual.includes('recovery')) ||
      (normExpected.includes('abstain') && !normActual.includes('abstain')) ||
      (normExpected.includes('accept') && !normActual.includes('accept'))
    ) {
      mismatches.push(
        `Final status mismatch: frontend=${canonicalState.final.status} vs backend=${expectedFinal}`
      );
    }
  }

  if (mismatches.length > 0) {
    console.error('[OBSERVATORY STATE MISMATCH]', mismatches);
  }

  return {
    consistent: mismatches.length === 0,
    mismatches,
  };
}
