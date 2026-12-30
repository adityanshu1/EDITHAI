"""Push-to-talk: record from the chosen mic, then transcribe locally on the CPU."""
import numpy as np

from edith.voice.devices import list_microphones

RATE = 16000  # what Whisper expects
_model = None


class Recorder:
    def __init__(self) -> None:
        self.stream = None
        self.chunks: list = []
        self.rate = RATE

    def start(self, name: str) -> None:
        import sounddevice as sd
        index = list_microphones().get(name) if name else None
        if name and index is None:
            raise RuntimeError("The selected microphone is not connected. Check Settings.")
        self.rate = int(sd.query_devices(index, "input")["default_samplerate"])
        self.chunks = []
        self.stream = sd.InputStream(
            samplerate=self.rate, channels=1, dtype="float32", device=index,
            callback=lambda data, *_: self.chunks.append(data[:, 0].copy()))
        self.stream.start()

    def stop(self) -> np.ndarray:
        if self.stream:
            stream, self.stream = self.stream, None
            stream.close()
        audio = np.concatenate(self.chunks) if self.chunks else np.zeros(0, "float32")
        return resample(audio, self.rate)


def resample(audio: np.ndarray, rate: int) -> np.ndarray:
    if rate == RATE or not audio.size:
        return audio.astype("float32")
    length = int(len(audio) * RATE / rate)
    points = np.linspace(0, len(audio) - 1, length)
    return np.interp(points, np.arange(len(audio)), audio).astype("float32")


def transcribe(audio: np.ndarray) -> str:
    """Return the spoken text, or an empty string for silence."""
    global _model
    if audio.size < RATE // 2 or np.abs(audio).max() < 0.02:
        return ""
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel("small.en", device="cpu", compute_type="int8")
    segments, _ = _model.transcribe(audio, language="en", vad_filter=True, beam_size=5)
    return " ".join(s.text.strip() for s in segments).strip()
