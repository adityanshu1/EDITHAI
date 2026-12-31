"""Read-only tools that give the model current information."""
import json
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from xml.etree import ElementTree

import psutil


def current_datetime() -> dict:
    return {"now": datetime.now().astimezone().strftime("%A %d %B %Y, %H:%M %Z")}


def ollama_status() -> str:
    try:
        models = _get_json("http://127.0.0.1:11434/api/ps", {}).get("models", [])
    except OSError:
        return "not running"
    loaded = ", ".join(m["name"] for m in models) or "none"
    return f"running; models loaded: {loaded}"


def system_status() -> dict:
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(Path.home().anchor)
    battery = psutil.sensors_battery()
    data = {
        "ollama": ollama_status(),
        "cpu_percent": psutil.cpu_percent(interval=0.5),
        "ram_used_gb": round((memory.total - memory.available) / 2**30, 1),
        "ram_total_gb": round(memory.total / 2**30, 1),
        "system_drive_free_gb": round(disk.free / 2**30, 1),
        "battery_percent": round(battery.percent) if battery else None,
        "charging": battery.power_plugged if battery else None,
    }
    try:
        import pynvml
        pynvml.nvmlInit()
        gpu = pynvml.nvmlDeviceGetHandleByIndex(0)
        data["gpu_temp_c"] = pynvml.nvmlDeviceGetTemperature(gpu, pynvml.NVML_TEMPERATURE_GPU)
        data["gpu_percent"] = pynvml.nvmlDeviceGetUtilizationRates(gpu).gpu
    except Exception:  # no NVIDIA driver or unsupported sensor
        data["gpu"] = "unavailable"
    return data


def _get_json(url: str, params: dict) -> dict:
    with urlopen(f"{url}?{urlencode(params)}", timeout=15) as response:
        return json.load(response)


def weather(city: str) -> dict:
    found = _get_json("https://geocoding-api.open-meteo.com/v1/search",
                      {"name": city, "count": 1}).get("results")
    if not found:
        return {"error": f"No place called {city}"}
    place = found[0]
    data = _get_json("https://api.open-meteo.com/v1/forecast", {
        "latitude": place["latitude"], "longitude": place["longitude"], "timezone": "auto",
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,precipitation,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "forecast_days": 3,
    })
    return {"place": f"{place['name']}, {place.get('country', '')}",
            "current": data["current"], "units": data["current_units"],
            "daily": data["daily"], "sources": ["https://open-meteo.com"]}


def web_search(query: str) -> dict:
    from ddgs import DDGS
    hits = list(DDGS().text(query, max_results=5))
    if not hits:
        return {"error": "The search returned nothing"}
    return {"results": [{"title": h["title"], "text": h["body"]} for h in hits],
            "sources": [h["href"] for h in hits[:3]]}


def parse_news(xml: bytes) -> dict:
    """Turn a news RSS feed into the newest six headlines."""
    items = []
    for item in ElementTree.fromstring(xml).iter("item"):
        title, link, date = (item.findtext(k, "") for k in ("title", "link", "pubDate"))
        if title and link and date:
            items.append((parsedate_to_datetime(date), title, link))
    items.sort(reverse=True)
    if not items:
        return {"error": "No recent news found"}
    return {"headlines": [{"date": f"{d:%d %B %Y}", "title": t} for d, t, _ in items[:6]],
            "sources": [f"[{t.replace('[', '(').replace(']', ')')}]({u})" for _, t, u in items[:6]]}


def news(query: str) -> dict:
    params = {"q": f"{query} when:30d", "hl": "en-IN", "gl": "IN", "ceid": "IN:en"}
    with urlopen(f"https://news.google.com/rss/search?{urlencode(params)}", timeout=15) as response:
        return parse_news(response.read())


def _spec(name: str, description: str, argument: str | None = None) -> dict:
    properties = {argument: {"type": "string"}} if argument else {}
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties,
                       "required": list(properties)}}}


TOOLS = {
    "current_datetime": (current_datetime, _spec("current_datetime", "Current local date and time.")),
    "system_status": (system_status, _spec("system_status", "Live CPU, RAM, GPU, disk, battery and whether Ollama (your own model server) is running.")),
    "weather": (weather, _spec("weather", "Current weather and 3-day forecast for a city.", "city")),
    "news": (news, _spec("news", "Recent news headlines with dates. Headlines only: do not add details.", "query")),
    "web_search": (web_search, _spec("web_search", "Search the web for news, prices, scores, people in office and other facts that change.", "query")),
}
WEB_TOOLS = {"weather", "news", "web_search"}
