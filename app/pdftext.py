"""Read the text layer of a PDF attachment, offline, in a separate short-lived process.

    pdf_text(data: bytes) -> {"text": str, "seiten": int, "gekuerzt": bool, "fehler": str | None}

PDFs come from outside the practice, so the parser (pypdf, pure Python) never runs in the app
process: a child `python -I` reads the bytes from stdin with a time limit and (where the OS honours
it) a memory limit. A hanging or exploding PDF costs at most PDF_TIMEOUT_S and gives an empty text;
the mail itself is still sorted. Scanned PDFs have no text layer (no OCR here): `text` is empty.

Run directly (`python -I app/pdftext.py < file.pdf`) it prints the JSON result; the app calls it
that way through `pdf_text`.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

PDF_MAX_BYTES = 15 * 1024 * 1024
PDF_MAX_PAGES = 30
PDF_MAX_CHARS = 20_000
PDF_TIMEOUT_S = 20
_MEM_LIMIT = 1024 * 1024 * 1024  # 1 GB address space for the child


def is_pdf(name: str, typ: str, data: bytes) -> bool:
    return data[:1024].lstrip().startswith(b"%PDF") and (
        typ == "application/pdf" or name.lower().endswith(".pdf") or typ == "application/octet-stream")


def clean_text(text: str) -> str:
    """Control characters out, runs of blanks collapsed, at most three line breaks in a row."""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return re.sub(r"\n{4,}", "\n\n\n", text).strip()


def pdf_text(data: bytes) -> dict:
    empty = {"text": "", "seiten": 0, "gekuerzt": False}
    if len(data) > PDF_MAX_BYTES:
        return {**empty, "fehler": "zu groß"}
    try:
        res = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve())], input=data,
                             capture_output=True, timeout=PDF_TIMEOUT_S, preexec_fn=_limit_child)
    except subprocess.TimeoutExpired:
        return {**empty, "fehler": "Zeitlimit"}
    except Exception as e:  # e.g. preexec_fn unsupported: never lose the mail over its attachment
        return {**empty, "fehler": type(e).__name__}
    try:
        out = json.loads(res.stdout.decode("utf-8"))
    except Exception:
        return {**empty, "fehler": "nicht lesbar"}
    return {"text": clean_text(str(out.get("text") or ""))[:PDF_MAX_CHARS],
            "seiten": int(out.get("seiten") or 0), "gekuerzt": bool(out.get("gekuerzt")),
            "fehler": out.get("fehler")}


def build_pdf(lines: list[str]) -> bytes:
    """A minimal real one-page PDF with a text layer (Helvetica, WinAnsi: umlauts as octal
    escapes). For tests and eval/check_attachments.py; the app never writes PDFs."""
    def esc(t: str) -> str:
        t = t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        return "".join(c if ord(c) < 128 else "\\%03o" % c.encode("cp1252")[0] for c in t)
    content = "BT /F1 11 Tf 50 780 Td 14 TL " + " ".join(f"({esc(l)}) Tj T*" for l in lines) + " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>",
            "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
            "/Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offs).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def _limit_child() -> None:
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (_MEM_LIMIT, _MEM_LIMIT))
    except Exception:  # macOS may refuse RLIMIT_AS; the time limit still applies
        pass


def _extract(data: bytes) -> dict:
    import io
    import logging

    logging.disable(logging.CRITICAL)  # pypdf warns on every odd PDF; stdout must stay pure JSON
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data), strict=False)
    if reader.is_encrypted:
        try:
            if not reader.decrypt(""):
                return {"text": "", "seiten": 0, "gekuerzt": False, "fehler": "verschlüsselt"}
        except Exception:
            return {"text": "", "seiten": 0, "gekuerzt": False, "fehler": "verschlüsselt"}
    n = len(reader.pages)
    parts, size, gekuerzt = [], 0, n > PDF_MAX_PAGES
    for page in reader.pages[:PDF_MAX_PAGES]:
        try:
            t = page.extract_text() or ""
        except Exception:
            t = ""
        parts.append(t)
        size += len(t)
        if size > PDF_MAX_CHARS:
            gekuerzt = True
            break
    text = "\n\n".join(p.strip() for p in parts if p.strip())
    return {"text": text[:PDF_MAX_CHARS], "seiten": n, "gekuerzt": gekuerzt or len(text) > PDF_MAX_CHARS,
            "fehler": None}


if __name__ == "__main__":
    try:
        result = _extract(sys.stdin.buffer.read(PDF_MAX_BYTES + 1))
    except Exception as e:
        result = {"text": "", "seiten": 0, "gekuerzt": False, "fehler": type(e).__name__}
    sys.stdout.write(json.dumps(result, ensure_ascii=False))
