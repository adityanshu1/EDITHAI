from edith.config.settings import Settings, load_settings, save_settings
from edith.gui.settings_page import SettingsPage
from edith.voice import devices


def test_choice_survives_restart(tmp_path):
    path = tmp_path / "s.toml"
    chosen = Settings(model="qwen3.5:4b", microphone='Headset "A" (Hands-Free)')
    save_settings(chosen, path)
    assert load_settings(path) == chosen


def test_kind_guess():
    assert devices.kind("Microphone Array (Realtek)") == "Built-in"
    assert devices.kind("Headset (Buds Hands-Free)") == "Bluetooth"


def test_disconnected_choice_is_kept(qtbot, monkeypatch):
    monkeypatch.setattr(devices, "list_microphones", lambda refresh=False: {"Mic Array": 1})
    page = SettingsPage("My Buds")
    qtbot.addWidget(page)
    assert page.box.currentData() == "My Buds"
    assert "Not connected" in page.box.currentText()
