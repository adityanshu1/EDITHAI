import threading
from urllib.error import URLError

from PySide6.QtGui import QTextCursor

from edith.ai import ollama
from edith.config.settings import Settings
from edith.core.engine import Engine
from edith.gui.main_window import MainWindow
from edith.speech import tts


def test_links_are_amber(qtbot):
    window = MainWindow(Engine(), Settings())
    qtbot.addWidget(window)
    window.show_answer("**Sources**\n\n- [Example](https://example.com)")
    cursor = window.history.document().find("Example")
    assert isinstance(cursor, QTextCursor)
    assert cursor.charFormat().foreground().color().name() == "#ffc66d"


def test_ollama_is_started_then_retried(monkeypatch):
    calls = []

    def post(body):
        calls.append(body)
        if len(calls) == 1:
            raise URLError("refused")
        return {"content": "ok"}

    monkeypatch.setattr(ollama, "_post", post)
    monkeypatch.setattr(ollama, "start_server", lambda: True)
    assert ollama.chat("m", [], []) == {"content": "ok"}


def test_reply_plays_through_one_stream_with_a_padded_end():
    spoken, streams, written = [], [], []

    class Model:
        def create(self, text, **_):
            spoken.append(text)
            return [0.5] * 24000, 24000

    class Stream:
        def __init__(self, **_):
            streams.append(self)

        def write(self, block):
            written.extend(block[:, 0])

        def start(self):
            pass

        stop = close = start

    class Audio:
        OutputStream = Stream

    speaker = tts.Speaker()
    speaker._model = Model()
    speaker._play(Audio(), "I am fine. How are you?", threading.Event())
    assert spoken == ["I am fine. How are you?"]
    assert len(streams) == 1
    assert written[-12000:] == [0] * 12000
