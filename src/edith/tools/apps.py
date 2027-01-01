"""Open, find and manage apps. Only fixed commands run; no shell text from the model."""
import ctypes
import json
import os
import subprocess
import time

import psutil

ALIASES = {"vs code": "visual studio code", "vscode": "visual studio code",
           "chrome": "google chrome", "edge": "microsoft edge"}
SHOW = {"minimize": 6, "maximize": 3, "restore": 9}
_apps: dict[str, str] = {}


def installed_apps() -> dict[str, str]:
    """{name: app id} from the Start menu, including Store apps."""
    if not _apps:
        command = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
                   "Get-StartApps | ConvertTo-Json")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", command],
                             capture_output=True, encoding="utf-8", timeout=30, check=True,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        _apps.update({a["Name"]: a["AppID"] for a in json.loads(out)})
    return _apps


def matches(query: str, names) -> list[str]:
    """Best matches only: exact, then start of name, then whole words."""
    query = ALIASES.get(query.lower().strip(), query.lower().strip())
    if not query:
        return []
    for test in (lambda n: n == query, lambda n: n.startswith(query),
                 lambda n: f" {query} " in f" {n} "):
        found = [n for n in names if test(n.lower())]
        if found:
            return sorted(found, key=len)
    return []


def windows() -> list[tuple[int, str, str]]:
    """Visible windows as (handle, title, process name)."""
    from ctypes import wintypes
    user32, found = ctypes.windll.user32, []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(handle, _):
        length = user32.GetWindowTextLengthW(handle)
        if user32.IsWindowVisible(handle) and length:
            title = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(handle, title, length + 1)
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
            if pid.value != os.getpid() and title.value != "Program Manager":
                try:
                    found.append((handle, title.value, psutil.Process(pid.value).name()))
                except psutil.Error:
                    pass
        return True

    user32.EnumWindows(visit, 0)
    return found


def find_windows(name: str) -> list[tuple[int, str, str]]:
    query = ALIASES.get(name.lower().strip(), name.lower().strip())
    short = name.lower().replace(" ", "")
    everything = windows()
    by_process = [w for w in everything
                  if w[2].lower().removesuffix(".exe") in (short, query.replace(" ", ""))]
    # Otherwise use the app part of "document - App", not the document name.
    return by_process or [w for w in everything
                          if matches(query, [w[1].split(" - ")[-1]])]


def open_app(name: str) -> dict:
    found = matches(name, installed_apps())
    if not found:
        return {"error": f"No installed app matches {name}"}
    subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{installed_apps()[found[0]]}"])
    for _ in range(12):
        time.sleep(0.5)
        if find_windows(found[0]) or find_windows(name):
            return {"done": f"{found[0]} is open"}
    return {"unverified": f"Asked Windows to open {found[0]}, but saw no window yet"}


def app_status(name: str) -> dict:
    short = name.lower().replace(" ", "")
    running = bool(find_windows(name)) or any(
        (p.info["name"] or "").lower().removesuffix(".exe") == short
        for p in psutil.process_iter(["name"]))
    return {"app": name, "running": running}


def close_app(name: str) -> dict:
    found = find_windows(name)
    if not found:
        return {"error": f"I found no open window for {name}"}
    for handle, _, _ in found:
        ctypes.windll.user32.PostMessageW(handle, 0x0010, 0, 0)  # WM_CLOSE, never force
    time.sleep(1.5)
    if find_windows(name):
        return {"unverified": "Asked it to close. It is still open; it may want you to save."}
    return {"done": f"Closed {len(found)} window(s) of {name}"}


def window_action(name: str, action: str) -> dict:
    if action not in (*SHOW, "focus"):
        return {"error": "Unknown action"}
    found = find_windows(name)
    if not found:
        return {"error": f"I found no open window for {name}"}
    user32, handle = ctypes.windll.user32, found[0][0]
    if action != "focus":
        user32.ShowWindow(handle, SHOW[action])
        return {"done": f"{action}: {name}"}
    if user32.IsIconic(handle):
        user32.ShowWindow(handle, SHOW["restore"])
    if not user32.SetForegroundWindow(handle):
        return {"unverified": "Windows blocked switching; click it on the taskbar."}
    return {"done": f"Switched to {name}"}


def _spec(function, description: str, **extra) -> tuple:
    properties = {"name": {"type": "string", "description": "App name"}, **extra}
    return function, {"type": "function", "function": {
        "name": function.__name__, "description": description,
        "parameters": {"type": "object", "properties": properties,
                       "required": list(properties)}}}


TOOLS = {
    "open_app": _spec(open_app, "Open an installed app."),
    "close_app": _spec(close_app, "Close an app's windows, only when the user asks."),
    "app_status": _spec(app_status, "Check whether an app is running."),
    "window_action": _spec(window_action, "Minimize, maximize, restore or switch to an app's window.",
                           action={"type": "string", "enum": [*SHOW, "focus"]}),
}
CONTROL = {"open_app", "close_app", "window_action"}
