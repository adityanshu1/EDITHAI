from urllib.error import URLError

from edith.core.engine import Engine


def test_tool_call_result_goes_back_to_model():
    seen = []

    def fake(model, messages, tools):
        seen.append(list(messages))
        if len(seen) == 1:
            return {"role": "assistant", "content": "", "tool_calls": [
                {"function": {"name": "current_datetime", "arguments": {}}}]}
        return {"role": "assistant", "content": "Done"}

    engine = Engine(chat=fake)
    assert engine.reply("what day is it today") == "Done"
    assert engine.used == ["current_datetime"]
    assert seen[1][-1]["role"] == "tool"


def test_ollama_down_and_web_off():
    def down(*args):
        raise URLError("refused")

    assert "Ollama" in Engine(chat=down).reply("hello")
    assert "error" in Engine(web=False)._run("web_search", {"query": "x"})
