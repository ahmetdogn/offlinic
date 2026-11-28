"""Data and eval sanity checks. Prints PASS/FAIL per line; exit 1 on any FAIL.

    .venv/bin/python eval/check_eval.py [--train extra_train.jsonl ...]

Checks: every test case has all fields and valid labels; no exact or near duplicate between
test and train (normalized text, character 5-gram Jaccard > 0.5); label distribution per split
and channel. Train = data/seeds_*.jsonl plus the platform train split if downloaded
(training/downloads/*/train.jsonl, user turns only).
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from shared.prompt_format import KATEGORIEN, OUTPUT_KEYS, PRIORITAETEN  # noqa: E402

TEST_FILES = sorted((ROOT / "eval").glob("testset_*.jsonl")) + [ROOT / "eval" / "adversarial.jsonl"]
SEED_FILES = sorted((ROOT / "data").glob("seeds_*.jsonl"))
REQUIRED = ("id", "kanal", "absender", "text", "eingang") + OUTPUT_KEYS
failed = False


def report(ok: bool, msg: str) -> None:
    global failed
    failed |= not ok
    print(f"{'PASS' if ok else 'FAIL'}  {msg}")


def load(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\wäöüß ]", " ", t.lower())).strip()


def grams(t: str, n: int = 5) -> set[str]:
    t = norm(t)
    return {t[i:i + n] for i in range(max(1, len(t) - n + 1))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", nargs="*", default=[])
    a = ap.parse_args()

    tests = [(p.name, r) for p in TEST_FILES for r in load(p)]
    train_texts = [(p.name, r.get("id", "?"), r["text"]) for p in SEED_FILES for r in load(p)]
    for f in list(a.train) + [str(p) for p in (ROOT / "training" / "downloads").glob("*/train.jsonl")]:
        for i, r in enumerate(load(Path(f))):
            train_texts.append((Path(f).name, i, r["messages"][0]["content"]))

    bad = []
    for name, r in tests:
        miss = [k for k in REQUIRED if k not in r]
        if miss or r.get("kategorie") not in KATEGORIEN or r.get("prioritaet") not in PRIORITAETEN:
            bad.append(f"{name}:{r.get('id')} missing={miss} kat={r.get('kategorie')} prio={r.get('prioritaet')}")
        elif r.get("frist"):
            dt.date.fromisoformat(r["frist"])
    report(not bad, f"{len(tests)} test cases have all fields and valid labels" + ("".join("\n      " + b for b in bad)))
    ids = [r["id"] for _, r in tests]
    report(len(ids) == len(set(ids)), "test ids are unique")

    tg = [(n, r["id"], grams(r["text"]), norm(r["text"])) for n, r in tests if r["text"].strip()]
    trg = [(n, i, grams(t), norm(t)) for n, i, t in train_texts]
    pairs = []
    for n, tid, g, nt in tg:
        for tn, trid, g2, nt2 in trg:
            if nt == nt2 or nt in nt2:
                pairs.append((1.0, tid, f"{tn}:{trid}"))
                continue
            j = len(g & g2) / len(g | g2)
            if j > 0.5:
                pairs.append((round(j, 2), tid, f"{tn}:{trid}"))
    report(not pairs, f"no exact/near duplicates test vs {len(trg)} train texts (5-gram Jaccard > 0.5)"
           + "".join(f"\n      {j} {a} ~ {b}" for j, a, b in sorted(pairs, reverse=True)[:20]))

    for label, rows in (("test", [r for _, r in tests]), ("seeds", [r for p in SEED_FILES for r in load(p)])):
        for kanal in ("mail", "voicemail"):
            sub = [r for r in rows if r["kanal"] == kanal]
            prio = collections.Counter(r["prioritaet"] for r in sub)
            kat = collections.Counter(r["kategorie"] for r in sub)
            print(f"INFO  {label}/{kanal}: n={len(sub)} prio={dict(prio)} kat={dict(kat)}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
