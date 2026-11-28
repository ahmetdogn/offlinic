# distil labs run log – Offlinic

Phase: 3 (test set) · Backend: CLI (distil 0.43.0) · Budget: $200 credits · Entry: C (task + seed rows, no real data)

## Setup / agreements
- Task: triage German practice messages (email + voicemail transcript) → JSON {kategorie, prioritaet, aktion, frist, zusammenfassung}.
- task_description = `shared/prompt_format.SYSTEM_PROMPT` (PROMPT_VERSION v1). Built by `training/build_dataset.py`.
- Teacher + judge: zai.glm-5.3-low-thinking. Students: Qwen3-1.7B (main), Qwen3-0.6B (fast) in parallel.
- Metric: llm-as-a-judge, 5-criteria rubric (kategorie, prioritaet, aktion, frist, zusammenfassung).
- Platform test split = teacher-generated, **198 rows frozen**: generation target 128 → 142 rows (validator keeps ~90%, rounds up per batch) → +32 gap top-up target → 56 more rows = 198. Teacher round 1 ran on the 142; the final target on all 198. **Separate** from our own held-out set in `eval/` (never uploaded).
- Skipped for speed (hackathon guide): blind review of smokes, memory smoke before training.

## Lineage
| Dataset | Parent | How | Rows (train/test) |
|---|---|---|---|
| a0233abf-e0c9-4a1c-8a05-83c4a16c7f6c | – | upload offlinic-v1 (57 hand-written seeds: 32 email, 25 voicemail) | 57 / 0 |
| 26f155df-fab6-406f-95cc-3525fa3e5cf2 | a0233abf | generate-synthetic-data-test, target 128 | 57 / 142 |
| 4c6043d4-715a-4ad4-9ef1-1565e3df6712 | 26f155df | test gap top-up, target 32 (config_test_gap.yaml: insurer/KV/pharma/spam/injection only, email 2:1) | 57 / 198 (**frozen test set**) |
| 85950bde-d110-481a-b58f-e5547578a8fe | 4c6043d4 | generate-synthetic-data-train 1500, config offlinic-v1/config.yaml (original mix) | 1592 / 198 |

## Ledger
| Time | Job | Id | Price | Result |
|---|---|---|---|---|
| 11-28 15:35 | test-set generation (128) | 26f155df | $0.39 (dry run) | JOB_SUCCESS, 142 rows (validator ~90% accept) |
| 11-28 15:50 | teacher eval run 1 | d9d1f6ca-7222-43bb-bba7-00fb506d6eb8 | $1.88 | judge 0.923 (142 rows) |
| 11-28 15:50 | teacher eval run 2 | 2dfb1c68-8b9d-444b-92ff-0b8210989977 | $1.88 | judge 0.918 (142 rows) |
| 11-28 16:00 | test gap top-up (32) | 4c6043d4 | $0.64 | JOB_SUCCESS, test 142 → 198 rows. Reason: 142-row test had 0 Pharma, 3 Spam, 3 KV, 4 Kasse, voicemail notfall 36/72 (found by peer session review) |

Decision: evals d9d1f6ca/2dfb1c68 = round 1 (prompt check on 142 rows). Final noise + target come from 2 new evals on 4c6043d4; test set frozen after that.

## Round 1 teacher (142-row test, prompt v1)
d9d1f6ca: judge 0.923 · 2dfb1c68: judge 0.918 → mean 0.920, noise ±0.005. No prompt round 2 needed; prompt v1 frozen.

| Time | Job | Id | Price | Result |
|---|---|---|---|---|
| 11-28 16:20 | teacher eval final run 1 (198 rows) | 795a0953-0912-47cf-935e-8b3107737afb | $2.62 | judge 0.927 |
| 11-28 16:20 | teacher eval final run 2 (198 rows) | 5fa4cb7e-7dae-4d00-b13b-96da46ac7b43 | $2.62 | judge 0.934 |
| 11-28 16:20 | train generation 1500 | 85950bde | $28.46 (dry run) | JOB_SUCCESS, 1592 rows (validator ~90%). Mix: Termin 862, Rezept 200, Befund 112, Kasse 95, Überweisung 89, KV 69, Pharma 67, Spam 62, Praxisorga 36; notfall 480 / hoch 334 / mittel 542 / niedrig 236; mail 946 / voicemail 646. check_eval: no near-duplicates vs eval/ (80 cases). |
| 11-28 16:45 | train Qwen3-1.7B (iter 1) | 16448a80-e33a-4728-9ff3-f26065921c9f | $1.17 | **base 0.501 → tuned 0.857** (judge, 198 rows) |
| 11-28 16:45 | train Qwen3-0.6B (iter 1) | f102cbb2-70fe-4fd5-a71e-413599c9db9c | $0.47 | base 0.368 → tuned 0.838 |

## Demo facts (fill as we go)
- Teacher (zai.glm-5.3-low-thinking) vs student: teacher 0.920 ±0.005 (round 1, 142 rows); **final target = 0.931 (0.927 / 0.934, noise ±0.004) on the frozen 198-row test set.** Iter 1 students: Qwen3-1.7B 0.857 (base 0.501), Qwen3-0.6B 0.838 (base 0.368); gap to teacher 0.074.
- Size: teacher = large cloud LLM; students Qwen3-1.7B (Q4_K_M ≈1.1 GB) and Qwen3-0.6B. Base GGUF built: models/qwen3-1.7b-base-Q4_K_M.gguf, 1.28 GB, sha256 079397b7…37ad (llama.cpp b11669, HF→f16→Q4_K_M).
- Iteration that worked: test-set gap top-up (0 → 6 Pharma rows, KV/Kasse/Spam up) before freezing. Iteration that didn't: none so far; both trained iterations raised the judge score (iteration 2 table below). Open after iteration 2: held-out miss `te04` (heavy bleeding on anticoagulants → `hoch`), not targeted by a further run.
- Tuned iter-1 GGUF: models/offlinic-1.7b-Q4_K_M.gguf, 1.11 GB (SLM 16448a80, merge.py → b11669 f16 → Q4_K_M).
- GGUF plan: base and tuned both converted with llama.cpp b11669, HF → f16 → Q4_K_M; base = models/qwen3-1.7b-base-Q4_K_M.gguf, tuned = models/offlinic-1.7b-Q4_K_M.gguf; both to be published on Hugging Face for setup.sh.

## Iteration 1 error analysis (Qwen3-1.7B, platform predictions, 198 rows)
- JSON valid 198/198 (parse_output status "valid"). Emergency recall **40/40**, 1 false alarm (mittel→notfall).
- Field disagreements vs teacher label: aktion 60 (mostly wording; judge tolerant), prioritaet 33, frist 33, kategorie 11.
- kategorie errors concentrate on **Praxisorga** (suppliers, maintenance, applications → Spam/Pharma/Kasse): only 36/1592 train rows.
- prioritaet errors are the mittel/hoch/niedrig boundary on routine messages (e.g. "kein Notfall, aber dringend Folgerezept" → hoch vs mittel).

## Iteration 2 (one change: coverage top-up)
| Time | Job | Id | Price | Result |
|---|---|---|---|---|
| 11-28 16:40 | train top-up +500 on 85950bde, config_iter2_topup.yaml: case weights Praxisorga 4, routine/acute/Rx/pharma/spam 1, insurer/KV/Befund/referral 0.5, emergency + injection 0 | 618dd199-c951-43fe-a6c0-b4e6f4583a00 | $9.71 | JOB_SUCCESS, 2098 rows total (Praxisorga 36 → 148; niedrig 236 → 407, hoch 334 → 508) |
| 11-28 18:55 | train Qwen3-1.7B (iter 2) | db7fc091-aa76-4ba8-9ddf-5c06bbe3d993 | $1.54 | **base 0.503 → tuned 0.875** (judge, 198 rows; iter 1: 0.857). Emergency recall 40/40, 1 false alarm, kategorie agrees with teacher label 191/198, 198/198 parsed. **Shipped model** (`offlinic-1.7b-it2-Q4_K_M.gguf`) |
| 11-28 18:55 | train Qwen3-0.6B (iter 2) | e27adacf-8141-40e9-afae-acc9091ad4db | $0.62 | base 0.381 → tuned 0.871 (iter 1: 0.838); not shipped (1.7B chosen) |
