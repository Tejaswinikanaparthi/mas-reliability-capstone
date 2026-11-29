import assert from 'node:assert/strict';
import test from 'node:test';
import {
  createInitialCanonicalState,
  normalizeRunResult,
  applyWebSocketEvent,
  canonicalToStageNodes,
  verifyRunConsistency,
  extractDisagreementScore,
} from '../canonicalState.ts';
import type { ExperimentConfig } from '../../types.ts';

const baseConfig: ExperimentConfig = {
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
};

test('TEST 1: Clean run normalization and stage mapping', () => {
  const backendResult = {
    run_id: 'RUN-TEST-1',
    question: 'A deficiency of folate increases blood levels of homocysteine.',
    condition: 'C_proposed',
    components: {
      validation: { valid: true, failed_checks: [], reason: 'Passed' },
      peer: { disagreement_score: 0.15, flagged_claim_pairs: [] },
      guard: { decision: 'ALLOW', triggered_by: [], explanation: 'Clean execution' },
    },
    run_result: {
      guard_decision: 'ALLOW',
      recovered: false,
      verified: false,
      abstained: false,
      disagreement_score: 0.15,
      final_status: 'ACCEPTED',
    },
    final_status: 'ACCEPTED',
  };

  const state = normalizeRunResult(backendResult, 0.70);

  // Assertions on canonical state
  assert.equal(state.validation.status, 'pass');
  assert.equal(state.validation.valid, true);
  assert.equal(state.peer.status, 'consistent');
  assert.equal(state.peer.disagreementScore, 0.15);
  assert.equal(state.guard.decision, 'ALLOW');
  assert.equal(state.recovery.status, 'not_required');
  assert.equal(state.revalidation.status, 'not_required');
  assert.equal(state.final.status, 'accepted');

  // Stages visual mapping
  const stages = canonicalToStageNodes(state, baseConfig);
  assert.equal(stages.validation.status, 'completed');
  assert.equal(stages.validation.detail, 'PASS');
  assert.equal(stages.peer.status, 'completed');
  assert.ok(stages.peer.detail.includes('0.150'));
  assert.equal(stages.guard.status, 'completed');
  assert.equal(stages.guard.detail, 'ALLOW');
  assert.equal(stages.recovery.status, 'idle');
  assert.equal(stages.recovery.detail, 'Not Required');
  assert.equal(stages.revalidation.status, 'idle');
  assert.equal(stages.revalidation.detail, 'Not Required');
  assert.equal(stages.synthesis.status, 'completed');
  assert.equal(stages.synthesis.detail, 'ACCEPTED');
});

test('TEST 2: Peer-triggered recovery (e.g. Folate/Homocysteine real run)', () => {
  const backendResult = {
    run_id: 'RUN-20261007-104332-061C',
    question: 'A deficiency of folate increases blood levels of homocysteine.',
    condition: 'C_proposed',
    components: {
      validation: { valid: true, failed_checks: [], reason: 'Passed' },
      peer: {
        disagreement_score: 0.8205,
        flagged_claim_pairs: [{ claim1: 'c1', claim2: 'c2' }],
      },
      guard: { decision: 'RECOVER', triggered_by: ['peer'] },
    },
    run_result: {
      validation_reason: 'Peer disagreement detected',
      disagreement_score: 0.8205,
      guard_decision: 'RECOVER',
      recovered: true,
      verified: true,
      abstained: false,
      revalidation_valid: true,
      revalidation_reason: 'Repaired claim satisfies calibrated peer consistency',
      final_status: 'ACCEPTED_AFTER_RECOVERY',
    },
    final_status: 'ACCEPTED_AFTER_RECOVERY',
  };

  const state = normalizeRunResult(backendResult, 0.70);

  // Assertions on canonical state
  assert.equal(state.validation.status, 'pass');
  assert.equal(state.validation.valid, true);
  assert.equal(state.peer.status, 'flagged');
  assert.equal(state.peer.disagreementScore, 0.8205);
  assert.equal(state.guard.decision, 'RECOVER');
  assert.equal(state.recovery.status, 'success');
  assert.equal(state.recovery.recovered, true);
  assert.equal(state.recovery.verified, true);
  assert.equal(state.revalidation.status, 'pass');
  assert.equal(state.revalidation.valid, true);
  assert.equal(state.final.status, 'accepted_after_recovery');

  // Stages visual mapping
  const stages = canonicalToStageNodes(state, baseConfig);
  assert.equal(stages.validation.status, 'completed');
  assert.equal(stages.validation.detail, 'PASS');
  assert.equal(stages.peer.status, 'flagged');
  assert.ok(stages.peer.detail.includes('0.821'));
  assert.equal(stages.guard.status, 'flagged');
  assert.equal(stages.guard.detail, 'RECOVER');
  assert.equal(stages.recovery.status, 'recovered');
  assert.equal(stages.recovery.detail, 'SUCCESS');
  assert.equal(stages.revalidation.status, 'completed');
  assert.equal(stages.revalidation.detail, 'PASS');
  assert.equal(stages.synthesis.status, 'recovered');
  assert.equal(stages.synthesis.detail, 'ACCEPTED AFTER RECOVERY');
});

test('TEST 3: Sequential failure recovery', () => {
  const backendResult = {
    run_id: 'RUN-TEST-3',
    question: 'Mutations in EGFR confer sensitivity to tyrosine kinase inhibitors.',
    condition: 'C_proposed',
    components: {
      validation: { valid: false, failed_checks: ['schema'], reason: 'Missing required field' },
      peer: { disagreement_score: 0.22, flagged_claim_pairs: [] },
      guard: { decision: 'RECOVER', triggered_by: ['sequential'] },
    },
    run_result: {
      disagreement_score: 0.22,
      guard_decision: 'RECOVER',
      recovered: true,
      verified: true,
      abstained: false,
      revalidation_valid: true,
      final_status: 'ACCEPTED_AFTER_RECOVERY',
    },
    final_status: 'ACCEPTED_AFTER_RECOVERY',
  };

  const state = normalizeRunResult(backendResult, 0.70);

  assert.equal(state.validation.status, 'fail');
  assert.equal(state.validation.valid, false);
  assert.equal(state.peer.status, 'consistent');
  assert.equal(state.guard.decision, 'RECOVER');
  assert.equal(state.recovery.status, 'success');
  assert.equal(state.revalidation.status, 'pass');
  assert.equal(state.final.status, 'accepted_after_recovery');

  const stages = canonicalToStageNodes(state, baseConfig);
  assert.equal(stages.validation.status, 'failed');
  assert.equal(stages.validation.detail, 'FAIL');
  assert.equal(stages.guard.status, 'flagged');
  assert.equal(stages.recovery.status, 'recovered');
  assert.equal(stages.synthesis.status, 'recovered');
});

test('TEST 4: Unrecoverable run with abstention', () => {
  const backendResult = {
    run_id: 'RUN-TEST-4',
    question: 'Non-existent claim about unknown pathology.',
    condition: 'C_proposed',
    components: {
      validation: { valid: false, failed_checks: ['grounding'], reason: 'Zero citations retrieved' },
      peer: { disagreement_score: 0.95, flagged_claim_pairs: [{}] },
      guard: { decision: 'ABSTAIN', triggered_by: ['sequential', 'peer'] },
    },
    run_result: {
      disagreement_score: 0.95,
      guard_decision: 'ABSTAIN',
      recovered: false,
      verified: false,
      abstained: true,
      revalidation_valid: false,
      final_status: 'ABSTAINED',
    },
    final_status: 'ABSTAINED',
  };

  const state = normalizeRunResult(backendResult, 0.70);

  assert.equal(state.validation.status, 'fail');
  assert.equal(state.peer.status, 'flagged');
  assert.equal(state.guard.decision, 'ABSTAIN');
  assert.equal(state.recovery.status, 'abstained');
  assert.equal(state.final.status, 'abstained');

  const stages = canonicalToStageNodes(state, baseConfig);
  assert.equal(stages.validation.status, 'failed');
  assert.equal(stages.peer.status, 'flagged');
  assert.equal(stages.guard.status, 'abstained');
  assert.equal(stages.recovery.status, 'abstained');
  assert.equal(stages.synthesis.status, 'abstained');
  assert.equal(stages.synthesis.detail, 'ABSTAINED');
});

test('TEST 5: Stale WebSocket event rejection simulation', () => {
  let activeRunId = 'RUN-NEW-456';
  const oldRunId = 'RUN-OLD-123';

  // Function mimicking App.tsx event routing
  function shouldAcceptEvent(incomingRunId: string | null) {
    if (activeRunId && incomingRunId && incomingRunId !== activeRunId) {
      return false; // Stale!
    }
    return true;
  }

  assert.equal(shouldAcceptEvent(oldRunId), false, 'Must reject stale event from old run');
  assert.equal(shouldAcceptEvent('RUN-NEW-456'), true, 'Must accept event from current run');
  assert.equal(shouldAcceptEvent(null), true, 'Must accept general event without ID');
});

test('TEST 6: REST reconciliation wins over interim WebSocket event', () => {
  let state = createInitialCanonicalState('Test claim');

  // WebSocket temporarily reports peer completed with interim score 0.10
  state = applyWebSocketEvent(
    state,
    'peer_check_completed',
    { run_id: 'RUN-REST-6', disagreement_score: 0.10 },
    0.70
  );
  assert.equal(state.peer.status, 'consistent');
  assert.equal(state.peer.disagreementScore, 0.10);

  // Then REST authoritative result arrives with final score 0.8205
  const restPayload = {
    run_id: 'RUN-REST-6',
    question: 'Test claim',
    components: {
      peer: { disagreement_score: 0.8205 },
      validation: { valid: true },
      guard: { decision: 'RECOVER' },
    },
    run_result: {
      disagreement_score: 0.8205,
      guard_decision: 'RECOVER',
      recovered: true,
      verified: true,
      final_status: 'ACCEPTED_AFTER_RECOVERY',
    },
    final_status: 'ACCEPTED_AFTER_RECOVERY',
  };

  const reconciledState = normalizeRunResult(restPayload, 0.70);
  assert.equal(reconciledState.peer.status, 'flagged');
  assert.equal(reconciledState.peer.disagreementScore, 0.8205);
  assert.equal(reconciledState.final.status, 'accepted_after_recovery');
});

test('TEST 7: Missing score is null, not fake 0.00', () => {
  const backendResult = {
    run_id: 'RUN-NO-SCORE',
    question: 'Claim with uncalculated peer check',
    components: {
      validation: { valid: true },
    },
    run_result: {
      // disagreement_score is intentionally omitted
      guard_decision: 'ALLOW',
      final_status: 'ACCEPTED',
    },
  };

  const state = normalizeRunResult(backendResult, 0.70);
  assert.equal(state.peer.disagreementScore, null, 'Must be null when omitted');
  assert.notEqual(state.peer.disagreementScore, 0.0, 'Must NOT default to 0.00');

  const stages = canonicalToStageNodes(state, baseConfig);
  assert.equal(stages.peer.detail, 'Cross-Agent NLI');
});

test('TEST 8: Dynamic question handling (3 distinct scientific questions)', () => {
  const questions = [
    'A deficiency of folate increases blood levels of homocysteine.',
    'BRCA1 mutations increase the lifetime risk of ovarian cancer.',
    'Metformin decreases hepatic glucose production via AMPK activation.',
  ];

  for (const q of questions) {
    const raw = {
      run_id: `RUN-${Math.random().toString(36).slice(2, 8)}`,
      question: q,
      components: { validation: { valid: true } },
      run_result: { guard_decision: 'ALLOW', final_status: 'ACCEPTED' },
    };
    const s = normalizeRunResult(raw, 0.70);
    assert.equal(s.question, q);
    assert.equal(s.validation.valid, true);
  }
});

test('PART 26: Automated consistency checker detects mismatches and passes when consistent', () => {
  const validBackend = {
    run_id: 'RUN-CONSISTENCY',
    components: {
      validation: { valid: true },
      peer: { disagreement_score: 0.8205 },
      guard: { decision: 'RECOVER' },
    },
    run_result: {
      recovered: true,
      verified: true,
      final_status: 'ACCEPTED_AFTER_RECOVERY',
    },
  };

  const normalized = normalizeRunResult(validBackend, 0.70);
  const checkPass = verifyRunConsistency(normalized, validBackend);
  assert.equal(checkPass.consistent, true);
  assert.equal(checkPass.mismatches.length, 0);

  // Intentionally corrupted state to ensure checker catches discrepancies
  const corruptedState = {
    ...normalized,
    validation: { ...normalized.validation, valid: false }, // mismatch!
    peer: { ...normalized.peer, disagreementScore: 0.10 }, // mismatch!
  };
  const checkFail = verifyRunConsistency(corruptedState, validBackend);
  assert.equal(checkFail.consistent, false);
  assert.ok(checkFail.mismatches.length >= 2);
});

test('TEST 10: WebSocket peer check live transition (started -> running -> completed)', () => {
  let state = createInitialCanonicalState('Folate homocysteine claim', 0.70);
  assert.equal(state.peer.status, 'idle');
  assert.equal(state.peer.disagreementScore, null);
  assert.equal(state.peer.completed, false);

  // 1. peer_check_started arrives
  state = applyWebSocketEvent(
    state,
    'peer_check_started',
    {
      run_id: 'RUN-WS-PEER',
      stage: 'Peer Check',
      agent: 'PeerChecker',
      message: 'Peer consistency check comparing Evidence vs Critical',
    },
    0.70
  );
  assert.equal(state.peer.status, 'running');
  assert.equal(state.peer.disagreementScore, null, 'Score must remain null while running');
  assert.equal(state.peer.completed, false);

  // 2. peer_check_completed arrives with contradiction (disagreement_score = 0.8205)
  state = applyWebSocketEvent(
    state,
    'peer_check_completed',
    {
      run_id: 'RUN-WS-PEER',
      stage: 'Peer Check',
      agent: 'PeerChecker',
      status: 'WARNING',
      message: 'Peer check completed | Disagreement = 0.821 (Threshold = 0.7)',
      data: {
        disagreement_score: 0.8205,
        flagged_claim_pairs: [['Evidence claim', 'Critical claim']],
        debug_info: [
          {
            evidence_claim: 'Evidence claim',
            critical_claim: 'Critical claim',
            similarity: 0.85,
            contradiction_score: 0.8205,
            classification: 'contradiction',
            explanation: 'Polarity conflict',
          },
        ],
      },
    },
    0.70
  );
  assert.equal(state.peer.status, 'flagged');
  assert.equal(state.peer.disagreementScore, 0.8205);
  assert.equal(state.peer.threshold, 0.70);
  assert.equal(state.peer.flaggedPairs.length, 1);
  assert.equal(state.peer.completed, true);
});

test('TEST 11: Dynamic threshold calibration adjusts peer classification', () => {
  // Disagreement score = 0.680
  const payload = {
    run_id: 'RUN-THRESH-TEST',
    components: {
      peer: {
        disagreement_score: 0.68,
        flagged_claim_pairs: [],
      },
    },
    run_result: {
      disagreement_score: 0.68,
      guard_decision: 'ALLOW',
      final_status: 'ACCEPTED',
    },
  };

  // With standard threshold 0.700 -> 0.680 <= 0.700 -> consistent
  const stateStandard = normalizeRunResult(payload, 0.70);
  assert.equal(stateStandard.peer.threshold, 0.70);
  assert.equal(stateStandard.peer.disagreementScore, 0.68);
  assert.equal(stateStandard.peer.status, 'consistent');

  // With tightened threshold 0.650 -> 0.680 > 0.650 -> flagged
  const stateStrict = normalizeRunResult(payload, 0.65);
  assert.equal(stateStrict.peer.threshold, 0.65);
  assert.equal(stateStrict.peer.disagreementScore, 0.68);
  assert.equal(stateStrict.peer.status, 'flagged');
});

test('TEST 12: extractDisagreementScore safely handles 0.00, nested envelopes, and messages', () => {
  // 0.00 is legitimate full agreement, MUST NOT be converted to null
  assert.equal(extractDisagreementScore({ disagreement_score: 0.0 }), 0.0);
  assert.equal(extractDisagreementScore(0.0), 0.0);
  assert.equal(extractDisagreementScore(0), 0);

  // Missing values must return null, NOT 0.00
  assert.equal(extractDisagreementScore(null), null);
  assert.equal(extractDisagreementScore(undefined), null);
  assert.equal(extractDisagreementScore({}), null);

  // Nested structures
  assert.equal(extractDisagreementScore({ data: { disagreement_score: 0.15 } }), 0.15);
  assert.equal(extractDisagreementScore({ components: { peer: { disagreement_score: 0.8205 } } }), 0.8205);
  assert.equal(extractDisagreementScore({ run_result: { disagreement_score: 0.919 } }), 0.919);

  // Regex fallback from string message
  assert.equal(extractDisagreementScore({ message: 'Peer check completed | Disagreement = 0.821' }), 0.821);
});
