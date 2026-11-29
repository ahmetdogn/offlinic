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

## Iteration 3 (11-28 ~22:15, Claude session, budget at start $193.15)
Findings it2 (1.7B, 198 test rows): kategorie off 4, prioritaet 32 (mittel↔niedrig/hoch), frist 33, aktion wording 56; weakest group Praxisorga (vendors, maintenance, mittel vs niedrig). Hypotheses: (a) capacity: larger/other students on the same Dataset 618dd199; (b) coverage: Praxisorga/boundary top-up.
| Time | Job | Id | Price | Result |
|---|---|---|---|---|
| 22:15 | student sweep on 618dd199 (cfg it3/cfg-*.yaml, same tuning as it2): Qwen3.5-4B | 29773bde-09f4-4de9-84ca-6e11abdce0d0 | $1.54 | running |
| 22:15 | Qwen3.5-2B | 2d56f16b-6b7b-4ce1-bb26-da498db2918c | $1.54 | running |
| 22:15 | Qwen3-4B-Instruct-2507 | a44f149a-7696-4e2f-bc17-98da29a56ead | $1.54 | running |
| 22:15 | gemma-4-E2B-it | 6baa3ef9-8d72-43de-b61b-ed5286306e79 | $1.54 | running |
| 22:15 | gemma-4-E4B-it | 2877a32f-08b4-4624-b740-72ee5080e013 | $3.08 | running |
| 22:16 | train top-up gen +1500 on 618dd199, it3/config_gen_it3.yaml (Praxisorga weight 5, routine 1.5, rest 1, emergency/injection 0) | 724a1cf5-84e3-4d0d-940a-1a27204a5900 | $29.19 | running |

## Iteration 3b (auto.sh, unattended)
| Time | Event |
|---|---|
| 11-28 22:30 | auto.sh stopped by user decision (sweep only: no 5000-row gen, no further training); sweep_only.sh waits |

## Iteration 3c (resumed 11-28 23:14, user: "use the credits needed")
Status at resume: auto.sh/sweep_only.sh no longer running. Gen 724a1cf5 = JOB_SUCCESS (+1500 on 618dd199, untrained so far). Sweep: Qwen3.5-4B 29773bde and gemma-4-E4B-it 2877a32f = JOB_FAILURE (configs identical to the running ones except model; no error text from CLI; not retried, not charged per CLI ledger unknown). Qwen3.5-2B, Qwen3-4B-Instruct-2507, gemma-4-E2B-it still running. Balance $188.54.
| Time | Job | Id | Price | Result |
|---|---|---|---|---|
| 23:14 | train Qwen3-1.7B on 724a1cf5 (iter 3: coverage top-up, one change), train-v2/config.yaml | 6b874f7a-1be0-43fc-ada7-f00410a8a237 | $2.65 | running |
| 23:14 | train Qwen3-1.7B on 618dd199 again (training-noise repeat of db7fc091 = 0.875) | 5824e52d-ba23-4034-a122-571538ae090a | $1.54 | running |
Decision rule: keep 724a1cf5 if 6b874f7a beats 0.875 by more than the training noise |db7fc091 − 5824e52d|; ship whichever 1.7B is best (on-device size). Larger sweep students only if they beat the best 1.7B beyond noise.
| 23:20 | retry Qwen3.5-4B on 618dd199 (user: "retry failed models too"), it3/cfg-Qwen3.5-4B.yaml unchanged | 5b8c4223-1eaa-4aea-a8b1-4e7ef0fe46a5 | $1.54 | running |
| 23:20 | retry gemma-4-E4B-it on 618dd199, it3/cfg-gemma-4-E4B-it.yaml unchanged | fae54d87-3db2-4987-935c-1f30acb35d88 | $3.08 | running |
### Results 11-28 (judge, 198-row frozen test; target 0.931 ±0.004)
| Model | Data | SLM | Base | Tuned |
|---|---|---|---|---|
| Qwen3-1.7B (it2, shipped) | 618dd199 | db7fc091 | 0.503 | 0.875 |
| Qwen3-1.7B repeat | 618dd199 | 5824e52d | 0.501 | 0.874 → training noise ≈ ±0.001 (n=2, treat as ≥ ±0.01) |
| **Qwen3-1.7B it3** | 724a1cf5 | 6b874f7a | 0.511 | **0.905** (+0.030 vs it2 → keep 724a1cf5) |
| Qwen3.5-2B | 618dd199 | 2d56f16b | 0.542 | 0.899 |
| **Qwen3-4B-Instruct-2507** | 618dd199 | a44f149a | 0.798 | **0.938** (≥ target) |
| gemma-4-E2B-it | 618dd199 | 6baa3ef9 | – | JOB_FAILURE: CUDA OOM at batch 16 |
| Qwen3.5-4B / gemma-4-E4B-it (first run) | 618dd199 | 29773bde / 2877a32f | – | JOB_FAILURE: CUDA OOM at batch 16; retries 5b8c4223 / fae54d87 still running, no OOM in logs yet |
| Time | Job | Id | Price | Result |
|---|---|---|---|---|
| 11-28 23:46 | retry gemma-4-E2B-it, batch 16→4 (it3/cfg-gemma-4-E2B-it-bs4.yaml) on 618dd199 | f4c2c9cd-e3fa-4450-8468-113cf9dcc852 | $1.54 | running |
| 11-28 23:46 | Qwen3-4B-Instruct-2507 on 724a1cf5 (best data × best student) | ebcae9ee-5862-45d3-bf6d-30b6fff5f487 | $2.65 | running |
| 11-28 23:53 | retries 5b8c4223 / fae54d87 (batch 16) = JOB_FAILURE again → resubmitted with batch 4 (it3/cfg-*-bs4.yaml), $1.54 + $3.08 |  7e731833-c40b-439b-afdf-b7c8c160d76b 544b6456-0f46-41cf-b62b-b90260301008 | $4.62 | running |

### M1 test of the 4B (11-29, MacBook M1 8 GB, llama-cpp-python 0.3.38, Metal, n=15 held-out msgs 2:1 mail:voicemail, warm)
| Model | GGUF | p50 / p95 per message | tok/s | JSON ok |
|---|---|---|---|---|
| Qwen3-1.7B tuned it2 (shipped, empty think block as in app) | 1.11 GB | 2.45 s / 2.7 s | 33 | 15/15 |
| Qwen3-4B-Instruct-2507 base Q4_K_M (unsloth, sha 3605803b…) | 2.50 GB | 5.5 s / 6.0 s | 15 | 15/15 |
Cold first run of the 4B: p50 21.6 s / p95 46 s (page-in from disk). Tuned 4B adapter (a44f149a, LoRA r64 q/v, 106 MB) not yet run locally: converting it to GGUF needs llama.cpp convert_lora_to_gguf.py + torch, install blocked by auto-mode, waiting for user OK.
| 11-29 | result gemma-4-E2B-it batch 4 on 618dd199 | f4c2c9cd-e3fa-4450-8468-113cf9dcc852 | $1.54 | base 0.723 → tuned 0.916 |
| 11-29 | result **Qwen3-4B-Instruct-2507 on 724a1cf5** | ebcae9ee-5862-45d3-bf6d-30b6fff5f487 | $2.65 | base 0.799 → **tuned 0.940** (best; on 618dd199: 0.938 → data gain within noise for the 4B) |
| 11-29 | result Qwen3.5-4B batch 4 on 618dd199 | 7e731833-c40b-439b-afdf-b7c8c160d76b | $1.54 | base 0.791 → tuned 0.937 |
| 11-29 | result gemma-4-E4B-it batch 4 on 618dd199 | 544b6456-0f46-41cf-b62b-b90260301008 | $3.08 | base 0.811 → tuned 0.932 |

### M1 held-out eval (11-29, own eval/ sets, never uploaded; llama.cpp Metal, Q4_K_M, temp 0)
4B = unsloth Qwen3-4B-Instruct-2507-Q4_K_M + LoRA ebcae9ee (convert_lora_to_gguf, f16, runtime lora_path, no think block). 1.7B = shipped sorter-tuned.gguf (it2), empty think block.
| held-out (60: 40 mail + 20 voicemail) | 4B+LoRA | 1.7B it2 |
|---|---|---|
| emergency recall | 11/11 | 10/11 |
| false emergency alarms | 0 | 0 |
| kategorie | 56/60 | 56/60 |
| prioritaet | 52/60 | 49/60 |
| frist exact | 56/60 | 48/60 |
| JSON valid | 60/60 | 60/60 |
| latency p50 / p95 | 5.0–6.0 s / 7.9 s | 2.2–2.3 s / 2.8 s |
Adversarial (20): both 8/8 emergencies, 1 false alarm; kategorie 19 vs 17; prioritaet 15 vs 15.
Eval script: scratchpad eval_4b.py (wraps eval/run_eval.py; runs not written to eval/runs).

## Switch to the 4B sorter (11-29 ~10:50, user decision)
- Shipped sorter = Qwen3-4B-Instruct-2507 Q4_K_M (`app/models/chat-4b.gguf`, unsloth, sha 3605803b…) + LoRA of SLM ebcae9ee (`app/models/sorter-4b-lora.gguf`, f16, 47 MB, sha 019a6868…; copy in models/offlinic-4b-it3-lora-f16.gguf). Built with llama.cpp convert_lora_to_gguf.py (master, 11-29).
- Runtime: one mmap'd 4B shared by chat, base and tuned; LoRA switched per call (app/engine.py _SharedLora; Llama(lora_path=) is avoided because it disables mmap). Prompt without think block (non-hybrid model). OFFLINIC_SORTER=1.7b / setup.sh --small = old 1.7B path.
- Checks on M1 8 GB: app-path tuned output identical to the offline eval 7/7 (also after toggling and chat); tuned-only p50 6.2 s; smoke 18/18; preflight all pass except `deps: venv differs from requirements.lock` (pre-existing, venv untouched); 0 non-localhost sockets.
- Uploaded sorter-4b-lora.gguf to HF ahmetdogn/offlinic-models as offlinic-4b-it3-lora-f16.gguf (commit f40eba61); public URL download verified against the pinned sha256.

### Official held-out eval of the 4B (11-29 ~12:00, eval/run_eval.py, M1 8 GB) → eval/results.md
| | base4b | tuned4b (shipped) |
|---|---|---|
| emergencies held-out · adversarial | 10/11 · 5/8 | **11/11 · 8/8** |
| priority · deadline (held-out) | 77% · 87% | 87% · 93% |
| category · JSON | 92% · 60/60 | 93% · 60/60 |
base4b misses tv03, ad08, ad09, ad10 (all → hoch). Gemini cost rescored with the documented EVAL.md prices. Docs (README, EVAL, QA_DRILL, TECH_STACK, SUBMISSION_TEXTS) updated to the 4B. Distil balance after all runs: $172.12 (~$80 spent in total).
- venv: installed pypdf==6.17.0 (runtime dep from the PDF feature, was missing), removed 26 eval-only packages so the venv equals requirements.lock (reinstall: pip install -r eval/requirements.txt).
- Preflight 11-29 12:05 on the M1: ALL PASS (126 tests, deps match lock, 6 model hashes, smoke 18\/18, 0 non-localhost sockets).
- Demo toggle (11-29 ~12:30): with the 4B no demo message shows an emergency contrast (dm21/dm13/dm26/vm08: base and tuned both notfall). Added demo mail dm31 (new text, max 5-gram Jaccard 0.089 vs every eval/demo case; safety net does not fire): base 4B Termin/hoch → tuned 4B Termin/notfall, 2× each via the app Engine on the M1. VIDEO_SCRIPT, voice-over, captions and eval slide switched to dm31 and the 4B numbers (15/19 → 19/19). Not yet checked on the M2 Pro.

### Held-out eval of the 1.7B it3 (11-29 ~12:45, M1 8 GB, own eval/ sets) — not shipped
SLM 6b874f7a (Qwen3-1.7B on 724a1cf5; distil judge 0.905 vs it2 0.875). Adapter = PEFT LoRA r64 q/v (51 MB F32) → GGUF LoRA f16 (26 MB, own converter with the `gguf` package, no torch), applied at runtime on sorter-base.gguf (Qwen3-1.7B Q4_K_M), empty think block kept. it2 rerun on the same M1 for latency. Runs and results kept in the scratchpad, not in eval/runs (eval/results.md unchanged).
| held-out (60) | 1.7B it2 | 1.7B it3 | 4B it3 (shipped) |
|---|---|---|---|
| emergency recall | 10/11 | 10/11 | 11/11 |
| false emergency alarms | 0/49 | 0/49 | 0/49 |
| kategorie | 56/60 | 57/60 | 56/60 |
| prioritaet | 49/60 | 49/60 | 52/60 |
| frist exact | 48/60 | 52/60 | 56/60 |
| JSON valid (no repair) | 60/60 | 59/60 (te31 repaired) | 60/60 |
| latency p50 / p95 (M1) | 2.9 / 7.1 s | 3.1 / 5.4 s | 5.7 / 8.3 s |
Adversarial (20): both 8/8 emergencies; false alarms it2 1/12 (ad12), it3 2/12 (ad12, ad11); kategorie 17 vs 18, prioritaet 15 vs 16, frist 19 vs 18.
- Both 1.7B still miss te04 (heavy bleeding on anticoagulants → hoch).
- Recommendation (not yet decided): keep it2 as the --small sorter. it3 gains on deadlines (+4) but adds a false alarm and does not fix te04; the app's 1.7B path also expects a merged GGUF, not a LoRA.
