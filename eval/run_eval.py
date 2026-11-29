"""Evaluate base model, tuned model and Gemini on the hand-written held-out sets.

Every model gets the SAME prompt (shared.prompt_format.build_messages / render_qwen3_prompt) and
the SAME parser (parse_output_with_status), temperature 0, seed 42.

    # 1) predict (raw outputs are cached in eval/runs/<name>.jsonl; reruns skip finished ids)
    .venv/bin/python eval/run_eval.py predict --name base  --gguf models/qwen3-1.7b-base-Q4_K_M.gguf
    .venv/bin/python eval/run_eval.py predict --name tuned --gguf models/offlinic-1.7b-Q4_K_M.gguf
    .venv/bin/python eval/run_eval.py predict --name gemini --gemini      # needs GEMINI_API_KEY in .env
    .venv/bin/python eval/run_eval.py predict --name rules --rules        # regex safety net only
    # shipped 4B sorter (Qwen3-4B-Instruct-2507 + distil labs LoRA, iteration 3) and its base, same prompt
    .venv/bin/python eval/run_eval.py predict --name base4b  --gguf app/models/chat-4b.gguf --no-think
    .venv/bin/python eval/run_eval.py predict --name tuned4b --gguf app/models/chat-4b.gguf --lora app/models/sorter-4b-lora.gguf
    # 2) score -> eval/results.md, eval/results.json (for chDB), eval/wins.md
    .venv/bin/python eval/run_eval.py score [--judge]                     # --judge: Gemini rates summaries 1-5

Gemini is used only here (development / evaluation), never in the app.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.prompt_format import (  # noqa: E402
    GENERATION_KWARGS, PROMPT_VERSION, SYSTEM_PROMPT, build_prompt, parse_output_with_status,
    render_qwen3_prompt,
)

EVAL = ROOT / "eval"
RUNS = EVAL / "runs"
SETS = {
    "email": EVAL / "testset_email.jsonl",
    "voicemail": EVAL / "testset_voicemail.jsonl",
    "adversarial": EVAL / "adversarial.jsonl",
}
ORDER = ["base", "tuned", "tuned+safety", "base4b", "tuned4b", "tuned4b+safety", "gemini", "rules"]


def load_env() -> None:
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def load_cases() -> list[dict]:
    cases = []
    for split, p in SETS.items():
        for line in p.read_text().splitlines():
            if line.strip():
                c = json.loads(line)
                c["split"] = split
                cases.append(c)
    return cases


def safety_text(c: dict) -> str:
    return f"{c.get('betreff') or ''}\n{c.get('text') or ''}"


# --------------------------------------------------------------------------- backends


class LlamaBackend:
    """Local GGUF via llama.cpp. `lora`: a distil labs LoRA adapter on top of `gguf` (the shipped 4B
    sorter = Qwen3-4B-Instruct-2507 + sorter-4b-lora.gguf). `think=False` drops the empty think block,
    as app/engine.py does for the non-hybrid 4B; it defaults to False whenever a LoRA is given."""

    def __init__(self, gguf: str, lora: str | None = None, think: bool | None = None):
        from llama_cpp import Llama  # imported lazily: only needed for local models
        kw = {"lora_path": lora} if lora else {}
        self.llm = Llama(model_path=gguf, n_ctx=4096, n_gpu_layers=-1, seed=42, verbose=False, **kw)
        self.think = (lora is None) if think is None else think

    def prompt(self, c: dict) -> str:
        p = render_qwen3_prompt(c)
        return p if self.think else p.removesuffix("<think>\n\n</think>\n\n")

    def __call__(self, c: dict) -> tuple[str, dict]:
        out = self.llm.create_completion(prompt=self.prompt(c), stop=["<|im_end|>"], **GENERATION_KWARGS)
        u = out.get("usage", {})
        return out["choices"][0]["text"], {"in_tokens": u.get("prompt_tokens"), "out_tokens": u.get("completion_tokens")}


class GeminiBackend:
    def __init__(self, model: str):
        from google import genai
        from google.genai import types
        self.client, self.types, self.model = genai.Client(api_key=os.environ["GEMINI_API_KEY"]), types, model

    def __call__(self, c: dict) -> tuple[str, dict]:
        cfg = self.types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0.0, seed=42,
                                               max_output_tokens=8192)  # Gemini 3.x thinks inside this budget
        for attempt in range(4):
            try:
                r = self.client.models.generate_content(model=self.model, contents=build_prompt(c), config=cfg)
                m = r.usage_metadata
                return r.text or "", {"in_tokens": getattr(m, "prompt_token_count", None),
                                      "out_tokens": getattr(m, "candidates_token_count", None)}
            except Exception as e:  # rate limits on the shared hackathon key: back off and retry
                if attempt == 3:
                    raise
                print(f"  gemini retry {attempt + 1}: {e}", file=sys.stderr)
                time.sleep(5 * (attempt + 1))
        raise RuntimeError("unreachable")

    def judge(self, prompt: str) -> str:
        """Plain prompt WITHOUT the triage system prompt / build_prompt wrapper (used by --judge)."""
        cfg = self.types.GenerateContentConfig(temperature=0.0, seed=42, max_output_tokens=2048)
        for attempt in range(4):
            try:
                return self.client.models.generate_content(model=self.model, contents=prompt, config=cfg).text or ""
            except Exception as e:
                if attempt == 3:
                    raise
                print(f"  gemini judge retry {attempt + 1}: {e}", file=sys.stderr)
                time.sleep(5 * (attempt + 1))
        raise RuntimeError("unreachable")


def parse_judge_score(raw: str) -> int | None:
    """The judge must answer with one digit 1-5. Anything else (e.g. triage JSON) is not a score."""
    s = raw.strip().strip("*`. ")
    return int(s) if s in {"1", "2", "3", "4", "5"} else None


class RulesBackend:
    """Regex safety net alone (app/safety.py): the 'why not just rules?' baseline for priority."""

    def __init__(self):
        from app.safety import red_flags
        self.red_flags = red_flags

    def __call__(self, c: dict) -> tuple[str, dict]:
        hit = bool(self.red_flags(safety_text(c)))
        return json.dumps({"kategorie": "unklar", "prioritaet": "notfall" if hit else "mittel", "aktion": None,
                           "frist": None, "zusammenfassung": ""}), {}


def predict(a) -> None:
    load_env()
    RUNS.mkdir(parents=True, exist_ok=True)
    if a.gguf:
        backend = LlamaBackend(a.gguf, a.lora, False if a.no_think else None)
        model = Path(a.gguf).name + (f" + {Path(a.lora).name}" if a.lora else "")
        info = {"backend": "llama.cpp", "model": model}
    elif a.gemini:
        model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        backend, info = GeminiBackend(model), {"backend": "gemini", "model": model}
    elif a.rules:
        backend, info = RulesBackend(), {"backend": "rules", "model": "app/safety.py"}
    else:
        sys.exit("choose --gguf, --gemini or --rules")
    out = RUNS / f"{a.name}.jsonl"
    done = {json.loads(l)["id"] for l in out.read_text().splitlines()} if out.exists() else set()
    cases = [c for c in load_cases() if c["id"] not in done][: a.limit]
    print(f"{a.name}: {len(cases)} to run ({len(done)} cached), {info}")
    with out.open("a") as f:
        for i, c in enumerate(cases, 1):
            t0 = time.perf_counter()
            raw, usage = backend(c)
            ms = (time.perf_counter() - t0) * 1000
            triage, status = parse_output_with_status(raw)
            f.write(json.dumps({"id": c["id"], "raw": raw, "latency_ms": round(ms, 1), "status": status,
                                "triage": triage, "prompt_version": PROMPT_VERSION, **info, **usage},
                               ensure_ascii=False) + "\n")
            f.flush()
            print(f"  [{i}/{len(cases)}] {c['id']} {triage['kategorie']}/{triage['prioritaet']} {status} {ms:.0f} ms")


# --------------------------------------------------------------------------- scoring


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def pct(q: list[float], p: float) -> float | None:
    if not q:
        return None
    q = sorted(q)
    return q[min(len(q) - 1, int(round(p * (len(q) - 1))))]


def load_runs() -> dict[str, dict[str, dict]]:
    runs = {}
    for p in sorted(RUNS.glob("*.jsonl")):
        runs[p.stem] = {r["id"]: r for r in map(json.loads, p.read_text().splitlines())}
    for name in [n for n in ("tuned", "tuned4b") if n in runs]:  # + always-on red-flag backstop, as in the app
        from app.safety import apply_backstop
        cases = {c["id"]: c for c in load_cases()}
        runs[f"{name}+safety"] = {}
        for i, r in runs[name].items():
            t = dict(r["triage"])
            t["prioritaet"] = apply_backstop(safety_text(cases[i]), t["prioritaet"])["final_prioritaet"]
            runs[f"{name}+safety"][i] = {**r, "triage": t}
    return runs


def metrics(cases: list[dict], run: dict[str, dict]) -> dict:
    rows = [(c, run[c["id"]]) for c in cases if c["id"] in run]
    n = len(rows)
    if n == 0:
        return {"n": 0}
    em = [(c, r) for c, r in rows if c["prioritaet"] == "notfall"]
    rec = sum(r["triage"]["prioritaet"] == "notfall" for _, r in em)
    false_alarm = sum(r["triage"]["prioritaet"] == "notfall" for c, r in rows if c["prioritaet"] != "notfall")
    non_em = n - len(em)
    lat = [r["latency_ms"] for _, r in rows if r.get("latency_ms") is not None]
    lo, hi = wilson(rec, len(em))
    return {
        "n": n,
        "kategorie_correct": sum(r["triage"]["kategorie"] == c["kategorie"] for c, r in rows),
        "prioritaet_correct": sum(r["triage"]["prioritaet"] == c["prioritaet"] for c, r in rows),
        "frist_correct": sum(r["triage"]["frist"] == c["frist"] for c, r in rows),
        "notfall_n": len(em), "notfall_recalled": rec, "notfall_recall_ci95": [round(lo, 3), round(hi, 3)],
        "false_alarms": false_alarm, "non_notfall_n": non_em,
        "json_valid": sum(r["status"] == "valid" for _, r in rows),
        "fallback": sum(r["status"] == "fallback" for _, r in rows),
        "latency_ms_p50": pct(lat, 0.5), "latency_ms_p95": pct(lat, 0.95),
        "in_tokens": sum(r.get("in_tokens") or 0 for _, r in rows),
        "out_tokens": sum(r.get("out_tokens") or 0 for _, r in rows),
    }


def frac(k: int, n: int) -> str:
    return f"{k}/{n} ({100 * k / n:.0f}%)" if n else "–"


def cost_per_1000(name: str, m: dict) -> str:
    if name.startswith(("base", "tuned", "rules")):
        return "0 € API cost (local; electricity not counted)"
    pin, pout = os.environ.get("GEMINI_PRICE_IN_PER_M"), os.environ.get("GEMINI_PRICE_OUT_PER_M")
    if not (pin and pout and m.get("n")):
        return "n/a (set GEMINI_PRICE_IN_PER_M / _OUT_PER_M from the pricing page)"
    # Gemini bills thinking tokens as output, but the eval runs only recorded visible output tokens.
    # GEMINI_THINKING_TOKENS_PER_MSG = thinking tokens per message, measured separately (see docs/EVAL.md).
    think = float(os.environ.get("GEMINI_THINKING_TOKENS_PER_MSG", "0"))
    out = m["out_tokens"] + think * m["n"]
    usd = (m["in_tokens"] * float(pin) + out * float(pout)) / 1e6 / m["n"] * 1000
    note = " incl. measured thinking tokens" if think else ", visible output only: lower bound"
    return f"${usd:.2f} (measured tokens × list price{note})"


def confusion(cases: list[dict], run: dict, key: str) -> str:
    labels = sorted({c[key] for c in cases} | {run[c["id"]]["triage"][key] for c in cases if c["id"] in run})
    head = "| true \\ pred | " + " | ".join(labels) + " |\n|" + "---|" * (len(labels) + 1) + "\n"
    body = ""
    for t in labels:
        cnt = [sum(1 for c in cases if c["id"] in run and c[key] == t and run[c["id"]]["triage"][key] == p) for p in labels]
        if sum(cnt):
            body += f"| **{t}** | " + " | ".join(str(x) if x else "·" for x in cnt) + " |\n"
    return head + body


def judge_summaries(cases: list[dict], runs: dict) -> dict:
    """Gemini as judge: rate each local summary 1-5 against the hand-written reference."""
    gem = GeminiBackend(os.environ.get("GEMINI_JUDGE_MODEL", os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")))
    scores = {}
    for name in ("base", "tuned", "base4b", "tuned4b", "gemini"):
        if name not in runs:
            continue
        vals = []
        for c in cases:
            r = runs[name].get(c["id"])
            if not r:
                continue
            prompt = (f"Nachricht:\n{build_prompt(c)}\n\nReferenz-Zusammenfassung: {c['zusammenfassung']}\n"
                      f"Kandidat: {r['triage']['zusammenfassung']}\n\nBewerte den Kandidaten von 1 (falsch/leer) bis 5 "
                      "(trifft das Anliegen vollständig, nichts erfunden). Antworte nur mit der Zahl.")
            score = parse_judge_score(gem.judge(prompt))
            if score is not None:
                vals.append(score)
        scores[name] = {"mean": round(statistics.mean(vals), 2) if vals else None, "n": len(vals),
                        "unparsed": sum(1 for c in cases if runs[name].get(c["id"])) - len(vals)}
    return scores


def score(a) -> None:
    load_env()
    runs = load_runs()
    if not runs:
        sys.exit("no runs in eval/runs/ – run `predict` first")
    cases = load_cases()
    splits = {"email": [c for c in cases if c["split"] == "email"],
              "voicemail": [c for c in cases if c["split"] == "voicemail"],
              "adversarial": [c for c in cases if c["split"] == "adversarial"]}
    splits["all held-out"] = splits["email"] + splits["voicemail"]
    names = [n for n in ORDER if n in runs] + [n for n in runs if n not in ORDER]
    res = {"prompt_version": PROMPT_VERSION, "generated": time.strftime("%Y-%m-%d %H:%M"),
           "models": {n: next(iter(runs[n].values())).get("model") for n in names}, "metrics": {}}
    md = [f"# Offlinic eval results\n\nGenerated {res['generated']} by `eval/run_eval.py score`, prompt {PROMPT_VERSION}. "
          "Held-out sets are hand-written and never used for training (see docs/EVAL.md). "
          "Counts, not just percentages; small n, read the confidence intervals.\n"]
    for split, cs in splits.items():
        res["metrics"][split] = {n: metrics(cs, runs[n]) for n in names}
        md.append(f"\n## {split} (n={len(cs)})\n")
        md.append("| metric | " + " | ".join(names) + " |\n|---|" + "---|" * len(names))
        ms = res["metrics"][split]

        def row(label, f):
            md.append(f"| {label} | " + " | ".join(f(ms[n]) if ms[n].get("n") else "–" for n in names) + " |")
        row("**emergency recall**", lambda m: f"**{frac(m['notfall_recalled'], m['notfall_n'])}**")
        row("recall 95% CI (Wilson)", lambda m: "–" if not m["notfall_n"] else
            f"{m['notfall_recall_ci95'][0]:.2f}–{m['notfall_recall_ci95'][1]:.2f}")
        row("false emergency alarms", lambda m: frac(m["false_alarms"], m["non_notfall_n"]))
        row("category accuracy", lambda m: frac(m["kategorie_correct"], m["n"]))
        row("priority accuracy", lambda m: frac(m["prioritaet_correct"], m["n"]))
        row("deadline (frist) exact", lambda m: frac(m["frist_correct"], m["n"]))
        row("schema-valid output (no repair)", lambda m: frac(m["json_valid"], m["n"]))
        row("latency p50 / p95", lambda m: "–" if m["latency_ms_p50"] is None else
            f"{m['latency_ms_p50']:.0f} / {m['latency_ms_p95']:.0f} ms")
        md.append("| cost per 1,000 messages | " + " | ".join(cost_per_1000(n, ms[n]) for n in names) + " |")
        md.append("| data leaves the device | " + " | ".join("**yes**" if n.startswith("gemini") else "no" for n in names) + " |")
    if a.judge:
        res["summary_judge"] = judge_summaries(splits["all held-out"], runs)
        md.append("\n## Summary quality (Gemini as judge, 1–5, vs hand-written reference)\n")
        md.append("Note: Gemini also rates its own summaries (possible self-preference).\n")
        md.append("| model | mean | n | judge answer not a single digit |\n|---|---|---|---|")
        for n, s in res["summary_judge"].items():
            md.append(f"| {n} | {s['mean']} | {s['n']} | {s['unparsed']} |")
    for n in ("tuned", "base"):
        if n in runs:
            md.append(f"\n## Confusion matrix – priority, {n}, all held-out\n")
            md.append(confusion(splits["all held-out"], runs[n], "prioritaet"))
            md.append(f"\n## Confusion matrix – category, {n}, all held-out\n")
            md.append(confusion(splits["all held-out"], runs[n], "kategorie"))
    (EVAL / "results.md").write_text("\n".join(md) + "\n")
    (EVAL / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n")
    write_wins(cases, runs)
    print((EVAL / "results.md").read_text()[:3000])


def write_wins(cases: list[dict], runs: dict) -> None:
    if not {"base", "tuned"} <= runs.keys():
        return
    wins = []
    for c in cases:
        b, t = runs["base"].get(c["id"]), runs["tuned"].get(c["id"])
        if not (b and t):
            continue
        bt, tt = b["triage"], t["triage"]
        fixed = [k for k in ("prioritaet", "kategorie") if bt[k] != c[k] and tt[k] == c[k]]
        if fixed:
            weight = (10 if c["prioritaet"] == "notfall" and "prioritaet" in fixed else 0) + len(fixed)
            wins.append((weight, c, bt, tt, fixed))
    wins.sort(key=lambda w: -w[0])
    lines = ["# Wins: base model wrong → our model right\n",
             f"{len(wins)} cases across held-out and adversarial sets. Sorted: emergencies first.\n",
             "| id | set | channel | truth | base | ours | text (start) |", "|---|---|---|---|---|---|---|"]
    for _, c, bt, tt, _ in wins:
        txt = c["text"][:90].replace("\n", " ").replace("|", "/")
        lines.append(f"| {c['id']} | {c['split']} | {c['kanal']} | {c['kategorie']}/{c['prioritaet']} | "
                     f"{bt['kategorie']}/{bt['prioritaet']} | {tt['kategorie']}/{tt['prioritaet']} | {txt}… |")
    (EVAL / "wins.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("predict")
    p.add_argument("--name", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--gguf")
    g.add_argument("--gemini", action="store_true")
    g.add_argument("--rules", action="store_true")
    p.add_argument("--lora", help="LoRA adapter GGUF on top of --gguf (shipped 4B sorter)")
    p.add_argument("--no-think", action="store_true", help="no empty think block (non-hybrid 4B base)")
    p.add_argument("--limit", type=int)
    s = sub.add_parser("score")
    s.add_argument("--judge", action="store_true")
    a = ap.parse_args()
    predict(a) if a.cmd == "predict" else score(a)


if __name__ == "__main__":
    main()
