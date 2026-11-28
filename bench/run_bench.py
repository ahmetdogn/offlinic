"""Performance benchmark for Offlinic on this Mac (offline, in-process, same code path as the app).

Measures:
  - model load time per model and app cold-start time (process start -> API ready, models warm)
  - sorter latency per message (base and tuned) over the held-out test messages (timing only;
    accuracy is eval/run_eval.py's job), p50 / p95 / mean, split by channel
  - Whisper real-time factor (transcription seconds / audio seconds) on the demo voicemails
  - chat latency for three questions
  - peak RSS of the process with every model loaded

Writes bench/runs/<run>.jsonl (one row per measurement; the app loads it into chDB as table
bench_<run> at startup) and prepends a summary section to bench/results.md.

    .venv/bin/python bench/run_bench.py [--n 30] [--run m2pro_16gb]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import platform
import re
import resource
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402  (offline env first)
from app.engine import Engine, audio_duration_s  # noqa: E402


def pct(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def machine() -> dict:
    def sysctl(k):
        return subprocess.run(["sysctl", "-n", k], capture_output=True, text=True).stdout.strip()
    return {"cpu": sysctl("machdep.cpu.brand_string"), "ram_gb": round(int(sysctl("hw.memsize")) / 2**30),
            "macos": platform.mac_ver()[0], "python": platform.python_version()}


def load_messages(n: int) -> list[dict]:
    rows = []
    for f in sorted((ROOT / "eval").glob("testset_*.jsonl")):
        rows += [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
    if not rows:  # fall back to the training seeds (timing only, so leakage is irrelevant here)
        for f in sorted((ROOT / "data").glob("seeds_*.jsonl")):
            rows += [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
    mails = [r for r in rows if r.get("kanal") == "mail"][: n]
    vms = [r for r in rows if r.get("kanal") == "voicemail"][: max(5, n // 2)]
    return mails + vms


def cold_start() -> float | None:
    """Seconds from process launch to OFFLINIC_READY (API up, all models loaded and warmed)."""
    import os
    import tempfile

    tmp = Path(tempfile.mkdtemp(prefix="offlinic-bench-"))
    env = {**os.environ, "OFFLINIC_DATA_DIR": str(tmp / "var"), "OFFLINIC_INBOX_DIR": str(tmp / "inbox"),
           "OFFLINIC_LOG": "WARNING", "OFFLINIC_KEYCHAIN": "0",
           "OFFLINIC_ALLOW_FILE_KEY": "1"}
    t0 = time.perf_counter()
    p = subprocess.Popen([sys.executable, "-m", "app.main", "--headless", "--no-seed"], cwd=ROOT, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        for line in p.stdout:  # type: ignore[union-attr]
            if line.startswith("OFFLINIC_READY"):
                return round(time.perf_counter() - t0, 2)
    finally:
        p.terminate()
        p.wait(10)
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30, help="emails per model (voicemails: n/2)")
    ap.add_argument("--run", default=None)
    ap.add_argument("--no-cold-start", action="store_true")
    args = ap.parse_args()

    m = machine()
    run = args.run or re.sub(r"[^a-z0-9]+", "_", f"{m['cpu'].replace('Apple ', '')}_{m['ram_gb']}gb".lower())
    stamp = dt.datetime.now().replace(microsecond=0).isoformat()
    rows: list[dict] = []

    def row(metric: str, value: float, unit: str, **kw):
        rows.append({"run": run, "ts": stamp, "cpu": m["cpu"], "ram_gb": m["ram_gb"], "metric": metric,
                     "value": round(value, 3), "unit": unit, **kw})

    print(f"bench run {run} on {m}")
    # Cold start first, while no other process holds the models in memory.
    cs = None if args.no_cold_start else cold_start()
    if cs is not None:
        print(f"app cold start {cs} s")
    eng = Engine()
    t0 = time.perf_counter()
    eng.load()
    load_total = time.perf_counter() - t0
    st = eng.status()
    if st["mock_aktiv"]:
        print("WARNING: some models are mocked:", {k: v["backend"] for k, v in st.items() if isinstance(v, dict)})
    for name in ("tuned", "base", "chat"):
        if st[name]["ladezeit_s"] is not None:
            row("model_load_s", st[name]["ladezeit_s"], "s", modell=name, datei=st[name]["datei"])
    row("engine_load_incl_warmup_s", load_total, "s")

    # ---------------------------------------------------------------- sorter latency
    msgs = load_messages(args.n)
    summary: dict[str, dict] = {}
    for model in ("base", "tuned"):
        if model == "tuned" and eng.tuned_is_base:
            print("note: tuned == base weights (fine-tuned GGUF not installed); measuring anyway")
        for msg in msgs:
            mail = {k: msg.get(k) for k in ("kanal", "absender", "betreff", "text", "eingang")}
            r = eng.classify(mail, model)  # type: ignore[arg-type]
            row("classify_ms", r["latenz_ms"], "ms", modell=model, kanal=mail["kanal"],
                parse_status=r["parse_status"], chars=len(mail["text"] or ""), backend=r["backend"],
                fall_id=msg.get("id"))
        for kanal in ("mail", "voicemail"):
            xs = [x["value"] for x in rows if x["metric"] == "classify_ms" and x["modell"] == model
                  and x["kanal"] == kanal]
            if xs:
                summary[f"{model}/{kanal}"] = {"n": len(xs), "p50": pct(xs, .5), "p95": pct(xs, .95),
                                               "mean": statistics.mean(xs)}
                print(f"classify {model:5s} {kanal:9s} n={len(xs):3d} p50={pct(xs, .5):6.0f} ms "
                      f"p95={pct(xs, .95):6.0f} ms")

    # ---------------------------------------------------------------- whisper RTF
    rtfs = []
    for wav in sorted((config.DEMO_DIR / "voicemails").glob("*.wav")):
        dur = audio_duration_s(wav)
        t0 = time.perf_counter()
        text = eng.transcribe(wav)
        sec = time.perf_counter() - t0
        rtfs.append((sec, dur))
        row("whisper_s", sec, "s", audio_s=round(dur, 2), rtf=round(sec / dur, 3) if dur else None,
            datei=wav.name, transkript=text[:200])
        print(f"whisper {wav.name[:40]:40s} {dur:5.1f}s audio -> {sec:5.2f}s (RTF {sec / dur:.3f})")
    if rtfs:
        row("whisper_rtf_overall", sum(s for s, _ in rtfs) / sum(d for _, d in rtfs), "x")

    # ---------------------------------------------------------------- chat
    chat_ms = []
    if msgs:
        demo = {k: msgs[0].get(k) for k in ("kanal", "absender", "betreff", "text", "eingang")}
        for q in ("Was möchte die Person?", "Welche Telefonnummer wird genannt?", "Ist das dringend?"):
            t0 = time.perf_counter()
            eng.chat(demo, q)
            chat_ms.append((time.perf_counter() - t0) * 1000)
            row("chat_ms", chat_ms[-1], "ms", frage=q)

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**30  # bytes on macOS
    row("peak_rss_gb", peak, "GB", note="all models loaded; Metal buffers are unified memory")
    if cs is not None:
        row("app_cold_start_s", cs, "s", note="process launch -> API up, models loaded + warmed")

    # ---------------------------------------------------------------- write
    out_dir = ROOT / "bench" / "runs"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{run}.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")

    def f(x):
        return f"{x:,.0f}".replace(",", " ")

    md = [f"## {m['cpu']}, {m['ram_gb']} GB RAM, macOS {m['macos']} — {stamp}", "",
          f"Models: tuned=`{st['tuned']['datei']}`{' (base weights: fine-tuned GGUF not installed yet)' if eng.tuned_is_base else ''}, "
          f"base=`{st['base']['datei']}`, chat=`{st['chat']['datei']}`, whisper=`{st['whisper']['datei']}`. "
          f"Backends: llama.cpp + whisper.cpp with Metal, in-process.", "",
          "| Metric | Value |", "|---|---|"]
    for k, v in summary.items():
        md.append(f"| Sorter latency {k} (n={v['n']}) | p50 {f(v['p50'])} ms · p95 {f(v['p95'])} ms |")
    if rtfs:
        tot_s, tot_d = sum(s for s, _ in rtfs), sum(d for _, d in rtfs)
        md.append(f"| Whisper small (de) real-time factor, {len(rtfs)} voicemails, {tot_d:.0f} s audio | "
                  f"{tot_s / tot_d:.3f} (1 s of audio → {tot_s / tot_d * 1000:.0f} ms) |")
    if chat_ms:
        md.append(f"| Chat answer (n={len(chat_ms)}) | median {f(statistics.median(chat_ms))} ms |")
    md.append(f"| Engine load incl. warm-up | {load_total:.1f} s |")
    if cs is not None:
        md.append(f"| App start (launch → API up, all models loaded + warmed; OS file cache warm) | {cs:.1f} s |")
    md.append(f"| Peak RSS, all models loaded | {peak:.2f} GB |")
    md += ["", f"Raw rows: `bench/runs/{run}.jsonl` (also in chDB as `bench_{run}`). "
           f"Reproduce: `.venv/bin/python bench/run_bench.py --n {args.n}`.", ""]
    res = ROOT / "bench" / "results.md"
    head = "# Offlinic benchmarks\n\nNewest run on top. All numbers measured on-device, offline.\n\n"
    old = res.read_text().split("\n", 4)[-1] if res.exists() else ""
    old = old[old.find("## "):] if "## " in old else ""
    res.write_text(head + "\n".join(md) + "\n" + old)
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
