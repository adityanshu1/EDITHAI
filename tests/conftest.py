import pytest

from edith.speech import tts


@pytest.fixture(autouse=True)
def silent(monkeypatch):
    """Tests never download the voice model or play audio."""
    monkeypatch.setattr(tts.Speaker, "say", lambda self, text, done: None)
