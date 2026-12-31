from edith.speech import tts
from edith.voice import stt


def test_sources_and_symbols_are_not_spoken():
    text = "**Hi** there\n- [a link](https://x.y)\n\n**Sources**\n\n- https://z.example"
    assert tts.clean(text) == "Hi there\na link"


def test_stops_after_a_pause_not_during_speech():
    end = stt.Endpointer()
    assert not end.feed(0.002, 0.5)
    assert not any(end.feed(0.2, 0.1) for _ in range(20))
    assert not end.feed(0.002, 1.0)
    assert end.feed(0.002, 0.6)


def test_gives_up_when_nobody_speaks():
    end = stt.Endpointer()
    assert not end.feed(0.002, 7)
    assert end.feed(0.002, 1.5)
