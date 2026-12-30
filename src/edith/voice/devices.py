"""Find microphones by name (never by a fixed index) and test them."""
import logging

log = logging.getLogger(__name__)


def kind(name: str) -> str:
    """Best guess from the device name; Windows does not always say."""
    lower = name.lower()
    if any(w in lower for w in ("bluetooth", "hands-free", "airpods", "buds")):
        return "Bluetooth"
    if "headset" in lower:
        return "Headset"
    if "array" in lower or "built-in" in lower:
        return "Built-in"
    return "Other"


def list_microphones(refresh: bool = False) -> dict[str, int]:
    """Return {name: index} for connected input devices."""
    try:
        import sounddevice as sd
        if refresh:  # PortAudio only sees new devices after a restart
            sd._terminate()
            sd._initialize()
        apis = sd.query_hostapis()
        inputs = [d for d in sd.query_devices() if d["max_input_channels"] > 0]
        # Windows lists each mic once per audio API; WASAPI avoids the copies.
        wasapi = [d for d in inputs if "WASAPI" in apis[d["hostapi"]]["name"]]
        return {d["name"]: d["index"] for d in wasapi or inputs}
    except Exception:
        log.exception("Could not list microphones")
        return {}


def test_microphone(name: str, seconds: int = 3) -> str:
    """Record, play back, and describe what was heard. Empty name = default."""
    try:
        import numpy as np
        import sounddevice as sd
        index = list_microphones().get(name) if name else None
        if name and index is None:
            return "That microphone is not connected. Press Refresh."
        rate = int(sd.query_devices(index, "input")["default_samplerate"])
        audio = sd.rec(seconds * rate, samplerate=rate, channels=1,
                       dtype="float32", device=index)
        sd.wait()
        peak = float(np.abs(audio).max())
        sd.play(audio, rate)
        sd.wait()
        if peak < 0.02:
            return f"Very little sound (peak {peak:.0%}). Check mute and Windows mic permission."
        return f"Microphone works (peak {peak:.0%}). You should have heard the playback."
    except Exception as error:
        log.exception("Microphone test failed")
        return f"Test failed: {error}"
