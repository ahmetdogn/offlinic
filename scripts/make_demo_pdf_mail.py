"""Drop one demo email with a real PDF attachment into the inbox (for the video's translate shot).

    .venv/bin/python scripts/make_demo_pdf_mail.py      # writes inbox/mail/demo_pdf_befund.eml

A fictional lab sends a short German cover note with a German lab report as a PDF (text layer,
no scan). The running app picks it up within ~2 s: the sorter reads the PDF text, the detail view
shows it under "Attachments", and Translate translates mail + PDF. Harmless content on purpose
(category Befund, not an emergency): the shot shows reading + translating, not triage.
All names, dates and values are fictional.
"""

from __future__ import annotations

import sys
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402
from app.pdftext import build_pdf  # noqa: E402

PDF_LINES = [
    "Labor Nord – Laborbefund",
    "Patientin: Erika Muster, geb. 12.03.1961",
    "Probeneingang: 27.11.2026",
    "Hämoglobin 13,4 g/dl (Referenz 12,0–16,0)",
    "Kalium 4,1 mmol/l (Referenz 3,5–5,1)",
    "Kreatinin 0,8 mg/dl (Referenz 0,5–1,0)",
    "HbA1c 6,1 % (leicht erhöht, Kontrolle in 3 Monaten empfohlen)",
    "Beurteilung: Bis auf ein leicht erhöhtes HbA1c alle Werte im Normbereich.",
]


def main() -> int:
    m = EmailMessage()
    m["From"] = "Labor Nord <befund@labor-nord.example.de>"
    m["To"] = "praxis@example.de"
    m["Subject"] = "Laborbefund Muster, Erika"
    m["Date"] = "Fri, 27 Nov 2026 08:15:00 +0100"
    m.set_content("Sehr geehrte Kolleginnen und Kollegen,\n\nanbei der Laborbefund von Frau Erika Muster "
                  "zur Kenntnisnahme.\n\nMit freundlichen Grüßen\nLabor Nord")
    m.add_attachment(build_pdf(PDF_LINES), maintype="application", subtype="pdf",
                     filename="Laborbefund_Muster_Erika.pdf")
    out = config.INBOX_DIR / "mail" / "demo_pdf_befund.eml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(bytes(m))
    print(f"ok  {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
