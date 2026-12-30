import threading

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from edith.voice import devices


class SettingsPage(QWidget):
    selected = Signal(str)
    tested = Signal(str)

    def __init__(self, microphone: str) -> None:
        super().__init__()
        self.wanted = microphone
        self.box = QComboBox()
        self.result = QLabel()
        self.result.setWordWrap(True)
        refresh = QPushButton("Refresh")
        self.test_button = QPushButton("Test (3 seconds)")
        refresh.clicked.connect(lambda: self.load(True))
        self.test_button.clicked.connect(self.run_test)
        self.box.activated.connect(self.choose)
        self.tested.connect(self.finish_test)

        buttons = QHBoxLayout()
        buttons.addWidget(refresh)
        buttons.addWidget(self.test_button)
        buttons.addStretch()
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Microphone"))
        layout.addWidget(self.box)
        layout.addLayout(buttons)
        layout.addWidget(self.result)
        layout.addStretch()
        self.refresh_button = refresh
        self.load()

    def load(self, refresh: bool = False) -> None:
        names = devices.list_microphones(refresh)
        self.box.clear()
        self.box.addItem("Windows default", "")
        for name in names:
            self.box.addItem(f"{devices.kind(name)}: {name}", name)
        if self.wanted and self.wanted not in names:
            self.box.addItem(f"Not connected: {self.wanted}", self.wanted)
        self.box.setCurrentIndex(max(self.box.findData(self.wanted), 0))

    def choose(self) -> None:
        self.wanted = self.box.currentData()
        self.result.setText("Saved.")
        self.selected.emit(self.wanted)

    def run_test(self) -> None:
        for widget in (self.box, self.refresh_button, self.test_button):
            widget.setEnabled(False)
        self.result.setText("Speak now. Playback follows.")
        name = self.wanted
        threading.Thread(
            target=lambda: self.tested.emit(devices.test_microphone(name)), daemon=True
        ).start()

    def finish_test(self, message: str) -> None:
        self.result.setText(message)
        for widget in (self.box, self.refresh_button, self.test_button):
            widget.setEnabled(True)
