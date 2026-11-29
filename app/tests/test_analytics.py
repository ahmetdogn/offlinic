"""Encrypted chDB analytics store: must survive restarts, legacy migration and broken snapshots.

Regression for the demo-Mac bug (Sat 22:00): the plaintext chDB dir from before encryption was
migrated with copytree(symlinks=False), which duplicated chDB's metadata symlinks; every later
start failed with "Directory metadata/offlinic already exists" and the cockpit was disabled.
"""

import io
import secrets
import shutil
import zipfile

import app.analytics as an
from app import config
from app.analytics import Analytics


def _events(a):
    return int(a.query("SELECT count() AS n FROM offlinic.ereignisse")[0]["n"])


def test_restarts_keep_data(tmp_path):
    key = secrets.token_hex(32)
    a = Analytics(tmp_path / "chdb", key=key)
    a.seed_history()
    a.load_all_runs(config.ROOT)
    n = _events(a)
    a.close()
    for _ in range(2):
        b = Analytics(tmp_path / "chdb", key=key)
        b.load_all_runs(config.ROOT)
        assert _events(b) == n
        b.close()


def test_legacy_plaintext_store_migrates_and_restarts(tmp_path):
    old = Analytics(tmp_path / "chdb")          # layout from before at-rest encryption
    old.seed_history()
    old.load_all_runs(config.ROOT)
    n = _events(old)
    old.close()
    key = secrets.token_hex(32)
    for _ in range(3):                           # migration start + two restarts
        a = Analytics(tmp_path / "chdb", key=key)
        a.load_all_runs(config.ROOT)
        assert _events(a) == n
        a.close()
    assert not (tmp_path / "chdb").exists()      # plaintext original removed after migration


def test_broken_snapshot_is_set_aside_and_store_starts_fresh(tmp_path):
    old = Analytics(tmp_path / "chdb")
    old.seed_history()
    old.close()
    work = tmp_path / "work"
    shutil.copytree(tmp_path / "chdb", work, symlinks=False)   # the old, broken migration
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for p in sorted(work.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(work).as_posix())
    key = secrets.token_hex(32)
    con = an._sealed_connect(tmp_path / "chdb.sealed.db", key)
    with con:
        con.execute("INSERT OR REPLACE INTO snapshot (id, data) VALUES (1, ?)", (buf.getvalue(),))
    con.close()
    shutil.rmtree(tmp_path / "chdb")
    a = Analytics(tmp_path / "chdb", key=key)     # must not raise: cockpit keeps working
    assert any("broken" in p.name for p in tmp_path.iterdir())
    a.seed_history()
    a.close()
    b = Analytics(tmp_path / "chdb", key=key)
    assert _events(b) > 0
    b.close()


def test_snapshot_rejects_unsafe_entries(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        info = zipfile.ZipInfo("metadata/evil")
        info.external_attr = (an._S_IFLNK | 0o777) << 16
        z.writestr(info, "../../../../etc")
    try:
        an._unzip_dir(buf.getvalue(), tmp_path)
        raise AssertionError("symlink escaping the store was accepted")
    except ValueError:
        pass


def test_cockpit_counts_skip_comparison_runs_and_report_demo_share(tmp_path):
    a = Analytics(tmp_path / "chdb", key=secrets.token_hex(32))
    seeded = a.seed_history()
    before = a.cockpit()
    total = sum(int(r["anzahl"]) for r in before["kanaele"])
    assert before["herkunft"] == {"demo": total, "echt": 0} and total > 0
    res = {"kategorie": "pharma", "prioritaet": "niedrig", "modell": "tuned", "backend": "llama.cpp", "latenz_ms": 900}
    a.log_classified(1, "mail", res, quelle="live")
    for _ in range(3):  # "run both models again" must not inflate the message counts
        a.log_classified(1, "mail", res, quelle="vergleich")
    after = a.cockpit()
    assert sum(int(r["anzahl"]) for r in after["kanaele"]) == total + 1
    assert after["herkunft"] == {"demo": total, "echt": 1}
    assert seeded >= total
    a.close()
