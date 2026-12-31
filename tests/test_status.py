from edith.tools import live


def test_ollama_status_reports_the_real_state(monkeypatch):
    monkeypatch.setattr(live, "_get_json", lambda *a: {"models": [{"name": "qwen3.5:4b"}]})
    assert live.ollama_status() == "running; models loaded: qwen3.5:4b"

    def refused(*a):
        raise ConnectionRefusedError

    monkeypatch.setattr(live, "_get_json", refused)
    assert live.ollama_status() == "not running"
