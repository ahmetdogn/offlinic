"""Practice cockpit analytics on chDB (ClickHouse embedded in the Python process).

Why chDB: the cockpit needs analytical SQL (quantiles, time buckets, joins over event logs)
that SQLite does poorly, but the app must stay one offline process with no server. chDB runs the
real ClickHouse engine in-process, persists to var/chdb/, and opens no network port.

Tables (database `offlinic`):
  ereignisse   one row per processed message: ts, kanal, kategorie, prioritaet, modell, latency
  erledigt     one row per "erledigt" click: ts, nachricht_id, dauer_s (time from arrival to done)
  eval_<run>   A's eval results, loaded from JSON/JSONL with ClickHouse's file() reader
  bench_<run>  B's benchmark runs, same mechanism
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import random
import re
import threading
from pathlib import Path
from typing import Any, Optional

log = logging.getLogger("offlinic.analytics")

DB = "offlinic"

DDL = [
    f"CREATE DATABASE IF NOT EXISTS {DB}",
    f"""CREATE TABLE IF NOT EXISTS {DB}.ereignisse (
        ts            DateTime64(3),
        nachricht_id  UInt64,
        kanal         LowCardinality(String),
        kategorie     LowCardinality(String),
        prioritaet    LowCardinality(String),
        modell        LowCardinality(String),
        backend       LowCardinality(String),
        latenz_ms     Float64,
        transkript_ms Nullable(Float64),
        hochgestuft   UInt8,
        quelle        LowCardinality(String)
    ) ENGINE = MergeTree ORDER BY ts""",
    f"""CREATE TABLE IF NOT EXISTS {DB}.erledigt (
        ts            DateTime64(3),
        nachricht_id  UInt64,
        prioritaet    LowCardinality(String),
        dauer_s       Float64,
        quelle        LowCardinality(String)
    ) ENGINE = MergeTree ORDER BY ts""",
]

# The cockpit's queries, also returned by /api/cockpit so the UI can show them ("powered by chDB").
QUERIES = {
    "pro_tag_kategorie": f"""
        SELECT toDate(ts) AS tag, kategorie, count() AS anzahl
        FROM {DB}.ereignisse
        WHERE ts >= today() - 13 AND modell = 'tuned'
        GROUP BY tag, kategorie ORDER BY tag, kategorie""",
    "notfaelle_heute": f"""
        SELECT count() AS anzahl
        FROM {DB}.ereignisse
        WHERE toDate(ts) = today() AND modell = 'tuned' AND prioritaet = 'notfall'""",
    "zeit_bis_erledigt": f"""
        SELECT prioritaet, round(avg(dauer_s) / 60, 1) AS mittel_min,
               round(quantile(0.5)(dauer_s) / 60, 1) AS median_min, count() AS n
        FROM {DB}.erledigt
        WHERE ts >= today() - 13
        GROUP BY prioritaet
        ORDER BY indexOf(['notfall','hoch','mittel','niedrig'], prioritaet)""",
    "latenz": f"""
        SELECT modell, kanal,
               round(quantile(0.5)(latenz_ms)) AS p50_ms,
               round(quantile(0.95)(latenz_ms)) AS p95_ms,
               count() AS n
        FROM {DB}.ereignisse
        WHERE backend = 'llama.cpp'
        GROUP BY modell, kanal ORDER BY modell, kanal""",
    "kanaele": f"""
        SELECT kanal, count() AS anzahl
        FROM {DB}.ereignisse
        WHERE ts >= today() - 13 AND modell = 'tuned'
        GROUP BY kanal ORDER BY anzahl DESC""",
    "pro_stunde": f"""
        SELECT toHour(ts) AS stunde, count() AS anzahl, countIf(prioritaet = 'notfall') AS notfaelle
        FROM {DB}.ereignisse
        WHERE ts >= today() - 13 AND modell = 'tuned'
        GROUP BY stunde ORDER BY stunde""",
}


def _q(value: Any) -> str:
    """ClickHouse string literal. Values here are enums/numbers we produce, but escape anyway."""
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return repr(float(value)) if isinstance(value, float) else str(value)
    s = str(value).replace("\\", "\\\\").replace("'", "\\'")
    return f"'{s}'"


def _ts(t: Optional[dt.datetime] = None) -> str:
    return _q((t or dt.datetime.now()).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3])


_SAFE_NAME = re.compile(r"^[a-z0-9_]{1,48}$")


class Analytics:
    def __init__(self, path: Path):
        from chdb import session as chs

        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._sess = chs.Session(str(self.path))
        for stmt in DDL:
            self._exec(stmt)

    # ------------------------------------------------------------------ low level
    def _exec(self, sql: str) -> None:
        with self._lock:
            self._sess.query(sql)

    def query(self, sql: str) -> list[dict]:
        with self._lock:
            res = self._sess.query(sql, "JSONEachRow")
        text = res.bytes().decode() if hasattr(res, "bytes") else str(res)
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    def close(self) -> None:
        try:
            self._sess.close()
        except Exception:  # pragma: no cover
            pass

    # ------------------------------------------------------------------ events
    def log_classified(self, nachricht_id: int, kanal: str, result: dict, *, quelle: str = "live",
                       transkript_ms: Optional[float] = None, ts: Optional[dt.datetime] = None) -> None:
        self._exec(
            f"INSERT INTO {DB}.ereignisse VALUES ({_ts(ts)}, {int(nachricht_id)}, {_q(kanal)}, "
            f"{_q(result['kategorie'])}, {_q(result.get('final_prioritaet', result['prioritaet']))}, "
            f"{_q(result.get('modell', 'tuned'))}, {_q(result.get('backend', '?'))}, "
            f"{float(result.get('latenz_ms') or 0)}, {_q(transkript_ms)}, "
            f"{1 if (result.get('sicherheitsnetz') or {}).get('hochgestuft') else 0}, {_q(quelle)})")

    def log_done(self, nachricht_id: int, prioritaet: str, eingang_iso: str, *,
                 quelle: str = "live", ts: Optional[dt.datetime] = None) -> None:
        ts = ts or dt.datetime.now()
        try:
            dauer = max(0.0, (ts - dt.datetime.fromisoformat(eingang_iso[:19])).total_seconds())
        except ValueError:
            dauer = 0.0
        self._exec(f"INSERT INTO {DB}.erledigt VALUES ({_ts(ts)}, {int(nachricht_id)}, "
                   f"{_q(prioritaet)}, {dauer}, {_q(quelle)})")

    # ------------------------------------------------------------------ cockpit
    def cockpit(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for name, sql in QUERIES.items():
            out[name] = self.query(sql)
        out["notfaelle_heute"] = int(out["notfaelle_heute"][0]["anzahl"]) if out["notfaelle_heute"] else 0
        done = out["zeit_bis_erledigt"]
        n = sum(int(r["n"]) for r in done)
        out["mittlere_zeit_bis_erledigt_min"] = (
            round(sum(float(r["mittel_min"]) * int(r["n"]) for r in done) / n, 1) if n else None)
        out["laeufe"] = self.runs()
        out["abfragen"] = {k: " ".join(v.split()) for k, v in QUERIES.items()}
        out["quelle"] = "chDB (ClickHouse embedded, offline)"
        return out

    def runs(self) -> list[dict]:
        return self.query(f"SELECT name, total_rows AS zeilen FROM system.tables "
                          f"WHERE database = '{DB}' AND (name LIKE 'eval\\_%' OR name LIKE 'bench\\_%') "
                          f"ORDER BY name")

    # ------------------------------------------------------------------ eval / bench runs
    def load_run(self, kind: str, run_name: str, json_path: Path) -> str:
        """Load a JSON array or JSONL file as table `<kind>_<run_name>` (replaced if it exists)."""
        if kind not in ("eval", "bench"):
            raise ValueError("kind must be eval or bench")
        name = re.sub(r"[^a-z0-9_]", "_", run_name.lower())[:40]
        table = f"{kind}_{name}"
        if not _SAFE_NAME.match(table):
            raise ValueError("bad run name")
        path = Path(json_path).resolve()
        rows = _read_rows(path)
        if not rows:
            raise ValueError(f"no rows in {path.name}")
        tmp = self.path / f".load_{table}.jsonl"
        tmp.write_text("\n".join(json.dumps(_flatten(r), ensure_ascii=False) for r in rows))
        try:
            self._exec(f"DROP TABLE IF EXISTS {DB}.{table}")
            self._exec(f"CREATE TABLE {DB}.{table} ENGINE = MergeTree ORDER BY tuple() AS "
                       f"SELECT * FROM file({_q(str(tmp))}, 'JSONEachRow')")
        finally:
            tmp.unlink(missing_ok=True)
        return table

    def load_all_runs(self, root: Path) -> list[str]:
        """Load bench/runs/*.jsonl and eval/results/*.json[l] as bench_<name> / eval_<name> tables."""
        loaded = []
        latest = root / "eval" / "results.json"  # eval/run_eval.py score output
        if latest.is_file() and not latest.is_symlink():
            try:
                loaded.append(self.load_run("eval", "latest", latest))
            except Exception as e:
                log.warning("could not load eval/results.json: %s", e)
        for kind, folder in (("bench", root / "bench" / "runs"), ("eval", root / "eval" / "results")):
            if not folder.is_dir():
                continue
            for f in sorted(folder.iterdir()):
                if f.suffix in (".json", ".jsonl") and f.is_file() and not f.is_symlink():
                    try:
                        loaded.append(self.load_run(kind, f.stem, f))
                    except Exception as e:
                        log.warning("could not load %s run %s: %s", kind, f.name, e)
        return loaded

    # ------------------------------------------------------------------ demo history
    def is_empty(self) -> bool:
        r = self.query(f"SELECT count() AS n FROM {DB}.ereignisse")
        return not r or int(r[0]["n"]) == 0

    def seed_history(self, days: int = 14, seed: int = 7) -> int:
        """Insert synthetic history (quelle='seed') so the cockpit has two weeks to show."""
        rng = random.Random(seed)
        cats = [("Termin", 30), ("Rezept", 25), ("Befund", 12), ("Überweisung", 8), ("Kasse", 5),
                ("KV", 3), ("Praxisorga", 6), ("Pharma", 6), ("Spam", 5)]
        prio_by_cat = {"Termin": "mittel", "Rezept": "mittel", "Befund": "mittel",
                       "Überweisung": "mittel", "Kasse": "mittel", "KV": "mittel",
                       "Praxisorga": "niedrig", "Pharma": "niedrig", "Spam": "niedrig"}
        today = dt.date.today()
        ev, done = [], []
        nid = 10_000_000
        for d in range(days, 0, -1):
            day = today - dt.timedelta(days=d)
            if day.weekday() == 6:  # practice closed on Sundays: only voicemails trickle in
                n = rng.randint(2, 5)
            elif day.weekday() == 5:
                n = rng.randint(6, 12)
            else:
                n = rng.randint(35, 60) + (15 if day.weekday() == 0 else 0)  # Monday peak
            for _ in range(n):
                nid += 1
                kat = rng.choices([c for c, _ in cats], [w for _, w in cats])[0]
                prio = prio_by_cat[kat]
                r = rng.random()
                if r < 0.025:
                    prio = "notfall"
                elif r < 0.15 and kat not in ("Pharma", "Spam"):
                    prio = "hoch"
                kanal = "voicemail" if rng.random() < (0.9 if day.weekday() == 6 else 0.35) else "mail"
                hour = rng.choices(range(6, 20), [1, 4, 9, 9, 8, 7, 5, 4, 6, 6, 4, 3, 2, 1])[0]
                ts = dt.datetime.combine(day, dt.time(hour, rng.randint(0, 59), rng.randint(0, 59)))
                lat = rng.gauss(380 if kanal == "mail" else 420, 60)
                tr = rng.gauss(2400, 500) if kanal == "voicemail" else None
                ev.append(f"({_ts(ts)}, {nid}, {_q(kanal)}, {_q(kat)}, {_q(prio)}, 'tuned', "
                          f"'seed', {max(150.0, lat):.1f}, {_q(round(tr, 1) if tr else None)}, 0, 'seed')")
                mins = {"notfall": rng.uniform(2, 9), "hoch": rng.uniform(20, 150),
                        "mittel": rng.uniform(60, 600), "niedrig": rng.uniform(120, 1800)}[prio]
                if rng.random() < 0.93:
                    dts = ts + dt.timedelta(minutes=mins)
                    done.append(f"({_ts(dts)}, {nid}, {_q(prio)}, {mins * 60:.0f}, 'seed')")
        for chunk in range(0, len(ev), 500):
            self._exec(f"INSERT INTO {DB}.ereignisse VALUES " + ",".join(ev[chunk:chunk + 500]))
        for chunk in range(0, len(done), 500):
            self._exec(f"INSERT INTO {DB}.erledigt VALUES " + ",".join(done[chunk:chunk + 500]))
        return len(ev)


def _read_rows(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    if text[0] == "[":
        data = json.loads(text)
        return [r for r in data if isinstance(r, dict)]
    if text[0] == "{":
        try:
            obj = json.loads(text)
            for key in ("rows", "results", "cases", "items"):
                if isinstance(obj.get(key), list):
                    return [r for r in obj[key] if isinstance(r, dict)]
            return [obj]
        except json.JSONDecodeError:
            pass
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def _flatten(row: dict, prefix: str = "") -> dict:
    """Nested dicts -> dotted columns; lists -> JSON strings (keeps schema inference simple)."""
    out: dict = {}
    for k, v in row.items():
        key = re.sub(r"[^A-Za-z0-9_]", "_", f"{prefix}{k}")
        if isinstance(v, dict):
            out.update(_flatten(v, key + "_"))
        elif isinstance(v, list):
            out[key] = json.dumps(v, ensure_ascii=False)
        else:
            out[key] = v
    return out
