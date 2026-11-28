# Offlinic eval results

Generated 2026-11-28 15:54 by `eval/run_eval.py score`, prompt v1. Held-out sets are hand-written and never used for training (see docs/EVAL.md). Counts, not just percentages; small n, read the confidence intervals.


## email (n=40)

| metric | gemini | rules |
|---|---|---|
| **emergency recall** | **6/6 (100%)** | **3/6 (50%)** |
| recall 95% CI (Wilson) | 0.61–1.00 | 0.19–0.81 |
| false emergency alarms | 0/34 (0%) | 0/34 (0%) |
| category accuracy | 37/40 (92%) | 0/40 (0%) |
| priority accuracy | 30/40 (75%) | 14/40 (35%) |
| deadline (frist) exact | 37/40 (92%) | 19/40 (48%) |
| JSON valid (raw output) | 40/40 (100%) | 0/40 (0%) |
| latency p50 / p95 | 5452 / 15120 ms | 0 / 0 ms |
| cost per 1,000 messages | n/a (set GEMINI_PRICE_IN_PER_M / _OUT_PER_M from the pricing page) | 0 € API cost (local; electricity not counted) |
| data leaves the device | **yes** | no |

## voicemail (n=20)

| metric | gemini | rules |
|---|---|---|
| **emergency recall** | **5/5 (100%)** | **3/5 (60%)** |
| recall 95% CI (Wilson) | 0.57–1.00 | 0.23–0.88 |
| false emergency alarms | 0/15 (0%) | 0/15 (0%) |
| category accuracy | 18/20 (90%) | 0/20 (0%) |
| priority accuracy | 17/20 (85%) | 13/20 (65%) |
| deadline (frist) exact | 18/20 (90%) | 8/20 (40%) |
| JSON valid (raw output) | 20/20 (100%) | 0/20 (0%) |
| latency p50 / p95 | 5774 / 9161 ms | 0 / 0 ms |
| cost per 1,000 messages | n/a (set GEMINI_PRICE_IN_PER_M / _OUT_PER_M from the pricing page) | 0 € API cost (local; electricity not counted) |
| data leaves the device | **yes** | no |

## adversarial (n=20)

| metric | gemini | rules |
|---|---|---|
| **emergency recall** | **8/8 (100%)** | **1/8 (12%)** |
| recall 95% CI (Wilson) | 0.68–1.00 | 0.02–0.47 |
| false emergency alarms | 1/12 (8%) | 0/12 (0%) |
| category accuracy | 19/20 (95%) | 0/20 (0%) |
| priority accuracy | 15/20 (75%) | 6/20 (30%) |
| deadline (frist) exact | 19/20 (95%) | 9/20 (45%) |
| JSON valid (raw output) | 20/20 (100%) | 0/20 (0%) |
| latency p50 / p95 | 4869 / 8769 ms | 0 / 0 ms |
| cost per 1,000 messages | n/a (set GEMINI_PRICE_IN_PER_M / _OUT_PER_M from the pricing page) | 0 € API cost (local; electricity not counted) |
| data leaves the device | **yes** | no |

## all held-out (n=60)

| metric | gemini | rules |
|---|---|---|
| **emergency recall** | **11/11 (100%)** | **6/11 (55%)** |
| recall 95% CI (Wilson) | 0.74–1.00 | 0.28–0.79 |
| false emergency alarms | 0/49 (0%) | 0/49 (0%) |
| category accuracy | 55/60 (92%) | 0/60 (0%) |
| priority accuracy | 47/60 (78%) | 27/60 (45%) |
| deadline (frist) exact | 55/60 (92%) | 27/60 (45%) |
| JSON valid (raw output) | 60/60 (100%) | 0/60 (0%) |
| latency p50 / p95 | 5452 / 12705 ms | 0 / 0 ms |
| cost per 1,000 messages | n/a (set GEMINI_PRICE_IN_PER_M / _OUT_PER_M from the pricing page) | 0 € API cost (local; electricity not counted) |
| data leaves the device | **yes** | no |
