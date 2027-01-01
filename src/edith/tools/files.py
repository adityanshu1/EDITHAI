"""File tools, limited to your own folders. Nothing is ever overwritten."""
import os
import shutil
import time
from pathlib import Path

NAMES = ("Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos")
RUNNABLE = {".exe", ".bat", ".cmd", ".com", ".ps1", ".vbs", ".js", ".msi", ".lnk",
            ".scr", ".reg", ".jar", ".hta", ".py", ".pyw", ".wsf", ".url"}
TYPES = {"pdf": (".pdf",), "image": (".png", ".jpg", ".jpeg", ".webp", ".gif"),
         "video": (".mp4", ".mkv", ".mov"), "audio": (".mp3", ".wav", ".m4a"),
         "document": (".docx", ".doc", ".txt", ".pdf", ".md"),
         "spreadsheet": (".xlsx", ".csv"), "presentation": (".pptx",)}
extra: list[Path] = []


def configure(folders: str) -> None:
    extra[:] = [Path(f.strip()).resolve() for f in folders.split(";") if f.strip()]


def roots() -> list[Path]:
    home = Path.home()
    usual = [base / n for base in (home, home / "OneDrive") for n in NAMES]
    return [p.resolve() for p in usual if p.is_dir()] + [p for p in extra if p.is_dir()]


def safe(path: str) -> Path:
    """Resolve a path and refuse anything outside the allowed folders."""
    p = Path(path).expanduser()
    if not p.is_absolute():
        first = p.parts[0].lower() if p.parts else ""
        base = next((r for r in roots() if r.name.lower() == first), None)
        if not base:
            raise PermissionError("Use a full path, or start with a folder such as Downloads")
        p = base.joinpath(*p.parts[1:])
    p = p.resolve()
    if not any(p == r or p.is_relative_to(r) for r in roots()):
        raise PermissionError("That is outside your allowed folders")
    return p


def find_files(query: str, file_type: str = "", folder: str = "") -> dict:
    words, suffixes = query.lower().split(), TYPES.get(file_type.lower())
    if file_type and not suffixes:
        suffixes = ("." + file_type.lower().lstrip("."),)
    found, end = [], time.monotonic() + 10
    for root in ([safe(folder)] if folder else roots()):
        for here, folders, names in os.walk(root):
            folders[:] = [f for f in folders
                          if not f.startswith(".") and f not in ("node_modules", "venv")]
            for name in names + ([] if suffixes else folders):
                low = name.lower()
                if all(w in low for w in words) and (not suffixes or low.endswith(suffixes)):
                    found.append(Path(here) / name)
            if time.monotonic() > end:
                break
    found.sort(key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
    return {"total": len(found), "newest": [str(p) for p in found[:15]]}


def open_path(path: str) -> dict:
    p = safe(path)
    if not p.exists():
        return {"error": "Not found"}
    if p.suffix.lower() in RUNNABLE:
        return {"error": "I do not run programs or scripts from files"}
    os.startfile(p)
    return {"done": f"Opened {p}"}


def make_folder(path: str) -> dict:
    p = safe(path)
    p.mkdir(parents=True)
    return {"done": f"Created {p}"}


def _target(source: str, target: Path) -> tuple[Path, Path]:
    old = safe(source)
    if old in roots():
        raise PermissionError("I will not change a main folder")
    if not old.exists():
        raise FileNotFoundError(source)
    if target.is_dir():
        target = target / old.name
    if target.exists():
        raise FileExistsError(f"{target} already exists")
    return old, target


def rename_path(path: str, new_name: str) -> dict:
    if Path(new_name).name != new_name or new_name in ("", ".", ".."):
        return {"error": "Give only a new name, not a path"}
    new = safe(path).with_name(new_name)
    if new.exists():
        return {"error": f"{new} already exists"}
    old, new = _target(path, new)
    old.rename(new)
    return {"done": f"Renamed to {new}"}


def copy_path(path: str, destination: str) -> dict:
    old, new = _target(path, safe(destination))
    (shutil.copytree if old.is_dir() else shutil.copy2)(old, new)
    return {"done": f"Copied to {new}"}


def move_path(path: str, destination: str) -> dict:
    old, new = _target(path, safe(destination))
    shutil.move(old, new)
    return {"done": f"Moved to {new}"}


def delete_path(path: str) -> dict:
    """Only asks. The window performs the deletion after your click."""
    p = safe(path)
    if p in roots() or not p.exists():
        return {"error": "Not found, or a main folder"}
    return {"confirm_delete": str(p), "note": "NOT deleted yet. A confirmation box will appear."}


def trash(path: str) -> None:
    from send2trash import send2trash
    p = safe(path)
    if p in roots():
        raise PermissionError("I will not delete a main folder")
    send2trash(str(p))


def _spec(function, description: str, required: str, optional: str = "") -> tuple:
    names = required.split() + optional.split()
    return function, {"type": "function", "function": {
        "name": function.__name__, "description": description,
        "parameters": {"type": "object", "required": required.split(),
                       "properties": {n: {"type": "string"} for n in names}}}}


TOOLS = {f[0].__name__: f for f in (
    _spec(find_files, "Search the user's files by words in the name. query may be empty. "
          "file_type: pdf, image, video, audio, document or an extension.", "query", "file_type folder"),
    _spec(open_path, "Open a file or folder.", "path"),
    _spec(make_folder, "Create a folder, e.g. Desktop/Projects.", "path"),
    _spec(rename_path, "Rename a file or folder.", "path new_name"),
    _spec(copy_path, "Copy a file or folder.", "path destination"),
    _spec(move_path, "Move a file or folder.", "path destination"),
    _spec(delete_path, "Request deletion to the Recycle Bin.", "path"))}
CONTROL = set(TOOLS) - {"find_files"}
