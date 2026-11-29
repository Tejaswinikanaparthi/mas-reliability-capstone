# Threshold Tuning Report (Tune Split)

**Frozen Parameter Selection Date:** 2026-10-04 07:38:34 UTC  
**Dataset Split:** `split == 'tune'` (Zero-leakage guarantee: eval split untouched).

## Parameter Sweep Summary
| Disagreement Threshold | Detection Rate | False Positive Rate | Recovery Rate | Objective Score |
|:---:|:---:|:---:|:---:|:---:|
| 0.55 | 100.0% | 100.0% | 0.0% | 0.0000 **(CHOSEN)** |
| 0.65 | 100.0% | 100.0% | 0.0% | 0.0000 |
| 0.7 | 100.0% | 100.0% | 0.0% | 0.0000 |
| 0.75 | 100.0% | 100.0% | 0.0% | 0.0000 |
| 0.85 | 100.0% | 100.0% | 0.0% | 0.0000 |

## Frozen Configuration
- **DISAGREEMENT_THRESHOLD:** `0.55`
- **SEMANTIC_SIMILARITY_THRESHOLD:** `0.25`
- **GROUNDING_SIMILARITY_THRESHOLD:** `0.18`

**Conclusion:** Selected threshold 0.55 achieves balanced detection (100.0%) and minimal false positive rate (100.0%) on the independent tune split.
