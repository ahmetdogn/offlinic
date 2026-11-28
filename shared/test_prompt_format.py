"""Tests for the shared prompt / parser contract. Run: pytest shared/ -q"""

import json

import pytest

from shared.prompt_format import (
    FALLBACK,
    KATEGORIEN,
    MAX_TEXT_CHARS,
    OUTPUT_KEYS,
    PRIORITAETEN,
    SYSTEM_PROMPT,
    build_messages,
    build_prompt,
    parse_output,
    parse_output_with_status,
    render_qwen3_prompt,
    training_row,
)

EMAIL = {
    "kanal": "mail",
    "absender": "m.schulz@example.de",
    "betreff": "Folgerezept Ramipril",
    "text": "Guten Tag,\n\nich brauche bitte ein neues Rezept für Ramipril 5 mg.\n\nViele Grüße\nM. Schulz",
    "eingang": "2026-11-28T09:12:00",
}
VOICEMAIL = {
    "kanal": "voicemail",
    "absender": "+49 176 1234567",
    "betreff": None,
    "text": "äh ja hallo hier ist frau becker mein mann hat seit ner halben stunde so druck auf der brust",
    "eingang": "2026-11-28",
}
GOOD = {"kategorie": "Rezept", "prioritaet": "mittel", "aktion": "Rezept ausstellen",
        "frist": None, "zusammenfassung": "Herr Schulz bittet um ein Folgerezept für Ramipril 5 mg."}


def test_email_prompt_golden():
    """Locks the exact training format. If this fails, the trained model sees a different prompt."""
    assert build_prompt(EMAIL) == (
        "[Kanal: E-Mail]\n"
        "[Eingang: 2026-11-28 (Samstag)]\n"
        "Von: m.schulz@example.de\n"
        "Betreff: Folgerezept Ramipril\n"
        "\n"
        "Guten Tag,\n\nich brauche bitte ein neues Rezept für Ramipril 5 mg.\n\nViele Grüße\nM. Schulz"
    )


def test_voicemail_prompt_has_no_subject_and_handles_empty_transcript():
    p = build_prompt(VOICEMAIL)
    assert p.startswith("[Kanal: Sprachnachricht]\n[Eingang: 2026-11-28 (Samstag)]\nAnrufer: +49 176 1234567\n\n")
    assert "Betreff" not in p
    assert p.endswith("druck auf der brust")
    empty = build_prompt({**VOICEMAIL, "text": "   "})
    assert empty.endswith("(leeres Transkript)")
    assert build_prompt({**EMAIL, "betreff": None, "text": ""}).endswith(
        "Betreff: (kein Betreff)\n\n(kein Text)")


def test_kanal_aliases_and_unknown_kanal():
    assert build_prompt({**EMAIL, "kanal": "E-Mail"}) == build_prompt(EMAIL)
    assert build_prompt({**VOICEMAIL, "kanal": "Sprachnachricht"}) == build_prompt(VOICEMAIL)
    with pytest.raises(ValueError):
        build_prompt({**EMAIL, "kanal": "fax"})


def test_long_text_is_truncated_keeping_head_and_tail():
    text = "A" * 5000 + " BRUSTSCHMERZEN AM ENDE"
    p = build_prompt({**EMAIL, "text": text})
    body = p.split("\n\n", 1)[1]
    assert len(body) <= MAX_TEXT_CHARS + 20
    assert body.startswith("AAAA") and body.endswith("BRUSTSCHMERZEN AM ENDE")
    assert "gekürzt" in body


def test_html_email_becomes_plain_text_and_messages_are_identical_for_all_models():
    html_mail = {**EMAIL, "text": "<html><body><p>Hallo&nbsp;Praxis,</p><p>Termin am <b>Montag</b>?</p>"
                                  "<script>alert(1)</script></body></html>"}
    body = build_prompt(html_mail).split("\n\n", 1)[1]
    assert "<" not in body and "alert" not in body
    assert "Hallo Praxis," in body and "Termin am Montag ?" in body
    msgs = build_messages(EMAIL)
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert msgs[0]["content"] == SYSTEM_PROMPT and msgs[1]["content"] == build_prompt(EMAIL)
    raw = render_qwen3_prompt(EMAIL)
    assert raw.endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n") and build_prompt(EMAIL) in raw
    # system prompt names every label exactly once as a quoted option
    for k in KATEGORIEN + PRIORITAETEN:
        assert f'"{k}"' in SYSTEM_PROMPT


def test_training_row_roundtrips_through_parser():
    row = training_row(EMAIL, GOOD)
    assert row["messages"][0] == {"role": "user", "content": build_prompt(EMAIL)}
    answer = row["messages"][1]["content"]
    assert list(json.loads(answer)) == list(OUTPUT_KEYS)
    assert parse_output_with_status(answer) == (GOOD, "valid")


def test_parse_strips_think_block_and_code_fences():
    raw = "<think>\nDas ist ein Rezept.\n</think>\n```json\n" + json.dumps(GOOD, ensure_ascii=False) + "\n```"
    assert parse_output_with_status(raw) == (GOOD, "valid")
    # unclosed thinking (generation cut off) followed by the answer
    assert parse_output("<think> hmm " + json.dumps(GOOD)) == GOOD


@pytest.mark.parametrize("raw", [
    "{'kategorie': 'Rezept', 'prioritaet': 'mittel', 'aktion': 'Rezept ausstellen', 'frist': None, "
    "'zusammenfassung': 'Herr Schulz bittet um ein Folgerezept für Ramipril 5 mg.'}",
    '{"kategorie": "Rezept", "prioritaet": "mittel", "aktion": "Rezept ausstellen", "frist": null, '
    '"zusammenfassung": "Herr Schulz bittet um ein Folgerezept für Ramipril 5 mg.",}',
    'Antwort: {"kategorie": "Rezept", "prioritaet": "mittel", "aktion": "Rezept ausstellen", '
    '"frist": null, "zusammenfassung": "Herr Schulz bittet um ein Folgerezept für Ramipril 5 mg.',
])
def test_parse_repairs_broken_json(raw):
    triage, status = parse_output_with_status(raw)
    assert status == "repaired"
    assert triage["kategorie"] == "Rezept" and triage["prioritaet"] == "mittel"
    assert triage["aktion"] == "Rezept ausstellen" and triage["frist"] is None


@pytest.mark.parametrize("raw", ["", "   ", "Ich kann dabei leider nicht helfen.", "[1, 2, 3]", None, 42,
                                 '{"foo": "bar"}'])
def test_parse_garbage_returns_exact_fallback(raw):
    assert parse_output(raw) == FALLBACK
    assert parse_output_with_status(raw if isinstance(raw, str) else "")[1] == "fallback"


def test_parse_normalizes_enums_dates_and_lengths():
    raw = json.dumps({"Kategorie": "ueberweisung", "prioritaet": "NOTFALL", "aktion": "  Sofort   zurückrufen ",
                      "frist": "14.12.2026", "zusammenfassung": "x" * 1000})
    t, status = parse_output_with_status(raw)
    assert status == "repaired"
    assert t["kategorie"] == "Überweisung" and t["prioritaet"] == "notfall"
    assert t["aktion"] == "Sofort zurückrufen" and t["frist"] == "2026-12-14"
    assert len(t["zusammenfassung"]) <= 400
    bad = parse_output(json.dumps({"kategorie": "Rechnung", "prioritaet": "egal", "aktion": "",
                                   "frist": "nächste Woche", "zusammenfassung": None}))
    assert bad == {"kategorie": "unklar", "prioritaet": "mittel", "aktion": None, "frist": None,
                   "zusammenfassung": ""}
    assert parse_output(json.dumps({**GOOD, "frist": "2026-02-30"}))["frist"] is None
    assert list(parse_output("{}")) == list(OUTPUT_KEYS)
