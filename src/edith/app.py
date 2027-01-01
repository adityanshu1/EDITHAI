import logging
import os
import sys

from PySide6.QtWidgets import QApplication

from edith.config.settings import load_settings
from edith.core.engine import Engine
from edith.gui.main_window import MainWindow
from edith.gui.theme import STYLE
from edith.logs.setup import setup_logging


def main() -> int:
    # A desktop shortcut uses pythonw, which has no console to write to.
    sys.stdout = sys.stdout or open(os.devnull, "w")
    sys.stderr = sys.stderr or open(os.devnull, "w")
    setup_logging()
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    settings = load_settings()
    engine = Engine(settings.model, settings.web_access == "on")
    window = MainWindow(engine, settings)
    window.show()
    logging.getLogger(__name__).info("EDITH started")
    return app.exec()
