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
        if not self.store.encrypted:
            raise RuntimeError("Refusing to start: the patient database is not encrypted at rest (SQLCipher missing).")
        logging.info("SQLite encrypted at rest (SQLCipher): %s, key in %s", self.store.encrypted, self.key_store)
        try:
            self.analytics = Analytics(config.DATA_DIR / "chdb", key=key)
            if seed and settings.seed_history and self.analytics.is_empty():
                n = self.analytics.seed_history()
                logging.info("seeded %d synthetic history events into chDB", n)
            runs = self.analytics.load_all_runs(config.ROOT)
            self.analytics.checkpoint()
            logging.info("chDB run tables: %s", runs)
        except Exception:
            logging.exception("chDB unavailable - cockpit disabled")
            self.analytics = None
        self.ingest = Ingest(self.engine, self.store, self.analytics)
        self.auth = Auth(config.DATA_DIR / "pin.json")
        from app.twofa import TwoFactor

        from app.sms2fa import SmsLogin  # SMS code via Vonage when online; does NOT import the network module

        self.twofa = TwoFactor(config.DATA_DIR, self.auth)
        self.sms = SmsLogin(self.twofa)
        self.api = create_app(self.engine, self.store, self.analytics, self.ingest, self.auth, port,
                              twofa=self.twofa, sms=self.sms)
        self._watch = watch
        self.startup = {"init_s": round(time.perf_counter() - t0, 2)}
        import atexit

        atexit.register(self.shutdown)

    def shutdown(self) -> None:
        """Stop workers, then free models and chDB before Python tears down (avoids Metal abort).

        Idempotent: runs from atexit (normal exit) AND from macOS's will-terminate notification
        (Cmd+Q calls exit() directly, so atexit never runs there)."""
        if getattr(self, "_shut", False):
            return
        self._shut = True
        self.ingest.stop()
        for t in self.ingest._threads:
            t.join(timeout=5)
        self.engine.close()
        if self.analytics is not None:
            self.analytics.close()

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


_TERMINATE_OBSERVER = None


def on_macos_terminate(callback) -> None:
    """Run `callback` when Cocoa terminates the app (Cmd+Q, Dock > Quit, logout).

    NSApplication.terminate: ends the process with exit(), skipping Python's atexit, so without
    this the loaded llama.cpp models are torn down by Metal's static destructors and abort.
    """
    global _TERMINATE_OBSERVER
    if sys.platform != "darwin":
        return
    try:
        import AppKit
        from Foundation import NSNotificationCenter, NSObject

        class _Observer(NSObject):
            def willTerminate_(self, _note):
                try:
                    callback()
                except Exception:
                    logging.exception("shutdown on terminate failed")

        _TERMINATE_OBSERVER = _Observer.alloc().init()  # keep a reference: the center does not retain it
        NSNotificationCenter.defaultCenter().addObserver_selector_name_object_(
            _TERMINATE_OBSERVER, "willTerminate:", AppKit.NSApplicationWillTerminateNotification, None)
    except Exception:
        logging.exception("could not register the terminate hook")


def brand_macos_app() -> None:
    """Show "Offlinic" and its icon in the Dock and menu bar instead of "Python" (macOS only)."""
    if sys.platform != "darwin":
        return
    try:
        import AppKit
        from Foundation import NSBundle

        info = NSBundle.mainBundle().infoDictionary()
        info["CFBundleName"] = "Offlinic"
        info["CFBundleDisplayName"] = "Offlinic"
        icon = config.ROOT / "assets" / "brand" / "offlinic.icns"
        app = AppKit.NSApplication.sharedApplication()
        if icon.exists():
            image = AppKit.NSImage.alloc().initWithContentsOfFile_(str(icon))
            if image is not None:
                app.setApplicationIconImage_(image)
    except Exception:  # cosmetic only
        logging.exception("could not brand the macOS app")


def enable_local_microphone(port: int) -> bool:
    """Let the UI record voicemails inside the native window (macOS / WKWebView).

    pywebview's cocoa delegate does not implement WKUIDelegate's media-capture callback, so WebKit
    rejects getUserMedia ("not allowed by the user agent"). We add that one method: it grants the
    MICROPHONE only, only to our own page on 127.0.0.1:<port>; camera and any other origin are
    denied. macOS still asks the user once (system microphone permission).
    """
    if sys.platform != "darwin":
        return False
    try:
        import objc
        import WebKit
        from webview.platforms.cocoa import BrowserView

        from Foundation import NSBundle

        # WebKit refuses capture outright unless the app bundle declares a microphone usage
        # string; python.org's Python.app does not, so add it to the running process's Info dict.
        info = NSBundle.mainBundle().infoDictionary()
        if info.get("NSMicrophoneUsageDescription") is None:
            info["NSMicrophoneUsageDescription"] = (
                "Offlinic nimmt Sprachnachrichten auf und transkribiert sie lokal auf diesem Mac.")

        delegate_cls = BrowserView.BrowserDelegate
        sel = b"webView:requestMediaCapturePermissionForOrigin:initiatedByFrame:type:decisionHandler:"
        # decisionHandler is arg 6 (self, _cmd, webView, origin, frame, type, handler): void (^)(NSInteger)
        objc.registerMetaDataForSelector(
            delegate_cls.__name__.encode(), sel,
            {"arguments": {6: {"callable": {"retval": {"type": b"v"},
                                            "arguments": {0: {"type": b"^v"}, 1: {"type": b"q"}}}}}})

        def grant_local_mic(self, webview, origin, frame, capture_type, decision_handler):
            local = (str(origin.protocol()) == "http" and str(origin.host()) in ("127.0.0.1", "localhost")
                     and int(origin.port()) == port)
            ok = local and capture_type == WebKit.WKMediaCaptureTypeMicrophone
            logging.info("microphone request from %s://%s:%s type=%s -> %s", origin.protocol(), origin.host(),
                         origin.port(), capture_type, "grant" if ok else "deny")
            decision_handler(WebKit.WKPermissionDecisionGrant if ok else WebKit.WKPermissionDecisionDeny)

        objc.classAddMethods(delegate_cls, [objc.selector(grant_local_mic, selector=sel, signature=b"v@:@@@q@?")])

        # macOS privacy (TCC) is checked before the delegate: if the launching app (Terminal, VS Code)
        # is denied the microphone, WebKit rejects silently. Say so clearly in the log.
        objc.loadBundle("AVFoundation", {}, bundle_path="/System/Library/Frameworks/AVFoundation.framework",
                        scan_classes=False)
        status = objc.lookUpClass("AVCaptureDevice").authorizationStatusForMediaType_("soun")
        logging.info("microphone permission status for this app: %s (0 ask, 1 restricted, 2 denied, 3 allowed)",
                     status)
        if status in (1, 2):
            logging.warning("macOS denies the microphone to the app that started Offlinic. Enable it in "
                            "System Settings > Privacy & Security > Microphone (e.g. Terminal), then restart. "
                            "Uploading audio files still works.")
        return True
    except Exception:  # never block the app start over the recorder; upload still works
        logging.exception("could not enable microphone for the window")
        return False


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
    enroll_code = app.auth.enroll_code
    if args.headless and enroll_code:
        # Delivered only to the launching process; required by POST /api/pin on first run.
        print(f"OFFLINIC_ENROLL_CODE={enroll_code}", flush=True)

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
    brand_macos_app()
    enable_local_microphone(app.port)
    on_macos_terminate(app.shutdown)
    # The code travels in the URL fragment: it is never sent to the server or in a Referer header.
    window_url = app.url + (f"#enroll={enroll_code}" if enroll_code else "")
    webview.create_window("Offlinic", window_url, width=1360, height=880, min_size=(1000, 680),
                          text_select=True)
    webview.start(private_mode=True, debug=os.environ.get("OFFLINIC_DEBUG") == "1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
