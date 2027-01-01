import logging
import threading
import time
from dataclasses import replace
from html import escape

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QColor, QDesktopServices, QTextBlockFormat, QTextCharFormat, QTextCursor,
    QTextDocument, QTextDocumentFragment,
)

from PySide6.QtWidgets import (
    QCheckBox, QMessageBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMainWindow,
    QPushButton, QStackedWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from edith.config.settings import Settings, save_settings
from edith.core.engine import Engine
from edith.gui.settings_page import SettingsPage
from edith.speech import tts
from edith.tools import files
from edith.voice import stt, wake

# Page name -> roadmap phase that fills it (None means it works now).
PAGES = {"Chat": None, "System": 9, "Apps": 8, "Files": 8,
         "Tasks": 9, "Memory": 9, "Settings": 10}


class MainWindow(QMainWindow):
    answered = Signal(str)
    heard = Signal(str, str)  # text, error
    spoken = Signal(int, str)  # reply number, error
    woke = Signal(str)  # what the wake listener heard

    def __init__(self, engine: Engine, settings: Settings) -> None:
        super().__init__()
        self.engine, self.settings = engine, settings
        self.recorder = stt.Recorder()
        self.recording = False
        self.speaker = tts.Speaker()
        self.speaking = False
        self.voice_id = 0
        self.listener = stt.Recorder()  # hands-free "Hey EDITH"
        self.checking = False
        self.follow_up = 0.0
        self.wake_timer = QTimer(self)
        self.wake_timer.timeout.connect(self.wake_tick)
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.check_silence)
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
        voice = QCheckBox("Speak replies (af_bella)")
        voice.setChecked(self.settings.speak == "on")
        voice.toggled.connect(self.set_speak)
        self.settings_page.layout().insertWidget(0, voice)
        self.wake_box = QCheckBox('Listen for "Hey EDITH" (microphone stays on)')
        self.wake_box.setChecked(self.settings.wake == "on")
        self.wake_box.toggled.connect(self.set_wake)
        self.settings_page.layout().insertWidget(1, self.wake_box)
        self.folders = QLineEdit(self.settings.folders)
        self.folders.setPlaceholderText(r"Extra folders EDITH may use, e.g. D:\College; D:\Projects")
        self.folders.editingFinished.connect(self.set_folders)
        self.settings_page.layout().insertWidget(2, self.folders)
        files.configure(self.settings.folders)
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
        self.spoken.connect(self.on_spoken)
        self.woke.connect(self.on_woke)
        self.wake_timer.start(200)
        self.show_status()

    def show_status(self) -> None:
        self.statusBar().showMessage(
            f"Mic: {self.settings.microphone or 'Windows default'}   |   "
            f"Voice: {'af_bella' if self.settings.speak == 'on' else 'off'}   |   Model: {self.settings.model}"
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

    def set_speak(self, on: bool) -> None:
        self.settings = replace(self.settings, speak="on" if on else "off")
        save_settings(self.settings)
        self.show_status()
        if not on:
            self.stop_voice()

    def set_folders(self) -> None:
        self.settings = replace(self.settings, folders=self.folders.text().strip())
        files.configure(self.settings.folders)
        save_settings(self.settings)

    def ask_delete(self, path: str) -> bool:
        box = QMessageBox(QMessageBox.Icon.Warning, "Confirm delete",
                          f"Move this to the Recycle Bin?\n\n{path}", parent=self)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        return box.exec() == QMessageBox.StandardButton.Yes

    def confirm_pending(self) -> None:
        while self.engine.pending:
            path = self.engine.pending.pop(0)
            if not self.ask_delete(path):
                self._say(f"Kept: {escape(path)}")
                continue
            try:
                files.trash(path)
                self._say(f"Moved to the Recycle Bin: {escape(path)}")
            except Exception as error:
                logging.getLogger(__name__).exception("Delete failed")
                self._say(f"Could not delete: {escape(str(error))}")

    def set_wake(self, on: bool) -> None:
        self.settings = replace(self.settings, wake="on" if on else "off")
        save_settings(self.settings)

    def wake_tick(self) -> None:
        """Listen only while EDITH is idle, so she never hears herself."""
        idle = (self.settings.wake == "on" and self.input.isEnabled()
                and not (self.recording or self.speaking or self.checking))
        if not idle:
            if self.listener.stream:
                self.listener.stop()
            return
        try:
            if not self.listener.stream:
                self.listener.start(self.settings.microphone)
            elif self.listener.done:
                spoke = self.listener.endpointer.spoke
                audio = self.listener.stop()
                if spoke:
                    self.checking = True
                    threading.Thread(target=self._check_wake, args=(audio,), daemon=True).start()
        except Exception as error:
            logging.getLogger(__name__).exception("Wake listening failed")
            self.wake_box.setChecked(False)
            self.show_answer(f"I stopped listening for my name: {error}")

    def _check_wake(self, audio) -> None:
        try:
            self.woke.emit(stt.transcribe(audio))
        except Exception:
            logging.getLogger(__name__).exception("Wake transcription failed")
            self.woke.emit("")

    def on_woke(self, text: str) -> None:
        self.checking = False
        if self.settings.wake != "on" or not self.input.isEnabled() or self.recording:
            return
        command = wake.parse(text)
        if command is None and time.monotonic() < self.follow_up:
            command = text.strip() or None
        if command is None:
            return  # not meant for EDITH; nothing is shown or saved
        if command:
            self.follow_up = 0.0
            self.input.setText(command)
            self.send()
        else:
            self.follow_up = time.monotonic() + 12
            self.show_answer("Yes?")

    def check_silence(self) -> None:
        if self.recording and self.recorder.done:
            self.toggle_mic()

    def stop_voice(self) -> None:
        self.voice_id += 1  # ignore the old reply's "finished" message
        self.speaker.stop()
        self.speaking = False
        self.mic.setText("Mic")

    def on_spoken(self, voice_id: int, error: str) -> None:
        if voice_id != self.voice_id:
            return
        self.speaking = False
        self.mic.setText("Mic")
        if error:
            self.statusBar().showMessage(f"Voice failed: {error}")

    def send(self) -> None:
        text = self.input.text().strip()
        if not text or not self.input.isEnabled():
            return
        self.stop_voice()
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
        self._colour_links()
        bar = self.history.verticalScrollBar()
        bar.setValue(bar.maximum())
        self.input.setEnabled(True)
        self.mic.setEnabled(True)
        self.input.setPlaceholderText("Type a command")
        self.input.setFocus()
        if self.engine.pending:
            QTimer.singleShot(0, self.confirm_pending)
        if self.settings.speak == "on":
            self.voice_id += 1
            number = self.voice_id
            self.speaking = True
            self.mic.setText("Stop voice")
            self.speaker.say(answer, lambda error: self.spoken.emit(number, error))

    def toggle_mic(self) -> None:
        if self.speaking:  # never listen while EDITH is talking
            self.stop_voice()
            return
        if not self.recording:
            try:
                self.listener.stop()
                self.recorder.start(self.settings.microphone)
            except Exception as error:
                logging.getLogger(__name__).exception("Recording failed")
                self.show_answer(f"I could not use the microphone: {error}")
                return
            self.recording = True
            self.mic.setText("Stop")
            self.input.setEnabled(False)
            self.input.setPlaceholderText("Listening... pause when you finish")
            self.limit.start(30_000)
            self.poll.start(200)
            return
        self.recording = False
        self.limit.stop()
        self.poll.stop()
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

    def _colour_links(self) -> None:
        """Make links amber so they stand out on the dark background."""
        spans = []
        block = self.history.document().begin()
        while block.isValid():
            parts = block.begin()
            while not parts.atEnd():
                part = parts.fragment()
                if part.charFormat().isAnchor():
                    spans.append((part.position(), part.length()))
                parts += 1
            block = block.next()
        amber = QTextCharFormat()
        amber.setForeground(QColor("#FFC66D"))
        for start, length in spans:
            cursor = QTextCursor(self.history.document())
            cursor.setPosition(start)
            cursor.setPosition(start + length, QTextCursor.MoveMode.KeepAnchor)
            cursor.mergeCharFormat(amber)

    def open_link(self, url: QUrl) -> None:
        if url.scheme() in ("http", "https"):
            QDesktopServices.openUrl(url)

    def _say(self, html: str) -> None:
        cursor = self.history.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if not self.history.document().isEmpty():
            cursor.insertBlock(QTextBlockFormat(), QTextCharFormat())
        cursor.insertHtml(html)
