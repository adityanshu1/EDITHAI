from edith.config.settings import Settings
from edith.core.engine import Engine
from edith.gui.main_window import MainWindow
from edith.voice import wake


def test_wake_phrase():
    assert wake.parse("Hey, Edith. What's the time?") == "What's the time?"
    assert wake.parse("Hey Edith.") == ""
    assert wake.parse("I will edit the file") is None


def test_only_addressed_speech_is_answered(qtbot):
    engine = Engine(chat=lambda *a: {"content": "Sure"})
    window = MainWindow(engine, Settings(wake="on"))
    window.wake_timer.stop()  # no real microphone in tests
    qtbot.addWidget(window)
    window.on_woke("we should leave soon")
    assert window.history.toPlainText() == ""
    window.on_woke("Hey Edith, tell me a joke")
    qtbot.waitUntil(lambda: "Sure" in window.history.toPlainText())
