"""Audit the red-flag backstop (app/safety.py) against authoritative emergency guidance, via Tavily.

The backstop is a hand-written regex list. This script checks it against what public health
sources actually list as "call 112 now" warning signs, so gaps are found by evidence, not memory.

    .venv/bin/python eval/audit_red_flags.py research   # needs TAVILY_API_KEY in .env (dev only)
    .venv/bin/python eval/audit_red_flags.py audit      # offline, reads the cached sources

`research` runs Tavily searches restricted to trusted health domains and caches the results
(url, title, extracted text) in eval/red_flag_sources.jsonl, so the audit is reproducible offline.
The cache holds third-party page text and is git-ignored; the report keeps every source URL. `audit` splits the sources into sentences, keeps those
that describe an emergency (112, Notruf, sofort, lebensbedrohlich, ...), runs the backstop on each
and writes eval/red_flag_audit.md: coverage per query and the warning sentences the backstop does
NOT match. A doctor reviews that list and extends RED_FLAGS where a real gap shows up. The audit
never changes app/safety.py itself.

Tavily is used only here, at development time. No app code imports it and the app makes no
network call at runtime.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.safety import red_flags  # noqa: E402
from eval.run_eval import load_env  # noqa: E402

SOURCES = ROOT / "eval" / "red_flag_sources.jsonl"
REPORT = ROOT / "eval" / "red_flag_audit.md"

# Public health and medical society sites only. No forums, no SEO health blogs.
DOMAINS_DE = ["gesund.bund.de", "gesundheitsinformation.de", "116117.de", "rki.de", "dgk.org",
              "schlaganfall-hilfe.de", "herzstiftung.de", "aerzteblatt.de", "kinderaerzte-im-netz.de",
              "deutsche-depressionshilfe.de", "daab.de", "drk.de"]
DOMAINS_EN = ["nhs.uk", "who.int", "cdc.gov", "mayoclinic.org", "heart.org", "stroke.org.uk"]

# (topic, query, language). One query per backstop category plus general "when to call 112" pages,
# so the audit can also surface emergencies the list has no category for yet.
QUERIES: list[tuple[str, str, str]] = [
    ("allgemein", "Wann den Notruf 112 rufen Warnzeichen lebensbedrohlicher Notfall", "de"),
    ("allgemein", "Notfall oder Bereitschaftsdienst 116117 wann 112 Symptome", "de"),
    ("Brustschmerzen", "Herzinfarkt Warnzeichen Symptome sofort 112", "de"),
    ("Atemnot", "akute Atemnot Notfall Warnzeichen wann Notarzt", "de"),
    ("Schlaganfall-Zeichen", "Schlaganfall Symptome FAST Test erkennen 112", "de"),
    ("Bewusstlosigkeit", "Bewusstlosigkeit Krampfanfall wann Notruf", "de"),
    ("Starke Blutung", "starke Blutung Erbrechen von Blut Notfall", "de"),
    ("Allergische Reaktion", "Anaphylaxie Symptome Notfall allergischer Schock", "de"),
    ("Suizidgedanken", "Suizidgedanken akute Krise Notfall Hilfe sofort", "de"),
    ("Kind mit hohem Fieber", "Fieber Kind Säugling Warnzeichen sofort Arzt Notdienst", "de"),
    ("Blaue/graue Haut", "Zyanose blaue Lippen Notfall Warnzeichen", "de"),
    ("allgemein", "when to call 999 emergency warning signs", "en"),
    ("Schlaganfall-Zeichen", "stroke symptoms FAST call emergency", "en"),
    ("Brustschmerzen", "heart attack warning signs call 911", "en"),
]

# A sentence counts as emergency guidance if it says to call an ambulance / act immediately.
_EMERGENCY = re.compile(
    r"\b112\b|\b999\b|\b911\b|notruf|notarzt|rettungsdienst|sofort|umgehend|unverzueglich|lebensbedrohlich"
    r"|warnzeichen|alarmzeichen|call (an )?ambulance|emergency|immediately|life.threatening|warning sign",
    re.I)
_SENT = re.compile(r"\n\s*[-*]\s+|\s*[•·▪]\s*|(?<=[.!?\n])\s+")


def _fold(t: str) -> str:
    return t.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")


def research(max_results: int) -> None:
    from tavily import TavilyClient
    load_env()
    if not os.environ.get("TAVILY_API_KEY"):
        sys.exit(f"TAVILY_API_KEY missing: add it to {ROOT / '.env'} (git-ignored)")
    client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
    seen: set[str] = set()
    rows = []
    for topic, query, lang in QUERIES:
        r = client.search(query=query, search_depth="advanced", max_results=max_results,
                          include_domains=DOMAINS_DE if lang == "de" else DOMAINS_EN,
                          include_raw_content=True)
        for hit in r.get("results", []):
            if hit["url"] in seen:
                continue
            seen.add(hit["url"])
            text = hit.get("raw_content") or hit.get("content") or ""
            rows.append({"topic": topic, "query": query, "lang": lang, "url": hit["url"],
                         "title": hit.get("title", ""), "score": hit.get("score"), "text": text[:40000]})
        print(f"{topic:22} {len(r.get('results', [])):2} results  {query}")
    SOURCES.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows))
    print(f"\n{len(rows)} unique sources -> {SOURCES.relative_to(ROOT)}")


def warning_sentences(text: str) -> list[str]:
    out = []
    for s in _SENT.split(text):
        s = " ".join(s.split())
        if 25 <= len(s) <= 400 and _EMERGENCY.search(_fold(s)):
            out.append(s)
    return out


def audit() -> None:
    if not SOURCES.exists():
        sys.exit(f"{SOURCES.relative_to(ROOT)} missing: run `research` first (needs TAVILY_API_KEY)")
    rows = [json.loads(line) for line in SOURCES.read_text().splitlines() if line.strip()]
    per_topic: dict[str, list[int]] = {}
    gaps: list[tuple[str, str, str]] = []
    total = matched = 0
    for row in rows:
        for s in warning_sentences(row["text"]):
            hit = bool(red_flags(s))
            total += 1
            matched += hit
            t = per_topic.setdefault(row["topic"], [0, 0])
            t[0] += 1
            t[1] += hit
            if not hit:
                gaps.append((row["topic"], row["url"], s))
    md = ["# Red-flag backstop vs. public emergency guidance (Tavily)\n",
          f"Sources: {len(rows)} pages from trusted health domains (`eval/red_flag_sources.jsonl`, git-ignored), "
          f"found with Tavily by `eval/audit_red_flags.py research`.\n",
          f"Emergency-guidance sentences: **{total}**, matched by `app/safety.py`: **{matched}** "
          f"({matched / total:.0%}).\n" if total else "No emergency-guidance sentences found.\n",
          "Not every unmatched sentence is a gap: many are instructions (\"call 112\", \"stay calm\") "
          "rather than symptoms. A doctor reviews the list below and adds real gaps to `RED_FLAGS`.\n",
          "\n## Coverage per topic\n", "| topic | sentences | matched |", "|---|---|---|"]
    md += [f"| {k} | {n} | {m} ({m / n:.0%}) |" for k, (n, m) in sorted(per_topic.items())]
    md.append("\n## Unmatched warning sentences (review list)\n")
    for topic, url, s in gaps:
        md.append(f"- **{topic}** — {s} ([source]({url}))")
    REPORT.write_text("\n".join(md) + "\n")
    print(f"{matched}/{total} warning sentences matched, {len(gaps)} to review -> {REPORT.relative_to(ROOT)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("research")
    r.add_argument("--max-results", type=int, default=5)
    sub.add_parser("audit")
    a = ap.parse_args()
    research(a.max_results) if a.cmd == "research" else audit()


if __name__ == "__main__":
    main()
