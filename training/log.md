# distil labs run log – Offlinic

Phase: 3 (test set) · Backend: CLI (distil 0.43.0) · Budget: $200 credits · Entry: C (task + seed rows, no real data)

## Setup / agreements
- Task: triage German practice messages (email + voicemail transcript) → JSON {kategorie, prioritaet, aktion, frist, zusammenfassung}.
- task_description = `shared/prompt_format.SYSTEM_PROMPT` (PROMPT_VERSION v1). Built by `training/build_dataset.py`.
- Teacher + judge: zai.glm-5.3-low-thinking. Students: Qwen3-1.7B (main), Qwen3-0.6B (fast) in parallel.
- Metric: llm-as-a-judge, 5-criteria rubric (kategorie, prioritaet, aktion, frist, zusammenfassung).
- Platform test split = teacher-generated (128 rows). **Separate** from our own held-out set in `eval/` (never uploaded).
- Skipped for speed (hackathon guide): blind review of smokes, memory smoke before training.

## Lineage
| Dataset | Parent | How | Rows (train/test) |
|---|---|---|---|
| a0233abf-e0c9-4a1c-8a05-83c4a16c7f6c | – | upload offlinic-v1 (57 hand-written seeds: 32 email, 25 voicemail) | 57 / 0 |
| 26f155df-fab6-406f-95cc-3525fa3e5cf2 | a0233abf | generate-synthetic-data-test, target 128 | 57 / 142 |
| 4c6043d4-715a-4ad4-9ef1-1565e3df6712 | 26f155df | test gap top-up, target 32 (config_test_gap.yaml: insurer/KV/pharma/spam/injection only, email 2:1) | 57 / ~174 |

## Ledger
| Time | Job | Id | Price | Result |
|---|---|---|---|---|
| 11-28 15:35 | test-set generation (128) | 26f155df | $0.39 (dry run) | JOB_SUCCESS, 142 rows (validator ~90% accept) |
| 11-28 15:50 | teacher eval run 1 | d9d1f6ca-7222-43bb-bba7-00fb506d6eb8 | $1.88 | running |
| 11-28 15:50 | teacher eval run 2 | 2dfb1c68-8b9d-444b-92ff-0b8210989977 | $1.88 | running |
| 11-28 16:00 | test gap top-up (32) | 4c6043d4 | $0.64 | running. Reason: 142-row test had 0 Pharma, 3 Spam, 3 KV, 4 Kasse, voicemail notfall 36/72 (found by peer session review) |

Decision: evals d9d1f6ca/2dfb1c68 = round 1 (prompt check on 142 rows). Final noise + target come from 2 new evals on 4c6043d4; test set frozen after that.
