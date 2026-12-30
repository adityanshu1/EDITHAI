import logging
import threading
from dataclasses import replace
from html import escape

from PySide6.QtCore import QTimer, QUrl, Signal
from PySide6.QtGui import (
    QDesktopServices, QTextBlockFormat, QTextCharFormat, QTextCursor,
    QTextDocument, QTextDocumentFragment,
)

from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QMainWindow,
    QPushButton, QStackedWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from edith.config.settings import Settings, save_settings
from edith.core.engine import Engine
from edith.gui.settings_page import SettingsPage
from edith.voice import stt

# Page name -> roadmap phase that fills it (None means it works now).
PAGES = {"Chat": None, "System": 9, "Apps": 8, "Files": 8,
         "Tasks": 9, "Memory": 9, "Settings": 10}


class MainWindow(QMainWindow):
    answered = Signal(str)
    heard = Signal(str, str)  # text, error

    def __init__(self, engine: Engine, settings: Settings) -> None:
        super().__init__()
        self.engine, self.settings = engine, settings
        self.recorder = stt.Recorder()
        self.recording = False
        self.limit = QTimer(self)
        self.limit.setSingleShot(True)
        self.limit.timeout.connect(self.toggle_mic)
        self.setWindowTitle("EDITH")
        self.resize(1000, 680)
        self.setMinimumSize(640, 440)

        self.nav = QListWidget()
        self.nav.addItems(list(PAGES))
        brand = QLabel("EDITH")
        brand.setObjectName("brand")
        rail = QVBoxLayout()
        rail.addWidget(brand)
        rail.addWidget(self.nav)
        side = QWidget()
        side.setLayout(rail)
        side.setFixedWidth(170)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._chat_page())
        for name, phase in list(PAGES.items())[1:-1]:
            self.pages.addWidget(QLabel(f"  {name} is not built yet. It arrives in phase {phase}."))
        self.settings_page = SettingsPage(self.settings.microphone)
        self.settings_page.selected.connect(self.set_microphone)
        self.pages.addWidget(self.settings_page)
        self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.nav.setCurrentRow(0)

        root = QWidget()
        layout = QHBoxLayout(root)
        layout.addWidget(side)
        layout.addWidget(self.pages, 1)
        self.setCentralWidget(root)
        self.answered.connect(self.show_answer)
        self.heard.connect(self.on_heard)
        self.show_status()

    def show_status(self) -> None:
        self.statusBar().showMessage(
            f"Mic: {self.settings.microphone or 'Windows default'}   |   "
            f"Speaker: not set up   |   Model: {self.settings.model}"
        )

    def set_microphone(self, name: str) -> None:
        self.settings = replace(self.settings, microphone=name)
        save_settings(self.settings)
        self.show_status()

    def _chat_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.history = QTextBrowser()
        self.history.setPlaceholderText("Type help to see what EDITH can do.")
        self.history.setOpenLinks(False)
        self.history.anchorClicked.connect(self.open_link)
        self.input = QLineEdit()
        self.input.setPlaceholderText("Type a command")
        self.input.returnPressed.connect(self.send)
        send = QPushButton("Send")
        send.clicked.connect(self.send)
        row = QHBoxLayout()
        row.addWidget(self.input, 1)
        self.mic = QPushButton("Mic")
        self.mic.clicked.connect(self.toggle_mic)
        row.addWidget(self.mic)
        row.addWidget(send)
        layout.addWidget(self.history, 1)
        layout.addLayout(row)
        return page

    def send(self) -> None:
        text = self.input.text().strip()
        if not text or not self.input.isEnabled():
            return
        self.input.clear()
        self.input.setEnabled(False)
        self.mic.setEnabled(False)
        self.input.setPlaceholderText("EDITH is thinking...")
        self._say(f"<b>{escape(self.settings.user_name)}:</b> {escape(text)}")
        threading.Thread(
            target=lambda: self.answered.emit(self.engine.reply(text)), daemon=True
        ).start()

    def show_answer(self, answer: str) -> None:
        self._say("<b style='color:#6FE3F2'>EDITH:</b>")
        cursor = self.history.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertBlock(QTextBlockFormat(), QTextCharFormat())
        features = QTextDocument.MarkdownFeature
        cursor.insertFragment(QTextDocumentFragment.fromMarkdown(
            answer.replace("![", "["),  # never load images
            features.MarkdownDialectGitHub | features.MarkdownNoHTML,
        ))
        bar = self.history.verticalScrollBar()
        bar.setValue(bar.maximum())
        self.input.setEnabled(True)
        self.mic.setEnabled(True)
        self.input.setPlaceholderText("Type a command")
        self.input.setFocus()

    def toggle_mic(self) -> None:
        if not self.recording:
            try:
                self.recorder.start(self.settings.microphone)
            except Exception as error:
                logging.getLogger(__name__).exception("Recording failed")
                self.show_answer(f"I could not use the microphone: {error}")
                return
            self.recording = True
            self.mic.setText("Stop")
            self.input.setEnabled(False)
            self.input.setPlaceholderText("Listening... click Stop when you finish")
            self.limit.start(30_000)
            return
        self.recording = False
        self.limit.stop()
        self.mic.setText("Mic")
        self.mic.setEnabled(False)
        self.input.setPlaceholderText("Transcribing...")
        threading.Thread(target=self._transcribe, daemon=True).start()

    def _transcribe(self) -> None:
        try:
            self.heard.emit(stt.transcribe(self.recorder.stop()), "")
        except Exception as error:
            logging.getLogger(__name__).exception("Transcription failed")
            self.heard.emit("", f"Speech recognition failed: {error}")

    def on_heard(self, text: str, error: str) -> None:
        self.input.setEnabled(True)
        self.mic.setEnabled(True)
        self.input.setPlaceholderText("Type a command")
        if text:
            self.input.setText(text)
            self.send()
        else:
            self.show_answer(error or "I did not hear any speech. Try again.")

    def open_link(self, url: QUrl) -> None:
        if url.scheme() in ("http", "https"):
            QDesktopServices.openUrl(url)

    def _say(self, html: str) -> None:
        cursor = self.history.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if not self.history.document().isEmpty():
            cursor.insertBlock(QTextBlockFormat(), QTextCharFormat())
        cursor.insertHtml(html)
