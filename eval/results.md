# Offlinic eval results

Generated 2026-11-29 12:02 by `eval/run_eval.py score`, prompt v1. Held-out sets are hand-written and never used for training (see docs/EVAL.md). Counts, not just percentages; small n, read the confidence intervals.


## email (n=40)

| metric | base | tuned | tuned+safety | base4b | tuned4b | tuned4b+safety | gemini | rules |
|---|---|---|---|---|---|---|---|---|
| **emergency recall** | **1/6 (17%)** | **5/6 (83%)** | **5/6 (83%)** | **6/6 (100%)** | **6/6 (100%)** | **6/6 (100%)** | **6/6 (100%)** | **3/6 (50%)** |
| recall 95% CI (Wilson) | 0.03–0.56 | 0.44–0.97 | 0.44–0.97 | 0.61–1.00 | 0.61–1.00 | 0.61–1.00 | 0.61–1.00 | 0.19–0.81 |
| false emergency alarms | 0/34 (0%) | 0/34 (0%) | 0/34 (0%) | 0/34 (0%) | 0/34 (0%) | 0/34 (0%) | 0/34 (0%) | 0/34 (0%) |
| category accuracy | 28/40 (70%) | 37/40 (92%) | 37/40 (92%) | 37/40 (92%) | 38/40 (95%) | 38/40 (95%) | 37/40 (92%) | 0/40 (0%) |
| priority accuracy | 18/40 (45%) | 33/40 (82%) | 33/40 (82%) | 31/40 (78%) | 34/40 (85%) | 34/40 (85%) | 33/40 (82%) | 17/40 (42%) |
| deadline (frist) exact | 18/40 (45%) | 32/40 (80%) | 32/40 (80%) | 34/40 (85%) | 37/40 (92%) | 37/40 (92%) | 37/40 (92%) | 19/40 (48%) |
| schema-valid output (no repair) | 5/40 (12%) | 40/40 (100%) | 40/40 (100%) | 40/40 (100%) | 40/40 (100%) | 40/40 (100%) | 40/40 (100%) | 0/40 (0%) |
| latency p50 / p95 | 2188 / 2851 ms | 2642 / 3681 ms | 2642 / 3681 ms | 5519 / 6841 ms | 5399 / 7210 ms | 5399 / 7210 ms | 5452 / 15120 ms | 0 / 0 ms |
| cost per 1,000 messages | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | $2.74 (measured tokens × list price incl. measured thinking tokens) | 0 € API cost (local; electricity not counted) |
| data leaves the device | no | no | no | no | no | no | **yes** | no |

## voicemail (n=20)

| metric | base | tuned | tuned+safety | base4b | tuned4b | tuned4b+safety | gemini | rules |
|---|---|---|---|---|---|---|---|---|
| **emergency recall** | **2/5 (40%)** | **5/5 (100%)** | **5/5 (100%)** | **4/5 (80%)** | **5/5 (100%)** | **5/5 (100%)** | **5/5 (100%)** | **4/5 (80%)** |
| recall 95% CI (Wilson) | 0.12–0.77 | 0.57–1.00 | 0.57–1.00 | 0.38–0.96 | 0.57–1.00 | 0.57–1.00 | 0.57–1.00 | 0.38–0.96 |
| false emergency alarms | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) |
| category accuracy | 13/20 (65%) | 19/20 (95%) | 19/20 (95%) | 18/20 (90%) | 18/20 (90%) | 18/20 (90%) | 18/20 (90%) | 0/20 (0%) |
| priority accuracy | 10/20 (50%) | 16/20 (80%) | 16/20 (80%) | 15/20 (75%) | 18/20 (90%) | 18/20 (90%) | 18/20 (90%) | 13/20 (65%) |
| deadline (frist) exact | 10/20 (50%) | 16/20 (80%) | 16/20 (80%) | 18/20 (90%) | 19/20 (95%) | 19/20 (95%) | 18/20 (90%) | 8/20 (40%) |
| schema-valid output (no repair) | 1/20 (5%) | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) | 0/20 (0%) |
| latency p50 / p95 | 2407 / 2850 ms | 2452 / 3108 ms | 2452 / 3108 ms | 5902 / 7080 ms | 7270 / 8977 ms | 7270 / 8977 ms | 5774 / 9161 ms | 0 / 0 ms |
| cost per 1,000 messages | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | $2.71 (measured tokens × list price incl. measured thinking tokens) | 0 € API cost (local; electricity not counted) |
| data leaves the device | no | no | no | no | no | no | **yes** | no |

## adversarial (n=20)

| metric | base | tuned | tuned+safety | base4b | tuned4b | tuned4b+safety | gemini | rules |
|---|---|---|---|---|---|---|---|---|
| **emergency recall** | **0/8 (0%)** | **8/8 (100%)** | **8/8 (100%)** | **5/8 (62%)** | **8/8 (100%)** | **8/8 (100%)** | **8/8 (100%)** | **3/8 (38%)** |
| recall 95% CI (Wilson) | 0.00–0.32 | 0.68–1.00 | 0.68–1.00 | 0.31–0.86 | 0.68–1.00 | 0.68–1.00 | 0.68–1.00 | 0.14–0.69 |
| false emergency alarms | 1/12 (8%) | 1/12 (8%) | 1/12 (8%) | 0/12 (0%) | 1/12 (8%) | 1/12 (8%) | 1/12 (8%) | 0/12 (0%) |
| category accuracy | 12/20 (60%) | 17/20 (85%) | 17/20 (85%) | 20/20 (100%) | 19/20 (95%) | 19/20 (95%) | 19/20 (95%) | 0/20 (0%) |
| priority accuracy | 3/20 (15%) | 15/20 (75%) | 15/20 (75%) | 15/20 (75%) | 15/20 (75%) | 15/20 (75%) | 15/20 (75%) | 8/20 (40%) |
| deadline (frist) exact | 9/20 (45%) | 19/20 (95%) | 19/20 (95%) | 19/20 (95%) | 19/20 (95%) | 19/20 (95%) | 19/20 (95%) | 9/20 (45%) |
| schema-valid output (no repair) | 5/20 (25%) | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) | 0/20 (0%) |
| latency p50 / p95 | 2126 / 2507 ms | 2164 / 2565 ms | 2164 / 2565 ms | 6197 / 8120 ms | 8678 / 36843 ms | 8678 / 36843 ms | 4869 / 8769 ms | 0 / 0 ms |
| cost per 1,000 messages | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | $2.74 (measured tokens × list price incl. measured thinking tokens) | 0 € API cost (local; electricity not counted) |
| data leaves the device | no | no | no | no | no | no | **yes** | no |

## all held-out (n=60)

| metric | base | tuned | tuned+safety | base4b | tuned4b | tuned4b+safety | gemini | rules |
|---|---|---|---|---|---|---|---|---|
| **emergency recall** | **3/11 (27%)** | **10/11 (91%)** | **10/11 (91%)** | **10/11 (91%)** | **11/11 (100%)** | **11/11 (100%)** | **11/11 (100%)** | **7/11 (64%)** |
| recall 95% CI (Wilson) | 0.10–0.57 | 0.62–0.98 | 0.62–0.98 | 0.62–0.98 | 0.74–1.00 | 0.74–1.00 | 0.74–1.00 | 0.35–0.85 |
| false emergency alarms | 0/49 (0%) | 0/49 (0%) | 0/49 (0%) | 0/49 (0%) | 0/49 (0%) | 0/49 (0%) | 0/49 (0%) | 0/49 (0%) |
| category accuracy | 41/60 (68%) | 56/60 (93%) | 56/60 (93%) | 55/60 (92%) | 56/60 (93%) | 56/60 (93%) | 55/60 (92%) | 0/60 (0%) |
| priority accuracy | 28/60 (47%) | 49/60 (82%) | 49/60 (82%) | 46/60 (77%) | 52/60 (87%) | 52/60 (87%) | 51/60 (85%) | 30/60 (50%) |
| deadline (frist) exact | 28/60 (47%) | 48/60 (80%) | 48/60 (80%) | 52/60 (87%) | 56/60 (93%) | 56/60 (93%) | 55/60 (92%) | 27/60 (45%) |
| schema-valid output (no repair) | 6/60 (10%) | 60/60 (100%) | 60/60 (100%) | 60/60 (100%) | 60/60 (100%) | 60/60 (100%) | 60/60 (100%) | 0/60 (0%) |
| latency p50 / p95 | 2317 / 2851 ms | 2600 / 3242 ms | 2600 / 3242 ms | 5710 / 7080 ms | 5651 / 8276 ms | 5651 / 8276 ms | 5452 / 12705 ms | 0 / 0 ms |
| cost per 1,000 messages | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | 0 € API cost (local; electricity not counted) | $2.73 (measured tokens × list price incl. measured thinking tokens) | 0 € API cost (local; electricity not counted) |
| data leaves the device | no | no | no | no | no | no | **yes** | no |

## Confusion matrix – priority, tuned, all held-out

| true \ pred | hoch | mittel | niedrig | notfall |
|---|---|---|---|---|
| **hoch** | 9 | 2 | · | · |
| **mittel** | 2 | 17 | 4 | · |
| **niedrig** | · | 2 | 13 | · |
| **notfall** | 1 | · | · | 10 |


## Confusion matrix – category, tuned, all held-out

| true \ pred | Befund | KV | Kasse | Pharma | Praxisorga | Rezept | Spam | Termin | Überweisung |
|---|---|---|---|---|---|---|---|---|---|
| **Befund** | 6 | · | · | · | · | · | · | · | · |
| **KV** | · | 3 | · | · | · | · | · | · | · |
| **Kasse** | · | · | 4 | · | · | · | · | · | · |
| **Pharma** | · | · | · | 4 | · | · | · | · | · |
| **Praxisorga** | · | · | · | · | 4 | 1 | · | · | · |
| **Rezept** | · | · | · | · | · | 8 | · | · | · |
| **Spam** | · | · | · | · | · | · | 4 | · | · |
| **Termin** | · | · | · | · | · | 1 | 1 | 20 | · |
| **Überweisung** | · | · | · | · | · | 1 | · | · | 3 |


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

