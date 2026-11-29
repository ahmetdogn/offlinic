"""1.7B path: the base sorter is loaded on its first use, not at start (saves ~1.3 GB RAM)."""

from pathlib import Path

from app import config, engine


class _FakeLlm:
    def create_completion(self, prompt, **kw):
        return {"choices": [{"text": '{"kategorie": "Rezept", "prioritaet": "mittel", "aktion": "x", '
                                     '"frist": "heute", "zusammenfassung": "x"}'}]}


def _engine(tmp_path: Path, monkeypatch, with_tuned: bool = True) -> tuple[engine.Engine, list[str]]:
    for name in ("sorter-base.gguf", "sorter-tuned.gguf", "chat-1.7b.gguf"):
        if name != "sorter-tuned.gguf" or with_tuned:
            (tmp_path / name).write_bytes(b"x")
    paths = config.ModelPaths(sorter_tuned=tmp_path / "sorter-tuned.gguf", sorter_base=tmp_path / "sorter-base.gguf",
                              chat=tmp_path / "chat-1.7b.gguf", whisper=tmp_path / "missing.bin",
                              chat_hybrid_thinking=True)
    monkeypatch.setattr(config, "model_paths", lambda: paths)
    loads: list[str] = []

    def fake_load(self):
        if self.llm is None:
            if not self.path.exists():
                return False
            loads.append(self.name)
            self.llm = _FakeLlm()
        return True

    monkeypatch.setattr(engine._LlamaSlot, "load", fake_load)
    e = engine.Engine(config.Settings(mock=False))
    e.load()
    return e, loads


def test_base_is_not_loaded_at_start(tmp_path, monkeypatch):
    e, loads = _engine(tmp_path, monkeypatch)
    assert loads == ["tuned", "chat"]
    e._whisper = object()  # whisper is out of scope here; only the deferred base must not count as mock
    st = e.status()
    assert st["base"]["geladen"] is False and st["base"]["bei_bedarf"] is True
    assert st["base"]["backend"] == "llama.cpp" and st["mock_aktiv"] is False


def test_base_loads_once_on_first_use(tmp_path, monkeypatch):
    e, loads = _engine(tmp_path, monkeypatch)
    mail = {"kanal": "mail", "absender": "a@b.de", "betreff": "Rezept", "text": "Folgerezept bitte"}
    assert e.classify(mail, "base")["backend"] == "llama.cpp"
    e.classify(mail, "base")
    assert loads == ["tuned", "chat", "base"]
    assert e.status()["base"]["bei_bedarf"] is False


def test_without_tuned_gguf_base_loads_at_start(tmp_path, monkeypatch):
    e, loads = _engine(tmp_path, monkeypatch, with_tuned=False)
    assert loads[0] == "base" and e.tuned_is_base
    assert e.status()["base"]["bei_bedarf"] is False
