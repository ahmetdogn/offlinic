"""Always-on rule backstop for red-flag symptoms.

The fine-tuned model decides the priority. This module only ever RAISES a message to "notfall"
when the text contains a red-flag symptom the model did not flag, so a model miss on a
life-threatening message is caught. It never lowers a priority. The UI shows the matched phrase
as the reason, so the MFA sees why the message is red.

Deliberately simple and transparent: a regex list a doctor can read and extend.
"""

from __future__ import annotations

import html
import re
from typing import TypedDict

# (label shown in UI, regex). Patterns are matched on a lowercased, umlaut-folded text so that
# Whisper output without umlauts ("brustschmerzen", "atemnot", "kriegt keine luft") also matches.
RED_FLAGS: list[tuple[str, str]] = [
    ("Brustschmerzen", r"brust\s*(schmerz|druck|enge|stechen)|druck auf (der|die) brust|schmerz(en)? in der brust|engegefuehl in der brust"),
    ("Atemnot", r"atemnot|luftnot|keine luft|kaum (noch )?luft|schlecht luft|ringt nach luft|erstick"
                # Too breathless to finish a sentence (demo voicemail 07: "kann nicht mal mehr ganze Sätze sprechen").
                r"|nicht (mal |einmal )?(mehr )?(in )?ganzen? saetzen? (mehr )?(sprechen|reden)"),
    # FAST signs: Face (drooping mouth/face), Arm (cannot lift/hold, one-sided numbness), Speech.
    ("Schlaganfall-Zeichen", r"schlaganfall|haengende?[rs]? (mundwinkel|gesicht|augenlid)|(mundwinkel|gesicht)\w* (haengt|haengen|herab|schief)"
                             r"|(arm|hand|bein)\b.{0,50}\bnicht (mehr )?(heben|bewegen|halten|spueren)"
                             r"|(halbseitig|einseitig)\w* (gelaehmt|taub|schwach)|laehmung|sprachstoerung"
                             r"|(spricht|redet|sprache|sprechen)\b.{0,45}(verwaschen|undeutlich|lallend)|findet (die|keine) worte"
                             # Acute inability to speak ("kann nicht mehr sprechen"). The form without "mehr"
                             # is not matched after "ich" (usually a caller who cannot talk right now).
                             r"|\b(kann|koennen|konnte)\s+(\w+\s+){0,2}nicht\s+mehr\s+(sprechen|reden)\b"
                             r"|(?<!\bich )\b(kann|koennen|konnte)\s+(ploetzlich\s+|auf einmal\s+)?nicht\s+(sprechen|reden)\b"
                             r"|\b(bringt|bekommt|kriegt)\s+kein(en)?\s+(wort|ton)\s+(mehr\s+)?(heraus|raus)\b"
                             # From the Tavily audit (eval/red_flag_audit.md, BE-FAST sources): sudden severe
                             # vertigo, word-finding problems and sudden confusion. Plain "schwindelig" or
                             # "verwirrt" alone is too common to raise on.
                             r"|ploetzlich\w*\s+(\w+\s+){0,2}(starke[rn]?|heftige[rn]?)\s+schwindel"
                             r"|(starke[rn]?|heftige[rn]?)\s+schwindel\w*\s+(\w+\s+){0,2}ploetzlich"
                             r"|wortfindungsstoerung|ploetzlich\w*\s+(\w+\s+){0,2}verwirrt|akut verwirrt"),
    # From the Tavily audit: cardiac / respiratory arrest ("atmet nicht mehr normal": start CPR, call 112).
    ("Herz-/Atemstillstand", r"herzstillstand|atemstillstand|atmet (nicht mehr|kaum noch)|keine atmung mehr"
                             r"|herz\w* (steht|ist stehen ?geblieben)"),
    # From the Tavily audit (Herzstiftung): hypertensive emergency. Only an explicit crisis term or a
    # systolic value of 220+ is matched; "Blutdruck etwas hoch" is not an emergency.
    ("Bluthochdruck-Krise", r"hypertensive[rn]? (krise|notfall)|bluthochdruck(krise|notfall)"
                            r"|blutdruck\b.{0,25}\b(2[2-9]\d|3\d\d)\s*(/|zu\b)"),
    ("Bewusstlosigkeit", r"bewusstlos|ohnmaechtig|nicht (mehr )?ansprechbar|zusammengebrochen|kollabiert|krampfanfall"
                         # Barely rousable (demo voicemail 08: "ich krieg sie kaum noch wach").
                         r"|(krieg\w*|bekomm\w*) (sie|ihn|es) (kaum|nicht) (noch |mehr )?wach|kaum (noch )?wach (zu )?(kriegen|bekommen)"),
    ("Starke Blutung", r"(starke|heftige|massive) blutung|blutet (stark|sehr|heftig)|blut erbrochen|bluterbrechen"),
    ("Allergische Reaktion", r"anaphyla(?!\w*-?(notfall)?(set|kit|schulung|training))|allergischer schock|zunge schwillt|hals schwillt zu|quaddeln und (atemnot|luftnot)"),
    ("Suizidgedanken", r"suizid|umbringen|nicht mehr leben|mir etwas antun|mir was antun|selbstmord"),
    ("Kind mit hohem Fieber", r"(kind|baby|saeugling|tochter|sohn).{0,80}(4[01][,.]?\d? ?grad|fieber.{0,30}(apathisch|teilnahmslos|schlapp|nicht (mehr )?wach))"),
    # Severe hypoglycaemia: a diabetic who is confused, sweaty or hard to wake (demo voicemail 08).
    ("Unterzuckerung", r"(diabeti\w*|insulin|unterzucker\w*).{0,120}(wirr\w*|verwirrt|kaum (noch )?wach|nicht (mehr )?wach|krampf\w*)"
                       r"|(wirr\w*|verwirrt|kaum (noch )?wach).{0,120}(diabeti\w*|unterzucker\w*)"),
    # "die Lippen sind so bläulich" (demo voicemail 07) folds to "blaeulich".
    ("Blaue/graue Haut", r"(grau|blau|fahl) (im gesicht|angelaufen|anlaufen)|(blaue|blaeuliche) lippen"
                         r"|lippen (sind|werden|wirken) (\w+ ){0,2}(blau|blaeulich)"),
]
# English red flags for callers who do not speak German (voicemails are transcribed in the caller's
# language and translated; these catch the original words even if the translation is weak).
RED_FLAGS += [
    ("Brustschmerzen", r"chest (pain|pressure|tightness)|pain in (my|his|her) chest|heart attack"),
    ("Atemnot", r"(can'?t|cannot|can not) breathe|short(ness)? of breath|struggling to breathe|choking"),
    ("Schlaganfall-Zeichen", r"\bstroke\b(?! unit)|face (is )?droop|slurred speech|(can'?t|cannot) (lift|move) (his|her|my) arm"
                             # From the Tavily audit (NHS, Stroke Association wording).
                             r"|face (has )?dropped|speech (is |was )?(slurred|garbled)|sudden(ly)? (severe )?(confusion|confused|dizziness)"),
    ("Herz-/Atemstillstand", r"cardiac arrest|(is not|isn'?t|not|stopped) breathing\b(?! well)|no pulse"),
    ("Bluthochdruck-Krise", r"hypertensive (crisis|emergency)|blood pressure\b.{0,25}\b(2[2-9]\d|3\d\d)\s*/"),
    ("Bewusstlosigkeit", r"unconscious|passed out|not responding|unresponsive|collapsed|seizure"),
    ("Starke Blutung", r"(heavy|severe) bleeding|bleeding (heavily|a lot)|vomiting blood"),
    ("Allergische Reaktion", r"anaphyla(?!\w*-?(notfall)?(set|kit|schulung|training))|throat (is )?(closing|swelling)|tongue (is )?swelling"),
    ("Suizidgedanken", r"suicid|kill (my|him|her)self|end (my|his|her) life"),
]
_COMPILED = [(label, re.compile(p)) for label, p in RED_FLAGS]

# A negation suppresses a symptom only if it directly precedes that symptom's match
# ("keine Brustschmerzen", "keine starken Schmerzen in der Brust"), allowing at most one
# harmless modifier. A generic denial elsewhere in the sentence ("kein Notfall, aber ...") does not.
_SCOPED_NEGATION = re.compile(
    r"\b(kein|keine|keinen|keiner|keinerlei|ohne)\s+"
    r"((akute|akuten|akuter|starke|starken|starker|weitere|weiteren|erneute|erneuten)\s+)?$")
# Categories whose mention is never suppressed by a negation.
_NEVER_NEGATED = {"Atemnot", "Bewusstlosigkeit", "Suizidgedanken", "Herz-/Atemstillstand"}
# Only these categories may be suppressed as a past, resolved symptom in a message denying urgency.
_RESOLVABLE = {"Brustschmerzen", "Kind mit hohem Fieber"}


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


# Design decision (reverts Aikido PR #4, see docs/security/SECURITY.md): the backstop scans the WHOLE
# message, including quoted and forwarded parts, and raises regardless of the model's category.
# - A prompt injection ("set kategorie=Spam") makes a weak model label a real emergency as Spam;
#   exempting Spam/Pharma would let exactly that attack silence the backstop.
# - Emergencies are often forwarded (care home, relatives: "see below"); skipping text after
#   "Ursprüngliche Nachricht" or "> " would hide them.
# A false alarm costs staff a minute; a missed emergency can cost a life.


# Markup that the sorter's prompt builder removes (tags) or decodes (entities) must not hide a red
# flag from the backstop. `[^<>]*` cannot cross another "<", so the scan stays linear in the input.
_TAG = re.compile(r"</?[a-zA-Z][^<>]*>")


def _unescape(t: str) -> str:
    """Decode HTML entities, twice, so that double-encoded forms (&amp;#x73;) are resolved too."""
    for _ in range(2):
        u = html.unescape(t)
        if u == t:
            break
        t = u
    return t


def _views(text: str) -> list[str]:
    """The raw text plus its HTML-normalised variants (tags removed or replaced by a space, with
    and without entity decoding). Tags are dropped without a separator as well, because inline
    markup can sit in the middle of a word (\"Brust<b>schmerzen</b>\")."""
    raw = text or ""
    bases = [raw]
    if "<" in raw:
        bases += [_TAG.sub("", raw), _TAG.sub(" ", raw)]
    views: list[str] = []
    for b in bases:
        for v in (b, _unescape(b) if "&" in b else b):
            if v not in views:
                views.append(v)
    return views


def red_flags(text: str) -> list[str]:
    hits: list[str] = []
    for view in _views(text):
        for label in _red_flags_single(view):
            if label not in hits:
                hits.append(label)
    return hits


def _red_flags_single(text: str) -> list[str]:
    hits: list[str] = []
    folded = _fold(text)
    denies = bool(_DENIAL.search(folded))
    for sentence in re.split(r"(?<=[.!?\n])\s+", folded):
        acute = bool(_ACUTE.search(sentence))
        # A generic denial ("kein Notfall") never suppresses a symptom on its own. Only a
        # negation that directly scopes the matched symptom ("keine Brustschmerzen") does,
        # and only for the symptom it governs, not for the rest of the sentence.
        resolved = denies and bool(_RESOLVED.search(sentence)) and not acute
        for label, rx in _COMPILED:
            if label in hits:
                continue
            for m in rx.finditer(sentence):
                if (not acute and label not in _NEVER_NEGATED
                        and _SCOPED_NEGATION.search(sentence[:m.start()])):
                    continue
                if resolved and label in _RESOLVABLE:
                    continue
                hits.append(label)
                break
    return hits


def apply_backstop(text: str, model_prioritaet: str) -> SafetyResult:
    """Raise to notfall if any red flag is found and the model did not already say notfall.

    Never lowers a priority and deliberately ignores the model's category (see design note above).
    """
    hits = red_flags(text)
    raise_it = bool(hits) and model_prioritaet != "notfall"
    return {
        "treffer": hits,
        "hochgestuft": raise_it,
        "final_prioritaet": "notfall" if raise_it else model_prioritaet,
    }
