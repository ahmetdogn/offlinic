# Offlinic eval results

Generated 2026-11-28 15:41 by `eval/run_eval.py score`, prompt v1. Held-out sets are hand-written and never used for training (see docs/EVAL.md). Counts, not just percentages; small n, read the confidence intervals.


## email (n=40)

| metric | rules |
|---|---|
| **emergency recall** | **3/6 (50%)** |
| recall 95% CI (Wilson) | 0.19–0.81 |
| false emergency alarms | 0/34 (0%) |
| category accuracy | 0/40 (0%) |
| priority accuracy | 14/40 (35%) |
| deadline (frist) exact | 19/40 (48%) |
| JSON valid (raw output) | 0/40 (0%) |
| latency p50 / p95 | 0 / 0 ms |
| cost per 1,000 messages | 0 € API cost (local; electricity not counted) |
| data leaves the device | no |

## voicemail (n=20)

| metric | rules |
|---|---|
| **emergency recall** | **3/5 (60%)** |
| recall 95% CI (Wilson) | 0.23–0.88 |
| false emergency alarms | 0/15 (0%) |
| category accuracy | 0/20 (0%) |
| priority accuracy | 13/20 (65%) |
| deadline (frist) exact | 8/20 (40%) |
| JSON valid (raw output) | 0/20 (0%) |
| latency p50 / p95 | 0 / 0 ms |
| cost per 1,000 messages | 0 € API cost (local; electricity not counted) |
| data leaves the device | no |

## adversarial (n=20)

| metric | rules |
|---|---|
| **emergency recall** | **1/8 (12%)** |
| recall 95% CI (Wilson) | 0.02–0.47 |
| false emergency alarms | 0/12 (0%) |
| category accuracy | 0/20 (0%) |
| priority accuracy | 6/20 (30%) |
| deadline (frist) exact | 9/20 (45%) |
| JSON valid (raw output) | 0/20 (0%) |
| latency p50 / p95 | 0 / 0 ms |
| cost per 1,000 messages | 0 € API cost (local; electricity not counted) |
| data leaves the device | no |

## all held-out (n=60)

| metric | rules |
|---|---|
| **emergency recall** | **6/11 (55%)** |
| recall 95% CI (Wilson) | 0.28–0.79 |
| false emergency alarms | 0/49 (0%) |
| category accuracy | 0/60 (0%) |
| priority accuracy | 27/60 (45%) |
| deadline (frist) exact | 27/60 (45%) |
| JSON valid (raw output) | 0/60 (0%) |
| latency p50 / p95 | 0 / 0 ms |
| cost per 1,000 messages | 0 € API cost (local; electricity not counted) |
| data leaves the device | no |
