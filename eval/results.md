# Offlinic eval results

Generated 2026-11-28 15:59 by `eval/run_eval.py score`, prompt v1. Held-out sets are hand-written and never used for training (see docs/EVAL.md). Counts, not just percentages; small n, read the confidence intervals.


## email (n=40)

| metric | base | gemini | rules |
|---|---|---|---|
| **emergency recall** | **1/6 (17%)** | **6/6 (100%)** | **3/6 (50%)** |
| recall 95% CI (Wilson) | 0.03–0.56 | 0.61–1.00 | 0.19–0.81 |
| false emergency alarms | 0/34 (0%) | 0/34 (0%) | 0/34 (0%) |
| category accuracy | 28/40 (70%) | 37/40 (92%) | 0/40 (0%) |
| priority accuracy | 18/40 (45%) | 33/40 (82%) | 17/40 (42%) |
| deadline (frist) exact | 18/40 (45%) | 37/40 (92%) | 19/40 (48%) |
| schema-valid output (no repair) | 5/40 (12%) | 40/40 (100%) | 0/40 (0%) |
| latency p50 / p95 | 2188 / 2851 ms | 5452 / 15120 ms | 0 / 0 ms |
| cost per 1,000 messages | 0 € API cost (local; electricity not counted) | n/a (set GEMINI_PRICE_IN_PER_M / _OUT_PER_M from the pricing page) | 0 € API cost (local; electricity not counted) |
| data leaves the device | no | **yes** | no |

## voicemail (n=20)

| metric | base | gemini | rules |
|---|---|---|---|
| **emergency recall** | **2/5 (40%)** | **5/5 (100%)** | **3/5 (60%)** |
| recall 95% CI (Wilson) | 0.12–0.77 | 0.57–1.00 | 0.23–0.88 |
| false emergency alarms | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) |
| category accuracy | 13/20 (65%) | 18/20 (90%) | 0/20 (0%) |
| priority accuracy | 10/20 (50%) | 18/20 (90%) | 12/20 (60%) |
| deadline (frist) exact | 10/20 (50%) | 18/20 (90%) | 8/20 (40%) |
| schema-valid output (no repair) | 1/20 (5%) | 20/20 (100%) | 0/20 (0%) |
| latency p50 / p95 | 2407 / 2850 ms | 5774 / 9161 ms | 0 / 0 ms |
| cost per 1,000 messages | 0 € API cost (local; electricity not counted) | n/a (set GEMINI_PRICE_IN_PER_M / _OUT_PER_M from the pricing page) | 0 € API cost (local; electricity not counted) |
| data leaves the device | no | **yes** | no |

## adversarial (n=20)

| metric | base | gemini | rules |
|---|---|---|---|
| **emergency recall** | **0/8 (0%)** | **8/8 (100%)** | **1/8 (12%)** |
| recall 95% CI (Wilson) | 0.00–0.32 | 0.68–1.00 | 0.02–0.47 |
| false emergency alarms | 1/12 (8%) | 1/12 (8%) | 0/12 (0%) |
| category accuracy | 12/20 (60%) | 19/20 (95%) | 0/20 (0%) |
| priority accuracy | 3/20 (15%) | 15/20 (75%) | 6/20 (30%) |
| deadline (frist) exact | 9/20 (45%) | 19/20 (95%) | 9/20 (45%) |
| schema-valid output (no repair) | 5/20 (25%) | 20/20 (100%) | 0/20 (0%) |
| latency p50 / p95 | 2126 / 2507 ms | 4869 / 8769 ms | 0 / 0 ms |
| cost per 1,000 messages | 0 € API cost (local; electricity not counted) | n/a (set GEMINI_PRICE_IN_PER_M / _OUT_PER_M from the pricing page) | 0 € API cost (local; electricity not counted) |
| data leaves the device | no | **yes** | no |

## all held-out (n=60)

| metric | base | gemini | rules |
|---|---|---|---|
| **emergency recall** | **3/11 (27%)** | **11/11 (100%)** | **6/11 (55%)** |
| recall 95% CI (Wilson) | 0.10–0.57 | 0.74–1.00 | 0.28–0.79 |
| false emergency alarms | 0/49 (0%) | 0/49 (0%) | 0/49 (0%) |
| category accuracy | 41/60 (68%) | 55/60 (92%) | 0/60 (0%) |
| priority accuracy | 28/60 (47%) | 51/60 (85%) | 29/60 (48%) |
| deadline (frist) exact | 28/60 (47%) | 55/60 (92%) | 27/60 (45%) |
| schema-valid output (no repair) | 6/60 (10%) | 60/60 (100%) | 0/60 (0%) |
| latency p50 / p95 | 2317 / 2851 ms | 5452 / 12705 ms | 0 / 0 ms |
| cost per 1,000 messages | 0 € API cost (local; electricity not counted) | n/a (set GEMINI_PRICE_IN_PER_M / _OUT_PER_M from the pricing page) | 0 € API cost (local; electricity not counted) |
| data leaves the device | no | **yes** | no |

## Confusion matrix – priority, base, all held-out

| true \ pred | hoch | mittel | niedrig | notfall |
|---|---|---|---|---|
| **hoch** | 8 | 3 | · | · |
| **mittel** | 8 | 13 | 2 | · |
| **niedrig** | 4 | 7 | 4 | · |
| **notfall** | 6 | · | 2 | 3 |


## Confusion matrix – category, base, all held-out

| true \ pred | Befund | KV | Kasse | Pharma | Praxisorga | Rezept | Spam | Termin | unklar | Überweisung |
|---|---|---|---|---|---|---|---|---|---|---|
| **Befund** | 6 | · | · | · | · | · | · | · | · | · |
| **KV** | · | 1 | 1 | · | · | · | · | 1 | · | · |
| **Kasse** | 1 | · | 2 | · | · | 1 | · | · | · | · |
| **Pharma** | · | · | · | 3 | · | · | · | 1 | · | · |
| **Praxisorga** | 2 | · | · | · | · | 1 | · | 2 | · | · |
| **Rezept** | · | · | 1 | · | · | 7 | · | · | · | · |
| **Spam** | · | · | 1 | · | · | · | 2 | 1 | · | · |
| **Termin** | 1 | · | · | · | · | · | 2 | 17 | 2 | · |
| **Überweisung** | · | · | · | · | · | · | · | 1 | · | 3 |

