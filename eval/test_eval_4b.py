"""The 4B eval path must use the app's prompt: no empty think block for the non-hybrid 4B."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_eval import LlamaBackend  # noqa: E402

MAIL = {"kanal": "mail", "absender": "a@example.de", "betreff": "Test", "text": "Hallo", "eingang": "2026-11-29"}


def backend(think: bool) -> LlamaBackend:
    b = object.__new__(LlamaBackend)  # no model load in the test
    b.think = think
    return b


def test_1_7b_prompt_keeps_the_empty_think_block():
    assert backend(True).prompt(MAIL).endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n")


def test_4b_prompt_matches_the_app_without_think_block():
    p = backend(False).prompt(MAIL)
    assert p.endswith("<|im_start|>assistant\n") and "<think>" not in p
