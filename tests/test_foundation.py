from edith.config.settings import Settings, load_settings
from edith.core.engine import Engine
from edith.gui.main_window import MainWindow


def test_missing_and_broken_settings_use_defaults(tmp_path):
    assert load_settings(tmp_path / "none.toml") == Settings()
    bad = tmp_path / "bad.toml"
    bad.write_text("model = ")
    assert load_settings(bad) == Settings()


def test_engine_help():
    assert "weather" in Engine().reply("Help")


def test_typed_message_is_shown_as_plain_text(qtbot):
    def fake(*args):
        return {"role": "assistant", "content": "**Bold** reply\n\n- one\n- two"}

    window = MainWindow(Engine(chat=fake), Settings())
    qtbot.addWidget(window)
    window.input.setText("<b>help</b>")
    window.send()
    qtbot.waitUntil(window.input.isEnabled)
    assert "<b>help</b>" in window.history.toPlainText()
    assert window.input.text() == ""
    shown = window.history.toPlainText()
    assert "Bold reply" in shown and "**" not in shown
