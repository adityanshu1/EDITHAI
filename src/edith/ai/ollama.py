import json
import logging
import shutil
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:11434"


def start_server() -> bool:
    """Run the fixed command 'ollama serve' and wait until it answers."""
    program = shutil.which("ollama")
    if not program:
        return False
    logging.getLogger(__name__).info("Starting Ollama")
    subprocess.Popen([program, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(30):
        try:
            with urlopen(f"{BASE}/api/version", timeout=1):
                return True
        except (URLError, TimeoutError):
            time.sleep(0.5)
    return False


def _post(body: dict) -> dict:
    request = Request(f"{BASE}/api/chat", json.dumps(body).encode(),
                      {"Content-Type": "application/json"})
    with urlopen(request, timeout=300) as response:
        return json.load(response)["message"]


def chat(model: str, messages: list, tools: list) -> dict:
    body = {"model": model, "messages": messages, "tools": tools, "stream": False,
            "think": False, "keep_alive": "30m",
            "options": {"num_ctx": 8192, "temperature": 0.2}}
    try:
        return _post(body)
    except HTTPError:
        raise
    except URLError:  # not running: start it once and retry
        if not start_server():
            raise
        return _post(body)
