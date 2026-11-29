# Offlinic benchmarks

Newest run on top. All numbers measured on-device, offline.

## Apple M1, 8 GB RAM, macOS 14.5 — 2026-11-29T13:09:04

Models: tuned=`sorter-tuned.gguf`, base=`sorter-base.gguf`, chat=`chat-1.7b.gguf`, whisper=`ggml-small.bin`. Backends: llama.cpp + whisper.cpp with Metal, in-process.

| Metric | Value |
|---|---|
| Sorter latency base/mail (n=30) | p50 2 319 ms · p95 3 199 ms |
| Sorter latency base/voicemail (n=15) | p50 2 237 ms · p95 2 495 ms |
| Sorter latency tuned/mail (n=30) | p50 2 655 ms · p95 5 336 ms |
| Sorter latency tuned/voicemail (n=15) | p50 3 009 ms · p95 5 299 ms |
| Whisper small (de) real-time factor, 10 voicemails, 186 s audio | 0.101 (1 s of audio → 101 ms) |
| Chat answer (n=3) | median 743 ms |
| Engine load incl. warm-up | 6.0 s |
| App start (launch → API up, all models loaded + warmed; OS file cache warm) | 8.7 s |
| Peak RSS, all models loaded | 1.57 GB |

Raw rows: `bench/runs/m1_8gb.jsonl` (also in chDB as `bench_m1_8gb`). Reproduce: `.venv/bin/python bench/run_bench.py --n 30`.

## Apple M2 Pro, 16 GB RAM, macOS 26.6.2 — 2026-11-28T21:41:20

Models: tuned=`sorter-tuned.gguf`, base=`sorter-base.gguf`, chat=`chat-4b.gguf`, whisper=`ggml-small.bin`. Backends: llama.cpp + whisper.cpp with Metal, in-process.

| Metric | Value |
|---|---|
| Sorter latency base/mail (n=30) | p50 935 ms · p95 1 170 ms |
| Sorter latency base/voicemail (n=15) | p50 943 ms · p95 1 076 ms |
| Sorter latency tuned/mail (n=30) | p50 1 138 ms · p95 1 258 ms |
| Sorter latency tuned/voicemail (n=15) | p50 1 074 ms · p95 1 201 ms |
| Whisper small (de) real-time factor, 10 voicemails, 149 s audio | 0.120 (1 s of audio → 120 ms) |
| Chat answer (n=3) | median 1 725 ms |
| Engine load incl. warm-up | 4.8 s |
| App start (launch → API up, all models loaded + warmed; OS file cache warm) | 6.5 s |
| Peak RSS, all models loaded | 6.87 GB |

Raw rows: `bench/runs/m2_pro_16gb.jsonl` (also in chDB as `bench_m2_pro_16gb`). Reproduce: `.venv/bin/python bench/run_bench.py --n 30`.

## Apple M2 Pro, 16 GB RAM, macOS 26.6.2 — 2026-11-28T15:43:28

Models: tuned=`sorter-tuned.gguf` (base weights: fine-tuned GGUF not installed yet), base=`sorter-base.gguf`, chat=`chat-4b.gguf`, whisper=`ggml-small.bin`. Backends: llama.cpp + whisper.cpp with Metal, in-process.

| Metric | Value |
|---|---|
| Sorter latency base/mail (n=30) | p50 1 356 ms · p95 1 670 ms |
| Sorter latency base/voicemail (n=15) | p50 1 306 ms · p95 1 420 ms |
| Sorter latency tuned/mail (n=30) | p50 1 339 ms · p95 1 599 ms |
| Sorter latency tuned/voicemail (n=15) | p50 1 272 ms · p95 1 378 ms |
| Whisper small (de) real-time factor, 6 voicemails, 106 s audio | 0.111 (1 s of audio → 111 ms) |
| Chat answer (n=3) | median 1 961 ms |
| Engine load incl. warm-up | 4.0 s |
| App start (launch → API up, all models loaded + warmed; OS file cache warm) | 4.8 s |
| Peak RSS, all models loaded | 5.97 GB |

Raw rows: `bench/runs/m2_pro_16gb.jsonl` (also in chDB as `bench_m2_pro_16gb`). Reproduce: `.venv/bin/python bench/run_bench.py --n 30`.
