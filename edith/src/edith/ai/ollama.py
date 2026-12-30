import json
from urllib.request import Request, urlopen

URL = "http://127.0.0.1:11434/api/chat"


def chat(model: str, messages: list, tools: list) -> dict:
    body = {"model": model, "messages": messages, "tools": tools, "stream": False,
            "think": False, "keep_alive": "30m",
            "options": {"num_ctx": 8192, "temperature": 0.2}}
    request = Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urlopen(request, timeout=300) as response:
        return json.load(response)["message"]
