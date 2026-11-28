"""Red flags added after the Tavily audit (eval/audit_red_flags.py, eval/red_flag_audit.md).

Each new pattern has positives in caller wording and hard negatives that must stay quiet.
Only app.safety is imported, so these run without the app fixtures.
"""

import pytest

from app.safety import apply_backstop, red_flags

POSITIVES = [
    ("Meine Mutter hat ganz plötzlich starken Schwindel und kann kaum stehen.", "Schlaganfall-Zeichen"),
    ("Er hat seit einer Stunde Wortfindungsstörungen.", "Schlaganfall-Zeichen"),
    ("Mein Opa ist plötzlich total verwirrt und erkennt mich nicht.", "Schlaganfall-Zeichen"),
    ("Her face has dropped on one side.", "Schlaganfall-Zeichen"),
    ("His speech is slurred since lunch.", "Schlaganfall-Zeichen"),
    ("My mum is suddenly confused and dizzy.", "Schlaganfall-Zeichen"),
    ("Mein Mann atmet nicht mehr, bitte!", "Herz-/Atemstillstand"),
    ("Sie atmet kaum noch und ist ganz blass.", "Herz-/Atemstillstand"),
    ("My husband is not breathing.", "Herz-/Atemstillstand"),
    ("Mein Blutdruck liegt bei 230/125 und ich habe Kopfschmerzen.", "Bluthochdruck-Krise"),
    ("Blutdruck gerade 240 zu 130 gemessen.", "Bluthochdruck-Krise"),
    ("Ich glaube, ich habe eine hypertensive Krise.", "Bluthochdruck-Krise"),
    ("His blood pressure is 250/140.", "Bluthochdruck-Krise"),
]

NEGATIVES = [
    "Mir ist beim Aufstehen manchmal etwas schwindelig, bitte um einen Termin.",
    "Ich bin etwas verwirrt wegen der Rechnung, können Sie mich zurückrufen?",
    "Mein Blutdruck war heute 145/90, ist das in Ordnung?",
    "Blutdruckmessung am 22.10. um 14 Uhr bestätigt.",
    "Bitte Rezept für Ramipril, Blutdruck ist gut eingestellt.",
    "I am not breathing well when I have a cold, can I get an appointment?",
    "Danke, das Medikament wirkt, ich atme wieder frei.",
    "Erste-Hilfe-Kurs mit Wiederbelebung am Samstag, Anmeldung in der Praxis.",
]


@pytest.mark.parametrize("text,label", POSITIVES)
def test_audit_gap_is_caught(text, label):
    assert label in red_flags(text)


@pytest.mark.parametrize("text", NEGATIVES)
def test_audit_gap_no_false_alarm(text):
    assert red_flags(text) == []


def test_arrest_is_never_negated():
    # "Kein Notfall?" from a panicking caller must not hide an arrest.
    r = apply_backstop("Ist das kein Notfall? Er atmet nicht mehr.", "niedrig")
    assert r["hochgestuft"] and r["final_prioritaet"] == "notfall"


def test_negated_crisis_is_suppressed():
    assert "Bluthochdruck-Krise" not in red_flags("Laut Kardiologe keine hypertensive Krise, nur Kontrolle.")
