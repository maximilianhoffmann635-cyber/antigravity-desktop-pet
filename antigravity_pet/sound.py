"""Leichtgewichtiger Sci-Fi/Chiptune-Soundgenerator ohne externe Pakete."""

from __future__ import annotations

import math
import shutil
import struct
import subprocess
import tempfile
import threading
import wave
from pathlib import Path


def _synthesize_wav(notes: list[tuple[float, float, float]], sample_rate: int = 22050) -> bytes:
    """Erzeugt eine kleine PCM-16-WAV-Datei aus (Frequenz_Hz, Dauer_s, Lautstärke)-Tupeln."""
    samples: list[int] = []
    for freq, duration, volume in notes:
        n_samples = max(1, int(sample_rate * duration))
        for i in range(n_samples):
            t = i / sample_rate
            # Sanfte Attack/Release-Hüllkurve für angenehmen Klang
            env = 1.0
            attack = min(0.012, duration * 0.25)
            release = min(0.035, duration * 0.45)
            if t < attack:
                env = t / max(attack, 1e-6)
            elif t > duration - release:
                env = max(0.0, (duration - t) / max(release, 1e-6))

            if freq <= 0:
                val = 0.0
            else:
                # Weiche Mischung aus Sinus + leichtem Oberton (futuristisch, nicht schrill)
                val = (
                    0.78 * math.sin(2.0 * math.pi * freq * t)
                    + 0.22 * math.sin(4.0 * math.pi * freq * t)
                )
            sample = int(max(-1.0, min(1.0, val * env * volume)) * 32767)
            samples.append(sample)

    import io

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return buf.getvalue()


SOUND_PRESETS: dict[str, list[tuple[float, float, float]]] = {
    "chirp": [(660, 0.06, 0.22), (880, 0.08, 0.24)],
    "hover": [(440, 0.08, 0.16), (554, 0.08, 0.18), (659, 0.12, 0.20)],
    "jump": [(380, 0.05, 0.20), (580, 0.06, 0.22), (820, 0.08, 0.20)],
    "eat": [(520, 0.05, 0.20), (0, 0.02, 0.0), (640, 0.05, 0.20), (780, 0.07, 0.22)],
    "pet": [(587, 0.08, 0.16), (740, 0.09, 0.18), (880, 0.11, 0.18)],
    "bonk": [(210, 0.07, 0.24), (150, 0.09, 0.20)],
    "dizzy": [(700, 0.05, 0.18), (520, 0.05, 0.18), (660, 0.05, 0.18), (440, 0.09, 0.18)],
    "celebrate": [
        (523.25, 0.07, 0.22),
        (659.25, 0.07, 0.22),
        (783.99, 0.07, 0.24),
        (1046.5, 0.16, 0.26),
    ],
    "alarm": [
        (783.99, 0.11, 0.26),
        (0, 0.04, 0.0),
        (987.77, 0.11, 0.26),
        (0, 0.04, 0.0),
        (1174.66, 0.22, 0.28),
    ],
}


class SoundEngine:
    """Spielt kurze generierte Sounds asynchron über paplay / pw-play / aplay ab."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self._player = self._detect_player()
        self._cache_dir = Path(tempfile.gettempdir()) / "antigravity-pet-sounds"
        self._files: dict[str, Path] = {}

    @staticmethod
    def _detect_player() -> list[str] | None:
        for cmd in ("paplay", "pw-play", "aplay"):
            path = shutil.which(cmd)
            if path:
                if cmd == "aplay":
                    return [path, "-q"]
                return [path]
        return None

    def _ensure_file(self, name: str) -> Path | None:
        if name not in SOUND_PRESETS:
            return None
        if name in self._files and self._files[name].exists():
            return self._files[name]
        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            wav_path = self._cache_dir / f"{name}.wav"
            if not wav_path.exists():
                wav_path.write_bytes(_synthesize_wav(SOUND_PRESETS[name]))
            self._files[name] = wav_path
            return wav_path
        except Exception:
            return None

    def play(self, name: str) -> None:
        if not self.enabled or not self._player:
            return
        wav_path = self._ensure_file(name)
        if not wav_path:
            return

        def _worker() -> None:
            try:
                subprocess.run(
                    [*self._player, str(wav_path)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                    check=False,
                )
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()
