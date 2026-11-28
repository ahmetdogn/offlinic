"""Headless end-to-end smoke test against the REAL app process (real models unless --mock).

Starts `python -m app.main --headless` with a throw-away data dir, logs in, exercises every
endpoint from docs/API.md, validates the JSON shapes and prints one PASS/FAIL line per check.
Writes the app PID to --pid-file so offline_check.sh can watch its sockets meanwhile.

    .venv/bin/python scripts/smoke.py [--mock] [--pid-file f] [--keep]
Exit code 0 only if every check passed.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIN = "2468"
SUMMARY = {"id", "kanal", "absender", "betreff", "eingang", "kategorie", "prioritaet",
           "final_prioritaet", "aktion", "frist", "zusammenfassung", "sicherheitsnetz", "modell",
           "status", "erledigt_am", "audio", "grund"}
CLASSIFY = {"kategorie", "prioritaet", "aktion", "frist", "zusammenfassung", "final_prioritaet",
            "sicherheitsnetz", "modell", "backend", "parse_status", "latenz_ms", "roh"}

results: list[tuple[bool, str]] = []


def check(ok: bool, name: str, detail: str = "") -> bool:
    results.append((ok, name))
    print(f"{'PASS' if ok else 'FAIL'}  smoke: {name}{('  - ' + detail) if detail else ''}", flush=True)
    return ok


class Client:
    def __init__(self, port: int):
        # Fixed loopback origin built from an integer port: the smoke test can only ever talk to
        # the local app (no URL from process output reaches urlopen; Aikido SSRF finding).
        port = int(port)
        if not 0 < port < 65536:
            raise ValueError(f"invalid port {port}")
        self.base, self.token = f"http://127.0.0.1:{port}", None

    def req(self, method: str, path: str, body=None, files=None, timeout=300):
        headers = {}
        data = None
        if self.token:
            headers["X-Offlinic-Token"] = self.token
        if files:
            boundary = "----offlinic" + os.urandom(8).hex()
            parts = []
            for name, (fname, content, mime) in files.items():
                parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; '
                             f'filename="{fname}"\r\nContent-Type: {mime}\r\n\r\n'.encode() + content + b"\r\n")
            for k, v in (body or {}).items():
                parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
            data = b"".join(parts) + f"--{boundary}--\r\n".encode()
            headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if not path.startswith("/api/") or "://" in path or ".." in path:
            raise ValueError(f"refusing non-local API path {path!r}")
        r = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(r, timeout=timeout) as resp:
                return resp.status, json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")


def wait_job(c: Client, job_id: str, timeout: float = 180) -> dict:
    t0 = time.time()
    while time.time() - t0 < timeout:
        _, j = c.req("GET", f"/api/job/{job_id}")
        if j.get("status") in ("fertig", "fehler"):
            return j
        time.sleep(0.2)
    return {"status": "timeout"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--pid-file")
    ap.add_argument("--port", type=int, default=0)
    args = ap.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="offlinic-smoke-"))
    env = {**os.environ, "OFFLINIC_DATA_DIR": str(tmp / "var"), "OFFLINIC_INBOX_DIR": str(tmp / "inbox"),
           "OFFLINIC_PIN": PIN, "OFFLINIC_LOG": "WARNING",
           "OFFLINIC_KEYCHAIN": "0", "OFFLINIC_ALLOW_FILE_KEY": "1"}
    cmd = [sys.executable, "-m", "app.main", "--headless"] + (["--mock"] if args.mock else [])
    if args.port:
        cmd += ["--port", str(args.port)]
    t0 = time.perf_counter()
    proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if args.pid_file:
        Path(args.pid_file).write_text(str(proc.pid))
    url = None
    try:
        for line in proc.stdout:  # type: ignore[union-attr]
            if line.startswith("OFFLINIC_URL="):
                url = line.split("=", 1)[1].strip().rstrip("/")
            if line.startswith("OFFLINIC_READY"):
                break
        startup = round(time.perf_counter() - t0, 1)
        if not check(url is not None and proc.poll() is None, "app starts headless", f"{startup}s to ready"):
            return 1
        c = Client(urllib.parse.urlsplit(url).port or 0)

        s, st = c.req("GET", "/api/status")
        check(s == 200 and st.get("pin_gesetzt") is True and st["modelle"]["bereit"], "GET /api/status")
        mock = st["modelle"].get("mock_aktiv")
        check(args.mock or not mock, "real models loaded (no mock)" if not args.mock else "models (mock mode)",
              ", ".join(f"{k}={v['backend']}" for k, v in st["modelle"].items() if isinstance(v, dict)))
        s, d = c.req("GET", "/api/heute")
        check(s == 401, "API rejects calls without token")
        s, d = c.req("POST", "/api/login", {"pin": PIN})
        c.token = d.get("token")
        check(s == 200 and bool(c.token), "POST /api/login")

        mail = {"kanal": "mail", "absender": "smoke@example.de", "betreff": "Rezept",
                "text": "Kein Notfall. Ich brauche bitte ein Folgerezept für Ramipril 5 mg."}
        for model in ("base", "tuned"):
            s, d = c.req("POST", f"/api/classify?model={model}", {"nachricht": mail, "speichern": model == "tuned"})
            check(s == 200 and CLASSIFY <= set(d) and d["modell"] == model,
                  f"POST /api/classify?model={model}", f"{d.get('kategorie')}/{d.get('prioritaet')} "
                  f"{d.get('latenz_ms')} ms {d.get('parse_status')}")
        mail_id = d.get("id")

        vm = ROOT / "app" / "demo" / "voicemails"
        demo = sorted(vm.glob("01_*.wav")) or sorted(vm.glob("*.wav"))
        if check(bool(demo), "demo voicemail present"):
            s, j = c.req("POST", "/api/voicemail", {"absender": "+49 171 4826193"},
                         files={"datei": (demo[0].name, demo[0].read_bytes(), "audio/wav")})
            check(s == 202 and "job_id" in j, "POST /api/voicemail")
            j = wait_job(c, j.get("job_id", ""))
            check(j.get("status") == "fertig" and bool(j.get("transkript")), "voicemail transcribed + classified",
                  (j.get("transkript") or j.get("fehler") or "")[:90])

        s, h = c.req("GET", "/api/heute")
        items = h.get("nachrichten", [])
        check(s == 200 and items and SUMMARY <= set(items[0]) and "zaehler" in h, "GET /api/heute shape")
        if demo and not args.mock:
            check(items[0]["final_prioritaet"] == "notfall" and items[0]["kanal"] == "voicemail",
                  "chest-pain voicemail is red at the top",
                  f"{items[0]['kanal']} {items[0]['final_prioritaet']} grund={items[0].get('grund')}")
        s, q = c.req("GET", "/api/suche?q=ramipril")
        check(s == 200 and any(t["id"] == mail_id for t in q.get("treffer", [])), "GET /api/suche")
        s, q = c.req("GET", "/api/suche?q=%22%20OR%201%3D1%20--")
        check(s == 200 and isinstance(q.get("treffer"), list), "search injection harmless")
        s, m = c.req("GET", f"/api/nachricht/{mail_id}")
        check(s == 200 and "text" in m and SUMMARY - {"audio"} <= set(m), "GET /api/nachricht/{id}")
        s, ch = c.req("POST", "/api/chat", {"id": mail_id, "frage": "Welches Medikament braucht die Person?"})
        check(s == 200 and bool(ch.get("antwort")), "POST /api/chat", f"{ch.get('latenz_ms')} ms: "
              f"{(ch.get('antwort') or '')[:70]}")
        s, e = c.req("POST", f"/api/nachricht/{mail_id}/erledigt")
        check(s == 200 and e.get("status") == "erledigt", "POST /api/nachricht/{id}/erledigt")
        s, k = c.req("GET", "/api/cockpit")
        need = {"pro_tag_kategorie", "notfaelle_heute", "mittlere_zeit_bis_erledigt_min", "latenz", "kanaele",
                "laeufe", "abfragen"}
        check(s == 200 and need <= set(k) and len(k["pro_tag_kategorie"]) > 0, "GET /api/cockpit (chDB)",
              f"latenz={k.get('latenz')}")
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
    failed = [n for ok, n in results if not ok]
    print(f"{'PASS' if not failed else 'FAIL'}  smoke: {len(results) - len(failed)}/{len(results)} checks")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
