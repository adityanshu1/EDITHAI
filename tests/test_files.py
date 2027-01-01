import pytest

from edith.config.settings import Settings
from edith.core.engine import Engine
from edith.gui.main_window import MainWindow
from edith.tools import files


@pytest.fixture
def box(tmp_path, monkeypatch):
    root = tmp_path / "Documents"
    root.mkdir()
    monkeypatch.setattr(files, "roots", lambda: [root.resolve()])
    (root / "resume.pdf").write_text("x")
    return root.resolve()


def test_find_copy_and_never_overwrite(box):
    assert files.find_files("resume", "pdf")["total"] == 1
    files.make_folder("Documents/old")
    files.copy_path("Documents/resume.pdf", "Documents/old")
    with pytest.raises(FileExistsError):
        files.copy_path("Documents/resume.pdf", "Documents/old")


def test_outside_folders_are_refused(box):
    with pytest.raises(PermissionError):
        files.safe(str(box / ".." / "secret.txt"))
    with pytest.raises(PermissionError):
        files.move_path("Documents", "Documents/x")


def test_delete_waits_for_a_click(box, qtbot, monkeypatch):
    engine = Engine()
    window = MainWindow(engine, Settings())
    qtbot.addWidget(window)
    deleted = []
    monkeypatch.setattr(files, "trash", deleted.append)
    engine.pending = [engine._run("delete_path", {"path": str(box / "resume.pdf")})["confirm_delete"]]
    monkeypatch.setattr(window, "ask_delete", lambda path: False)
    window.confirm_pending()
    assert not deleted and (box / "resume.pdf").exists()
