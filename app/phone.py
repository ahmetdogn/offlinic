"""Call-back numbers: find phone numbers in a message and start the call on this Mac.

- `extract(*texts)` finds German / international numbers ("0176 5512 3390", "+49 30 123456",
  "(030) 12 34 56", "0151-2233 4455") and returns them as {"anzeige", "wahl"}; "wahl" is the
  E.164 dial string (+49…). Dates, times, IBAN fragments and IDs are not numbers: no dots or colons
  as separators, a number must start with 0, 00 or +, and must not continue a digit/letter run.
- `dial(wahl)` hands `tel:<wahl>` to macOS (`open`), which rings via the paired iPhone
  (Continuity / FaceTime). Nothing goes over the internet from Offlinic itself. The server only
  dials numbers that `extract` found in the stored message, never free input.
"""

from __future__ import annotations

import re
import subprocess
import sys

# Not after a word char or "+", not after "<digit> " (no match inside an IBAN block). Digit groups
# joined by ONE separator (space, -, /, parentheses), so "0151 … / 0160 …" stays two numbers.
_NUM = re.compile(r"(?<![\w+(])(?<!\d )(?:\+|00|\(0|0)\d*(?:(?:[ \-/]|\) ?)\d+)*(?![\w])")
_MAX = 3


def _wahl(raw: str) -> str | None:
    digits = re.sub(r"\D", "", raw)
    if raw.lstrip().startswith("+"):
        e164 = "+" + digits
    elif digits.startswith("00"):
        e164 = "+" + digits[2:]
    elif digits.startswith("0"):
        e164 = "+49" + digits[1:]
    else:
        return None
    n = len(e164) - 1
    return e164 if 8 <= n <= 15 else None


def extract(*texts: str | None) -> list[dict]:
    out: list[dict] = []
    seen: set[str] = set()
    for text in texts:
        for m in _NUM.finditer(text or ""):
            raw = m.group(0).strip()
            w = _wahl(raw)
            if w and w not in seen:
                seen.add(w)
                out.append({"anzeige": re.sub(r"\s+", " ", raw), "wahl": w})
                if len(out) >= _MAX:
                    return out
    return out


def dial(wahl: str) -> None:
    """Start the call via macOS. Raises RuntimeError if this is not a Mac or `open` fails."""
    if not re.fullmatch(r"\+\d{8,15}", wahl):
        raise ValueError("invalid number")
    if sys.platform != "darwin":
        raise RuntimeError("calling needs macOS (iPhone/FaceTime)")
    r = subprocess.run(["/usr/bin/open", f"tel:{wahl}"], capture_output=True, timeout=10)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or b"").decode(errors="replace").strip() or "open failed")
