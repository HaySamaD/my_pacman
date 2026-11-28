"""Procedural retro arcade SFX synthesizer using pygame.mixer."""

from array import array
import math
from typing import Dict

import pygame


class SoundEngine:
    """Generates lightweight retro square/sine SFX with zero external files."""

    SAMPLE_RATE: int = 22050

    def __init__(self, enabled: bool = True, volume: float = 0.7) -> None:
        """Initialize mixer safely and synthesize retro sound effects."""
        self.enabled: bool = enabled
        self.volume: float = max(0.0, min(1.0, volume))
        self.available: bool = False
        self._sounds: Dict[str, pygame.mixer.Sound] = {}
        self._init_mixer()

    def _init_mixer(self) -> None:
        """Initialize pygame.mixer safely; no-op if no audio device."""
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(
                    frequency=self.SAMPLE_RATE,
                    size=-16,
                    channels=1,
                    buffer=512,
                )
            self.available = True
            self._build_sounds()
        except pygame.error:
            self.available = False

    def _synth_tone(
        self,
        freq_start: float,
        freq_end: float,
        duration_sec: float,
        wave: str = "square",
        gain: float = 0.28,
    ) -> pygame.mixer.Sound:
        """Synthesize a 16-bit mono PCM waveform into a Sound object."""
        n_samples = max(64, int(self.SAMPLE_RATE * duration_sec))
        buf = array("h")
        phase = 0.0
        for i in range(n_samples):
            t = i / float(n_samples)
            freq = freq_start + (freq_end - freq_start) * t
            phase += 2.0 * math.pi * freq / self.SAMPLE_RATE
            if wave == "sine":
                raw = math.sin(phase)
            else:
                raw = 1.0 if math.sin(phase) >= 0.0 else -1.0
            env = (1.0 - t) ** 0.7
            sample = int(max(-32767, min(32767, raw * env * gain * 32767)))
            buf.append(sample)
        return pygame.mixer.Sound(buffer=buf)

    def _build_sounds(self) -> None:
        """Pre-generate all arcade SFX waveforms once at startup."""
        self._sounds = {
            "eat": self._synth_tone(520.0, 740.0, 0.045, "sine", 0.16),
            "power": self._synth_tone(280.0, 880.0, 0.20, "square", 0.22),
            "key": self._synth_tone(660.0, 1320.0, 0.14, "sine", 0.24),
            "door": self._synth_tone(440.0, 1100.0, 0.26, "square", 0.24),
            "dash": self._synth_tone(700.0, 220.0, 0.12, "square", 0.20),
            "hit": self._synth_tone(240.0, 75.0, 0.24, "square", 0.28),
            "shield": self._synth_tone(480.0, 960.0, 0.16, "sine", 0.24),
            "shield_break": self._synth_tone(
                620.0, 140.0, 0.22, "square", 0.26
            ),
            "freeze": self._synth_tone(980.0, 420.0, 0.22, "sine", 0.24),
            "magnet": self._synth_tone(360.0, 720.0, 0.18, "sine", 0.22),
            "mission": self._synth_tone(587.0, 1174.0, 0.22, "sine", 0.25),
            "menu_move": self._synth_tone(420.0, 460.0, 0.035, "sine", 0.14),
            "menu_select": self._synth_tone(520.0, 780.0, 0.08, "sine", 0.20),
        }
        self.apply_settings(self.enabled, self.volume)

    def apply_settings(self, enabled: bool, volume: float) -> None:
        """Update enabled state and master volume across cached sounds."""
        self.enabled = enabled
        self.volume = max(0.0, min(1.0, volume))
        for snd in self._sounds.values():
            snd.set_volume(self.volume if self.enabled else 0.0)

    def play(self, name: str) -> None:
        """Play a named sound effect if enabled and audio is available."""
        if not self.enabled or not self.available:
            return
        snd = self._sounds.get(name)
        if snd is not None:
            try:
                snd.play()
            except pygame.error:
                pass
