# EDITH (model and live tools)

Run in PowerShell from this folder (needs Python 3.11):

    py -3.11 -m venv .venv
    .\.venv\Scripts\python -m pip install -e ".[dev]"
    .\.venv\Scripts\python -m pytest -v
    .\.venv\Scripts\python -m edith

Version control:

    git init
    git add .
    git commit -m "Phase 3: project foundation"

Works now: chat with the local model; time, PC stats, weather, web search.
Not built yet: saved memory, voice, app and file control, installer.

Weather and web search send your query over the internet. To stop this, put web_access = "off" in %LOCALAPPDATA%\\EDITH\\settings.toml
