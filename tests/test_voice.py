import numpy as np

from edith.config.settings import Settings
from edith.core.engine import Engine
from edith.gui.main_window import MainWindow
from edith.voice import stt


def test_resample_and_silence():
    assert len(stt.resample(np.ones(48000, "float32"), 48000)) == 16000
    assert stt.transcribe(np.zeros(16000, "float32")) == ""


def test_speech_is_sent_to_the_engine(qtbot, monkeypatch):
    window = MainWindow(Engine(chat=lambda *a: {"content": "Hi there"}), Settings())
    qtbot.addWidget(window)
    monkeypatch.setattr(window.recorder, "start", lambda name: None)
    monkeypatch.setattr(window.recorder, "stop", lambda: None)
    monkeypatch.setattr(stt, "transcribe", lambda audio: "hello edith")
    window.toggle_mic()
    window.toggle_mic()
    qtbot.waitUntil(lambda: "Hi there" in window.history.toPlainText())
    assert "hello edith" in window.history.toPlainText()
