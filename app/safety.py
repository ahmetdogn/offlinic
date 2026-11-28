"""Always-on rule backstop for red-flag symptoms.

The fine-tuned model decides the priority. This module only ever RAISES a message to "notfall"
when the text contains a red-flag symptom the model did not flag, so a model miss on a
life-threatening message is caught. It never lowers a priority. The UI shows the matched phrase
as the reason, so the MFA sees why the message is red.

Deliberately simple and transparent: a regex list a doctor can read and extend.
"""

from __future__ import annotations

import re
from typing import TypedDict

# (label shown in UI, regex). Patterns are matched on a lowercased, umlaut-folded text so that
# Whisper output without umlauts ("brustschmerzen", "atemnot", "kriegt keine luft") also matches.
RED_FLAGS: list[tuple[str, str]] = [
    ("Brustschmerzen", r"brust\s*(schmerz|druck|enge|stechen)|druck auf (der|die) brust|schmerz(en)? in der brust|engegefuehl in der brust"),
    ("Atemnot", r"atemnot|luftnot|keine luft|kaum luft|schlecht luft|ringt nach luft|erstick"),
    # FAST signs: Face (drooping mouth/face), Arm (cannot lift/hold, one-sided numbness), Speech.
    ("Schlaganfall-Zeichen", r"schlaganfall|haengende?[rs]? (mundwinkel|gesicht|augenlid)|(mundwinkel|gesicht)\w* (haengt|haengen|herab|schief)"
                             r"|(arm|hand|bein)\b.{0,50}\bnicht (mehr )?(heben|bewegen|halten|spueren)"
                             r"|(halbseitig|einseitig)\w* (gelaehmt|taub|schwach)|laehmung|sprachstoerung"
                             r"|(spricht|redet|sprache|sprechen)\b.{0,45}(verwaschen|undeutlich|lallend)|findet (die|keine) worte"),
    ("Bewusstlosigkeit", r"bewusstlos|ohnmaechtig|nicht (mehr )?ansprechbar|zusammengebrochen|kollabiert|krampfanfall"),
    ("Starke Blutung", r"(starke|heftige|massive) blutung|blutet (stark|sehr|heftig)|blut erbrochen|bluterbrechen"),
    ("Allergische Reaktion", r"anaphyla|allergischer schock|zunge schwillt|hals schwillt zu|quaddeln und (atemnot|luftnot)"),
    ("Suizidgedanken", r"suizid|umbringen|nicht mehr leben|mir etwas antun|mir was antun|selbstmord"),
    ("Kind mit hohem Fieber", r"(kind|baby|saeugling|tochter|sohn).{0,80}(4[01][,.]?\d? ?grad|fieber.{0,30}(apathisch|teilnahmslos|schlapp|nicht (mehr )?wach))"),
    ("Blaue/graue Haut", r"(grau|blau|fahl) (im gesicht|angelaufen|anlaufen)|blaue lippen|lippen (sind|werden) blau"),
]
_COMPILED = [(label, re.compile(p)) for label, p in RED_FLAGS]

# A sentence that explicitly denies an acute situation ("kein Notfall", "keine Beschwerden mehr")
# suppresses matches in that same sentence only.
_NEGATION = re.compile(r"\b(kein|keine|nicht)\b.{0,25}(notfall|akut|beschwerden|schmerzen)|\bnur\b.{0,15}rezept")


class SafetyResult(TypedDict):
    treffer: list[str]       # matched red-flag labels
    hochgestuft: bool        # True if the backstop raised the model's priority to notfall
    final_prioritaet: str


def _fold(text: str) -> str:
    t = (text or "").lower()
    return t.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")


# "Brustschmerzen letzte Woche, war abgeklärt" in a message that says "kein Notfall": a past,
# resolved symptom. Suppressed only when BOTH the message denies urgency AND the sentence is
# past/resolved AND nothing in the sentence sounds acute.
_DENIAL = re.compile(r"kein(en)? notfall|keine sorge|nichts akutes|nicht (so )?dringend")
_RESOLVED = re.compile(r"\b(hatte|hatten|war|waren|letzte[nr]? woche|vor \w+ (tagen|wochen|monaten)|"
                       r"abgeklaert|in ordnung|vorbei|wieder gut|damals|frueher)\b")
_ACUTE = re.compile(r"\b(seit|gerade|jetzt|akut|immer noch|noch immer|schon wieder|wieder)\b(?! gut)")


def red_flags(text: str) -> list[str]:
    hits: list[str] = []
    folded = _fold(text)
    denies = bool(_DENIAL.search(folded))
    for sentence in re.split(r"(?<=[.!?\n])\s+", folded):
        if (_NEGATION.search(sentence) and not _ACUTE.search(sentence)
                and not re.search(r"atemnot|luftnot|bewusstlos|suizid", sentence)):
            continue
        if denies and _RESOLVED.search(sentence) and not _ACUTE.search(sentence):
            continue
        for label, rx in _COMPILED:
            if label not in hits and rx.search(sentence):
                hits.append(label)
    return hits


def apply_backstop(text: str, model_prioritaet: str) -> SafetyResult:
    hits = red_flags(text)
    raise_it = bool(hits) and model_prioritaet != "notfall"
    return {
        "treffer": hits,
        "hochgestuft": raise_it,
        "final_prioritaet": "notfall" if raise_it else model_prioritaet,
    }
