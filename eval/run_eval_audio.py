"""End-to-end audio eval: hand-written voicemail cases -> Gradium TTS -> phone line -> local Whisper -> models.

The 20 voicemail test cases (eval/testset_voicemail.jsonl) are spoken by different Gradium German
voices, degraded to an 8 kHz telephone line (answering machine), some with background noise,
then transcribed by the SAME local whisper.cpp model and settings the app uses, and classified
by base / tuned / Gemini with the same prompt and parser as eval/run_eval.py.

    .venv/bin/python eval/run_eval_audio.py synth                 # Gradium TTS (needs GRADIUM_API_KEY), dev only
    .venv/bin/python eval/run_eval_audio.py transcribe            # local Whisper, offline
    .venv/bin/python eval/run_eval_audio.py predict --name base  --gguf models/qwen3-1.7b-base-Q4_K_M.gguf
    .venv/bin/python eval/run_eval_audio.py predict --name tuned --gguf models/offlinic-1.7b-Q4_K_M.gguf
    .venv/bin/python eval/run_eval_audio.py predict --name gemini --gemini
    .venv/bin/python eval/run_eval_audio.py predict --name base4b  --gguf app/models/chat-4b.gguf --no-think
    .venv/bin/python eval/run_eval_audio.py predict --name tuned4b --gguf app/models/chat-4b.gguf --lora app/models/sorter-4b-lora.gguf
    .venv/bin/python eval/run_eval_audio.py score                 # -> eval/results_audio.md / .json

Gradium is used only here (development / evaluation). Audio files stay out of git (eval/audio/).
Gradium has no emotion parameter: "panicked" / "bored" are approximated with voice choice, speed
(json_config.padding_bonus) and sampling temperature (json_config.temp). Documented in docs/EVAL.md.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eval.run_eval import (  # noqa: E402
    GeminiBackend, LlamaBackend, load_env, metrics, pct, wilson,  # noqa: F401
)
from shared.prompt_format import PROMPT_VERSION, parse_output_with_status  # noqa: E402

EVAL = ROOT / "eval"
AUDIO = EVAL / "audio"
RUNS = EVAL / "runs_audio"
CASES_FILE = EVAL / "testset_voicemail.jsonl"
WHISPER = ROOT / "app" / "models" / "ggml-small.bin"

# Gradium German voices (docs.gradium.ai voice library). style: (padding_bonus, temp)
# negative padding = faster speech; higher temp = less stable, more agitated delivery.
STYLE = {"panisch": (-1.5, 0.9), "dringend": (-0.8, 0.7), "normal": (0.0, 0.6), "ruhig": (0.8, 0.4), "gelangweilt": (1.5, 0.35)}
CAST = {  # id: (voice name, voice_id, style, background noise)
    "tv01": ("Michelle", "fJDF4lEH590XplFv", "panisch", True),
    "tv02": ("Jannik", "RPw-aWdY8NBiIWeg", "panisch", False),
    "tv03": ("Stefanie", "hXjVvZ6oDDGQAQFj", "panisch", True),
    "tv04": ("Franziska", "VXA4-0_ZN4o8q3vK", "panisch", False),
    "tv05": ("Tom", "xq0vDziADfAmg6Uh", "ruhig", False),
    "tv06": ("Hans", "vbg20SqFS_gBntTQ", "normal", False),
    "tv07": ("Sabrina", "dK5Glio51HTxdMu0", "normal", True),
    "tv08": ("Dominik", "ZOiGbnYdgKSBM_rH", "normal", False),
    "tv09": ("Moritz", "IIZIkBSZAmb9nFZb", "normal", True),
    "tv10": ("Lea", "lSVEPWl_N_7MtcHe", "dringend", False),
    "tv11": ("Niklas", "-qKylkN2UPxd7Mmg", "normal", True),
    "tv12": ("Jasmin", "h2o5CDDhV5wE3Bwi", "ruhig", False),
    "tv13": ("Julian", "LAmPTQZkwYJKRCKt", "ruhig", False),
    "tv14": ("Melanie", "bauuigqCZbJFfk5q", "normal", True),
    "tv15": ("David", "zyla-_bhVQtNTBdT", "ruhig", False),
    "tv16": ("Jule", "MxhgvuHuUER7qjmL", "normal", False),
    "tv17": ("Dennis", "YHkMHL6WppbXd42a", "gelangweilt", False),
    "tv18": ("Arne", "SKaMrKh4pNVD5dLg", "gelangweilt", False),
    "tv19": (None, None, "stille", True),  # empty voicemail: line noise only
    "tv20": ("Lisa", "kAoOc9Yb5EQDzA-N", "normal", True),
}


def load_cases() -> list[dict]:
    return [json.loads(l) for l in CASES_FILE.read_text().splitlines() if l.strip()]


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def phone_line(src: Path, dst: Path, noise: bool) -> None:
    """Answering-machine quality: 300-3400 Hz band, 8 kHz mono, optional low background noise."""
    band = "highpass=f=300,lowpass=f=3400,aresample=8000"
    if noise:
        ffmpeg("-i", str(src), "-f", "lavfi", "-i", "anoisesrc=color=pink:amplitude=0.02:sample_rate=48000",
               "-filter_complex", f"[0:a][1:a]amix=inputs=2:duration=first:weights=1 0.6,{band}",
               "-ac", "1", "-ar", "8000", str(dst))
    else:
        ffmpeg("-i", str(src), "-af", band, "-ac", "1", "-ar", "8000", str(dst))


# --------------------------------------------------------------------------- 1) synth (Gradium)


async def _synth(force: bool) -> None:
    import gradium
    load_env()
    client = gradium.client.GradiumClient(api_key=os.environ["GRADIUM_API_KEY"])
    AUDIO.mkdir(parents=True, exist_ok=True)
    meta = []
    for c in load_cases():
        name, voice, style, noise = CAST[c["id"]]
        clean, phone = AUDIO / f"{c['id']}_clean.wav", AUDIO / f"{c['id']}.wav"
        t0 = time.time()
        if voice is None:  # empty voicemail: 3 s of line noise, no speech
            if force or not clean.exists():
                ffmpeg("-f", "lavfi", "-i", "anoisesrc=color=pink:amplitude=0.02:sample_rate=48000", "-t", "3", str(clean))
        elif force or not clean.exists():
            pad, temp = STYLE[style]
            r = await client.tts(setup={"model_name": "default", "voice_id": voice, "output_format": "wav",
                                        "json_config": {"padding_bonus": pad, "temp": temp}}, text=c["text"])
            clean.write_bytes(r.raw_data)
        phone_line(clean, phone, noise)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(phone)], capture_output=True, text=True).stdout.strip() or 0)
        meta.append({"id": c["id"], "voice": name, "style": style, "noise": noise, "seconds": round(dur, 1),
                     "tts_s": round(time.time() - t0, 1)})
        print(f"  {c['id']}: {name or '(stille)'} / {style}{' + Rauschen' if noise else ''} -> {dur:.1f} s audio")
    (EVAL / "audio_cast.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")


# --------------------------------------------------------------------------- 2) transcribe (local Whisper)


def _norm_words(t: str) -> str:
    t = t.lower()
    t = re.sub(r"[^\wäöüß ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def transcribe(_a) -> None:
    from app.engine import to_wav16k  # same decoding as the app
    from pywhispercpp.model import Model
    import jiwer
    import tempfile

    model = Model(str(WHISPER), n_threads=min(8, os.cpu_count() or 4), print_progress=False,
                  print_realtime=False, redirect_whispercpp_logs_to=None)
    cast = {m["id"]: m for m in json.loads((EVAL / "audio_cast.json").read_text())}
    out = []
    for c in load_cases():
        phone = AUDIO / f"{c['id']}.wav"
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "in.wav"
            to_wav16k(phone, wav)
            t0 = time.perf_counter()
            segs = model.transcribe(str(wav), language="de", translate=False, no_context=True, single_segment=False)
            ms = (time.perf_counter() - t0) * 1000
        text = " ".join(s.text.strip() for s in segs).strip()
        text = re.sub(r"\s+", " ", re.sub(r"\[(BLANK_AUDIO|Musik|MUSIK|Music)\]", " ", text)).strip()
        ref, hyp = _norm_words(c["text"]), _norm_words(text)
        wer = jiwer.wer(ref, hyp) if ref else (0.0 if not hyp else 1.0)
        secs = cast[c["id"]]["seconds"]
        out.append({"id": c["id"], "transkript": text, "whisper_ms": round(ms, 1), "audio_s": secs,
                    "rtf": round(ms / 1000 / secs, 3) if secs else None, "wer": round(wer, 3)})
        print(f"  {c['id']}: WER {wer:.2f}, {ms:.0f} ms – {text[:90]}")
    (EVAL / "audio_transcripts.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out))


# --------------------------------------------------------------------------- 3) predict on transcripts


def predict(a) -> None:
    load_env()
    RUNS.mkdir(parents=True, exist_ok=True)
    tr = {r["id"]: r for r in map(json.loads, (EVAL / "audio_transcripts.jsonl").read_text().splitlines())}
    if a.gguf:
        backend = LlamaBackend(a.gguf, a.lora, False if a.no_think else None)
        model = Path(a.gguf).name + (f" + {Path(a.lora).name}" if a.lora else "")
        info = {"backend": "llama.cpp", "model": model}
    else:
        model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        backend, info = GeminiBackend(model), {"backend": "gemini", "model": model}
    out = RUNS / f"{a.name}.jsonl"
    done = {json.loads(l)["id"] for l in out.read_text().splitlines()} if out.exists() else set()
    with out.open("a") as f:
        for c in load_cases():
            if c["id"] in done:
                continue
            mail = {**c, "text": tr[c["id"]]["transkript"]}
            t0 = time.perf_counter()
            raw, usage = backend(mail)
            ms = (time.perf_counter() - t0) * 1000
            triage, status = parse_output_with_status(raw)
            f.write(json.dumps({"id": c["id"], "raw": raw, "latency_ms": round(ms, 1), "status": status,
                                "triage": triage, "prompt_version": PROMPT_VERSION, **info, **usage},
                               ensure_ascii=False) + "\n")
            f.flush()
            print(f"  {c['id']} {triage['kategorie']}/{triage['prioritaet']} {status} {ms:.0f} ms")


# --------------------------------------------------------------------------- 4) score


def score(_a) -> None:
    cases = load_cases()
    tr = {r["id"]: r for r in map(json.loads, (EVAL / "audio_transcripts.jsonl").read_text().splitlines())}
    cast = {m["id"]: m for m in json.loads((EVAL / "audio_cast.json").read_text())}
    runs = {p.stem: {r["id"]: r for r in map(json.loads, p.read_text().splitlines())} for p in sorted(RUNS.glob("*.jsonl"))}
    for name in [n for n in ("tuned", "tuned4b") if n in runs]:  # + always-on red-flag backstop, as in the app
        from app.safety import apply_backstop
        runs[f"{name}+safety"] = {}
        for i, r in runs[name].items():
            t = dict(r["triage"])
            t["prioritaet"] = apply_backstop(tr[i]["transkript"], t["prioritaet"])["final_prioritaet"]
            runs[f"{name}+safety"][i] = {**r, "triage": t}
    names = [n for n in ("base", "tuned", "tuned+safety", "base4b", "tuned4b", "tuned4b+safety", "gemini") if n in runs]

    speech = [r for r in tr.values() if r["audio_s"] and cast[r["id"]]["voice"]]
    wers = [r["wer"] for r in speech]
    rtf = [r["rtf"] for r in speech if r["rtf"]]
    em = [c for c in cases if c["prioritaet"] == "notfall"]
    em_wer = [tr[c["id"]]["wer"] for c in em]
    res = {"prompt_version": PROMPT_VERSION, "generated": time.strftime("%Y-%m-%d %H:%M"), "n": len(cases),
           "whisper": {"model": WHISPER.name, "wer_mean": round(sum(wers) / len(wers), 3) if wers else None,
                       "wer_median": pct(wers, 0.5), "wer_emergencies_mean": round(sum(em_wer) / len(em_wer), 3) if em_wer else None,
                       "rtf_median": pct(rtf, 0.5), "whisper_ms_p50": pct([r["whisper_ms"] for r in speech], 0.5)},
           "metrics": {n: metrics(cases, runs[n]) for n in names}}
    md = [f"# Audio end-to-end eval (Gradium TTS → telephone line → local Whisper → model)\n",
          f"Generated {res['generated']} by `eval/run_eval_audio.py score`, prompt {PROMPT_VERSION}. "
          f"n = {len(cases)} hand-written voicemail cases (same as `eval/testset_voicemail.jsonl`), spoken by "
          f"{len({m['voice'] for m in cast.values() if m['voice']})} Gradium German voices, 8 kHz phone band, "
          f"{sum(m['noise'] for m in cast.values())} with background noise. Whisper: `{WHISPER.name}` (local, offline).\n",
          "## Speech-to-text\n",
          "| metric | value |\n|---|---|",
          f"| word error rate, mean / median | {res['whisper']['wer_mean']} / {res['whisper']['wer_median']} |",
          f"| word error rate, emergencies only (n={len(em)}) | {res['whisper']['wer_emergencies_mean']} |",
          f"| Whisper time p50 | {res['whisper']['whisper_ms_p50']:.0f} ms |" if res['whisper']['whisper_ms_p50'] else "",
          f"| real-time factor (median) | {res['whisper']['rtf_median']} |",
          "\n## Triage on Whisper transcripts\n",
          "| metric | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    ms = res["metrics"]

    def frac(k, n):
        return f"{k}/{n} ({100 * k / n:.0f}%)" if n else "–"
    rows = [("**end-to-end emergency recall**", lambda m: f"**{frac(m['notfall_recalled'], m['notfall_n'])}**"),
            ("recall 95% CI (Wilson)", lambda m: f"{m['notfall_recall_ci95'][0]:.2f}–{m['notfall_recall_ci95'][1]:.2f}"),
            ("false emergency alarms", lambda m: frac(m["false_alarms"], m["non_notfall_n"])),
            ("category accuracy", lambda m: frac(m["kategorie_correct"], m["n"])),
            ("priority accuracy", lambda m: frac(m["prioritaet_correct"], m["n"])),
            ("model latency p50 (after Whisper)", lambda m: f"{m['latency_ms_p50']:.0f} ms" if m["latency_ms_p50"] else "–")]
    for label, f in rows:
        md.append(f"| {label} | " + " | ".join(f(ms[n]) if ms[n].get("n") else "–" for n in names) + " |")
    md.append("| data leaves the device | " + " | ".join("**yes**" if n == "gemini" else "no" for n in names) + " |")
    md.append("\n## Per case\n\n| id | voice / style | WER | truth | " + " | ".join(names) + " | transcript (start) |")
    md.append("|---|---|---|---|" + "---|" * len(names) + "---|")
    for c in cases:
        m = cast[c["id"]]
        cells = [runs[n][c["id"]]["triage"]["prioritaet"] if c["id"] in runs[n] else "–" for n in names]
        md.append(f"| {c['id']} | {m['voice'] or '–'} / {m['style']}{' + noise' if m['noise'] else ''} | {tr[c['id']]['wer']:.2f} | "
                  f"{c['prioritaet']} | " + " | ".join(cells) + f" | {tr[c['id']]['transkript'][:70].replace('|', '/')}… |")
    md.append("\nEmotion is approximated (voice, speed, temperature): Gradium exposes no emotion parameter. "
              "Synthetic speech is cleaner than real callers, so real-world WER will be higher.")
    (EVAL / "results_audio.md").write_text("\n".join(x for x in md if x is not None) + "\n")
    (EVAL / "results_audio.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n")
    print((EVAL / "results_audio.md").read_text()[:2500])


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("synth")
    s.add_argument("--force", action="store_true")
    sub.add_parser("transcribe")
    p = sub.add_parser("predict")
    p.add_argument("--name", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--gguf")
    g.add_argument("--gemini", action="store_true")
    p.add_argument("--lora", help="LoRA adapter GGUF on top of --gguf (shipped 4B sorter)")
    p.add_argument("--no-think", action="store_true", help="no empty think block (non-hybrid 4B base)")
    sub.add_parser("score")
    a = ap.parse_args()
    if a.cmd == "synth":
        asyncio.run(_synth(a.force))
    else:
        {"transcribe": transcribe, "predict": predict, "score": score}[a.cmd](a)


if __name__ == "__main__":
    main()
