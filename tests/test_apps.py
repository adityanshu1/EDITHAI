from edith.core.engine import Engine
from edith.tools import apps


def test_app_names_match_sensibly():
    names = ["Notepad", "Notepad++", "Google Chrome", "Visual Studio Code"]
    assert apps.matches("notepad", names) == ["Notepad"]
    assert apps.matches("vs code", names) == ["Visual Studio Code"]
    assert apps.matches("chrome", names) == ["Google Chrome"]
    assert apps.matches("", names) == []


def test_document_title_does_not_match(monkeypatch):
    monkeypatch.setattr(apps, "windows", lambda: [
        (1, "Notepad tips - Google Chrome", "chrome.exe"),
        (2, "a.txt - Notepad", "Notepad.exe")])
    assert [w[0] for w in apps.find_windows("notepad")] == [2]
    assert [w[0] for w in apps.find_windows("chrome")] == [1]
    assert "error" in apps.close_app("spotify")


def test_web_results_cannot_trigger_app_control():
    engine = Engine()
    engine.used = ["web_search"]
    assert "separate message" in engine._run("close_app", {"name": "notepad"})["error"]
