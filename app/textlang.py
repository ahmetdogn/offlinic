"""Guess the language of a short staff question, offline (alphabet + common words).

Used by Engine.chat when the UI does not say which language to answer in: a question typed in
Turkish gets a Turkish answer even if the message itself is German. Returns a SPRACHEN code or None.
"""

from __future__ import annotations

import re

_WORDS = {
    "de": "der die das und ist nicht ich sie ein eine einen zu mit für auf den dem bitte wir hat haben "
          "was wer wie welche welcher welches wann warum möchte schreibe schreib kurze kurzen notiz "
          "rückruf person patient patientin genau genannt werden wird",
    "en": "the and is are to of you for with this that please what which who how when why does do "
          "write short note call back person patient exactly mentioned wants want medications",
    "tr": "ve bir bu için ile ne neden nasıl hangi kim kişi tam olarak istiyor ilaç ilaçlar hasta "
          "yaz kısa not geri arama lütfen mi mı",
    "fr": "le la les et est une des pour avec vous que qui quoi quel quelle personne écris",
    "es": "el la los las y es una para con que qué quién cuál persona escribe",
    "it": "il la e è una per con che cosa chi quale persona scrivi",
    "pl": "i w się na nie że jest do z co kto jaki osoba napisz",
}
_WORDS = {k: set(v.split()) for k, v in _WORDS.items()}


def guess_language(text: str) -> str | None:
    t = (text or "").strip()
    if len(t) < 3:
        return None
    if re.search(r"[؀-ۿ]", t):
        return "fa" if re.search(r"[پچژگ]", t) else "ar"
    if re.search(r"[Ѐ-ӿ]", t):
        return "uk" if re.search(r"[іїєґІЇЄҐ]", t) else "ru"
    words = re.findall(r"[^\W\d_]+", t.lower())
    scores = {lang: sum(w in s for w in words) for lang, s in _WORDS.items()}
    if re.search(r"[ğışİŞ]", t):
        scores["tr"] += 3
    if re.search(r"[äöüß]", t):
        scores["de"] += 1
    best = max(scores, key=scores.get)
    return best if scores[best] >= 1 and list(scores.values()).count(scores[best]) == 1 else None
