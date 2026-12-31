"""Speak replies with Kokoro (CPU). Model files download on first use."""
import logging
import queue
import re
import threading
from urllib.request import urlretrieve

import numpy as np

from edith.config.settings import data_dir

BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
log = logging.getLogger(__name__)


def clean(text: str) -> str:
    """Drop sources, links and Markdown symbols so they are not read aloud."""
    text = text.split("**Sources**")[0]
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"^\s*[-*]\s+", "", text, flags=re.M)
    return re.sub(r"[*_`#]", "", text).strip()


def chunks(text: str, limit: int = 300) -> list[str]:
    """Group sentences so the voice flows instead of restarting after each one."""
    parts: list[str] = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        if line[-1] not in ".!?:,;":
            line += "."
        for sentence in re.split(r"(?<=[.!?])\s+", line):
            if parts and len(parts[-1]) + len(sentence) < limit:
                parts[-1] += " " + sentence
            else:
                parts.append(sentence)
    return parts


def silence(rate: int, seconds: float):
    return np.zeros(int(rate * seconds), dtype="float32")


def write(stream, samples, rate: int, cancel: threading.Event) -> None:
    """Write in short blocks so Stop voice reacts quickly."""
    data = np.asarray(samples, dtype="float32").reshape(-1, 1)
    for start in range(0, len(data), rate // 10):
        if cancel.is_set():
            return
        stream.write(data[start:start + rate // 10])


def load_model():
    from kokoro_onnx import Kokoro
    folder = data_dir() / "models"
    folder.mkdir(exist_ok=True)
    for name in FILES:
        if not (folder / name).exists():
            part = folder / f"{name}.part"  # never keep half a download
            urlretrieve(BASE + name, part)
            part.replace(folder / name)
    return Kokoro(str(folder / FILES[0]), str(folder / FILES[1]))


class Speaker:
    def __init__(self) -> None:
        self._cancel = threading.Event()
        self._lock = threading.Lock()
        self._model = None

    def say(self, text: str, done) -> None:
        """Speak in the background; call done(error) when finished."""
        self.stop()
        self._cancel = threading.Event()
        threading.Thread(target=self._run, args=(text, self._cancel, done), daemon=True).start()

    def stop(self) -> None:
        self._cancel.set()
        try:
            import sounddevice as sd
            sd.stop()
        except Exception:
            log.debug("No audio output to stop")

    def _play(self, sd, text: str, cancel: threading.Event) -> None:
        """One continuous audio stream; the next part is prepared while one plays."""
        ready: queue.Queue = queue.Queue()

        def produce() -> None:
            try:
                for part in chunks(text):
                    if cancel.is_set():
                        break
                    ready.put(self._model.create(part, voice="af_bella", speed=1.0, lang="en-us"))
                ready.put(None)
            except Exception as problem:
                ready.put(problem)

        threading.Thread(target=produce, daemon=True).start()
        stream = None
        try:
            while (item := ready.get()) is not None and not cancel.is_set():
                if isinstance(item, Exception):
                    raise item
                samples, rate = item
                if stream is None:
                    stream = sd.OutputStream(samplerate=rate, channels=1,
                                             dtype="float32", latency="high")
                    stream.start()
                    write(stream, silence(rate, 0.25), rate, cancel)  # wakes Bluetooth
                write(stream, samples, rate, cancel)
                write(stream, silence(rate, 0.15), rate, cancel)
            if stream and not cancel.is_set():
                write(stream, silence(rate, 0.5), rate, cancel)  # keeps the last word
                stream.stop()  # waits for buffered audio
        finally:
            if stream:
                stream.close()

    def _run(self, text: str, cancel: threading.Event, done) -> None:
        error = ""
        try:
            import sounddevice as sd
            with self._lock:
                self._model = self._model or load_model()
                self._play(sd, clean(text), cancel)
        except Exception as problem:
            log.exception("Speech failed")
            error = str(problem)
        done(error)
