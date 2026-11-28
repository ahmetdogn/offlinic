"""Offlinic entry point: one process, native window.

    python -m app.main               # native window (pywebview)
    python -m app.main --headless    # API only (tests, preflight, benchmarks)
    python -m app.main --mock        # no models, keyword mock (UI development)
    python -m app.main --demo        # replay demo voicemails + emails into the inbox (stage fallback)
    python -m app.main --port 8765   # fixed port (default: a free port)
"""

from __future__ import annotations

import argparse
import logging
import os
import socket
import sys
import threading
import time

from app import config  # first: offline env vars


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((config.HOST, 0))
        return s.getsockname()[1]


class App:
    """Wires Engine + Store + Analytics + Ingest + API together."""

    def __init__(self, port: int, mock: bool = False, seed: bool = True, watch: bool = True):
        from app.analytics import Analytics
        from app.engine import Engine
        from app.ingest import Ingest
        from app.security import Auth
        from app.server import create_app
        from app.store import Store

        t0 = time.perf_counter()
        config.ensure_dirs()
        settings = config.Settings(mock=mock or config.Settings().mock)
        self.port = port
        self.engine = Engine(settings)
        from app.keystore import db_key

        key, self.key_store = db_key(config.DATA_DIR)
        self.store = Store(config.DATA_DIR / "offlinic.db", key=key)
        logging.info("SQLite encrypted at rest (SQLCipher): %s, key in %s", self.store.encrypted, self.key_store)
        try:
            self.analytics = Analytics(config.DATA_DIR / "chdb")
            if seed and settings.seed_history and self.analytics.is_empty():
                n = self.analytics.seed_history()
                logging.info("seeded %d synthetic history events into chDB", n)
            runs = self.analytics.load_all_runs(config.ROOT)
            logging.info("chDB run tables: %s", runs)
        except Exception:
            logging.exception("chDB unavailable - cockpit disabled")
            self.analytics = None
        self.ingest = Ingest(self.engine, self.store, self.analytics)
        self.auth = Auth(config.DATA_DIR / "pin.json")
        self.api = create_app(self.engine, self.store, self.analytics, self.ingest, self.auth, port)
        self._watch = watch
        self.startup = {"init_s": round(time.perf_counter() - t0, 2)}

    def start_server(self) -> None:
        import uvicorn

        cfg = uvicorn.Config(self.api, host=config.HOST, port=self.port, log_level="warning",
                             access_log=False, server_header=False, date_header=False)
        self.server = uvicorn.Server(cfg)
        threading.Thread(target=self.server.run, name="offlinic-api", daemon=True).start()
        while not getattr(self.server, "started", False):
            time.sleep(0.05)

    def load_models(self) -> None:
        t0 = time.perf_counter()
        self.engine.load()
        self.startup["models_s"] = round(time.perf_counter() - t0, 2)
        self.ingest.start(watch=self._watch)
        logging.info("ready: %s", self.startup)

    @property
    def url(self) -> str:
        return f"http://{config.HOST}:{self.port}/"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="offlinic")
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--demo", action="store_true", help="replay demo messages into the inbox")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--no-seed", action="store_true")
    args = ap.parse_args(argv)

    logging.basicConfig(level=os.environ.get("OFFLINIC_LOG", "INFO"),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    t_start = time.perf_counter()
    app = App(port=args.port or _free_port(), mock=args.mock, seed=not args.no_seed)
    app.start_server()
    print(f"OFFLINIC_URL={app.url}", flush=True)

    if args.headless:
        app.load_models()
        app.startup["total_s"] = round(time.perf_counter() - t_start, 2)
        print(f"OFFLINIC_READY {app.startup}", flush=True)
        if args.demo:
            from app.demo import replay
            replay(app)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return 0

    import webview

    # Models load in the background; the UI polls /api/status (modelle.bereit) and shows a spinner.
    def _bg():
        app.load_models()
        if args.demo:
            from app.demo import replay
            replay(app)

    threading.Thread(target=_bg, name="offlinic-load", daemon=True).start()
    webview.create_window("Offlinic", app.url, width=1360, height=880, min_size=(1000, 680),
                          text_select=True)
    webview.start(private_mode=True, debug=os.environ.get("OFFLINIC_DEBUG") == "1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
