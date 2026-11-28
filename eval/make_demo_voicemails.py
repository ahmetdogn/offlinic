"""Demo voicemails 07-10: hand-written scripts -> Gradium TTS -> telephone line -> app/demo/voicemails/.

These scripts (app/demo/voicemail_scripts.jsonl) are written for the demo only. They are NOT
held-out test cases and NOT training data, so showing them on stage leaks nothing about the eval.
`check` refuses to synthesize if a script is a near duplicate (character 5-gram Jaccard > 0.5,
same rule as eval/check_eval.py) of any test case, seed or downloaded training row.

    .venv/bin/python eval/make_demo_voicemails.py check
    .venv/bin/python eval/make_demo_voicemails.py synth     # needs GRADIUM_API_KEY in .env (dev only)

Gradium is used only here, at development time. The app plays the resulting WAV files offline.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from eval.check_eval import SEED_FILES, TEST_FILES, grams, load  # noqa: E402
from eval.run_eval import load_env  # noqa: E402
from eval.run_eval_audio import STYLE, phone_line  # noqa: E402

SCRIPTS = ROOT / "app" / "demo" / "voicemail_scripts.jsonl"
OUT = ROOT / "app" / "demo" / "voicemails"
TMP = ROOT / "eval" / "audio" / "demo"  # clean TTS output, git-ignored


def _corpus() -> list[tuple[str, str]]:
    rows = [(p.name, r["text"]) for p in TEST_FILES + SEED_FILES for r in load(p)]
    for f in (ROOT / "training" / "downloads").glob("*/train.jsonl"):
        rows += [(f.name, r["messages"][0]["content"]) for r in load(f)]
    return rows


def check() -> bool:
    corpus = [(src, grams(t)) for src, t in _corpus()]
    ok = True
    for s in load(SCRIPTS):
        g = grams(s["text"])
        best = max((len(g & c) / len(g | c), src) for src, c in corpus)
        dup = best[0] > 0.5
        ok &= not dup
        print(f"{'FAIL' if dup else 'PASS'}  demo {s['nr']}: max 5-gram Jaccard {best[0]:.2f} ({best[1]}) vs {len(corpus)} texts")
    return ok


async def synth() -> None:
    import gradium
    load_env()
    client = gradium.client.GradiumClient(api_key=os.environ["GRADIUM_API_KEY"])
    TMP.mkdir(parents=True, exist_ok=True)
    for s in load(SCRIPTS):
        pad, temp = STYLE[s["style"]]
        r = await client.tts(setup={"model_name": "default", "voice_id": s["voice_id"], "output_format": "wav",
                                    "json_config": {"padding_bonus": pad, "temp": temp}}, text=s["text"])
        clean = TMP / f"{s['nr']}_clean.wav"
        clean.write_bytes(r.raw_data)
        dst = OUT / f"{s['nr']}_{s['anrufer']}_gradium_{s['slug']}.wav"
        phone_line(clean, dst, s["noise"])
        print(f"  {dst.name}: {s['voice']} / {s['style']}{' + noise' if s['noise'] else ''}")


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if not check():
        sys.exit("near duplicate of eval/train data: rewrite the script first")
    if cmd == "synth":
        asyncio.run(synth())


if __name__ == "__main__":
    main()
