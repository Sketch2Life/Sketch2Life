"""Roughness scoring for rendered guide-voice clips (FEAT-113).

The local VieNeu renderer samples at random, so the same sentence can come out
clean or buzzy. The pipeline used to keep the first take. This module scores a
take so the renderer can keep the cleanest of several and so a finished library
can be audited. It is plain numpy: no TTS, no framework.

Score parts, all measured on voiced frames (frame RMS above ``VOICED_RMS``):

* ``hf90``  - 90th percentile of the energy share above 4 kHz. Natural speech
  keeps this low except on fricatives; a buzzy take keeps it high in loud frames.
* ``flat90`` - 90th percentile of spectral flatness between 1 and 8 kHz. Noise-like
  frames are flat, harmonic vowels are not.
* ``clipped`` - True when any sample reaches full scale.
* ``head`` - RMS of the first 80 ms relative to the body; a take that starts
  loudly pops on playback.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

FRAME = 1024
HOP = 512
VOICED_RMS = 0.03
HF_EDGE_HZ = 4000.0
FLAT_BAND_HZ = (1000.0, 8000.0)

# A clip is flagged when any one of these trips. Calibrated on the 415 clips of
# the first FEAT-113 library: about 6% trip hf90, the median is 0.004.
LIMIT_HF90 = 0.10
LIMIT_FLAT90 = 0.19
LIMIT_HEAD = 0.50


@dataclass(frozen=True)
class Roughness:
    hf90: float
    flat90: float
    clipped: bool
    head: float

    @property
    def score(self) -> float:
        """Lower is cleaner. Used to pick the best of several takes."""
        return self.hf90 + self.flat90 + (0.5 if self.clipped else 0.0) + 0.3 * max(0.0, self.head - 0.2)

    @property
    def reasons(self) -> list[str]:
        out = []
        if self.hf90 > LIMIT_HF90:
            out.append("hf90")
        if self.flat90 > LIMIT_FLAT90:
            out.append("flat90")
        if self.clipped:
            out.append("clipped")
        if self.head > LIMIT_HEAD:
            out.append("abrupt-start")
        return out

    @property
    def rough(self) -> bool:
        return bool(self.reasons)


def measure(x: np.ndarray, sample_rate: int) -> Roughness:
    """Score one mono float waveform in [-1, 1]."""
    x = np.asarray(x, dtype=np.float32)
    if x.size < FRAME * 2:
        return Roughness(0.0, 0.0, False, 0.0)
    window = np.hanning(FRAME).astype(np.float32)
    freqs = np.fft.rfftfreq(FRAME, 1.0 / sample_rate)
    flat_mask = (freqs > FLAT_BAND_HZ[0]) & (freqs < FLAT_BAND_HZ[1])
    hf_mask = freqs > HF_EDGE_HZ
    hf: list[float] = []
    flat: list[float] = []
    for start in range(0, x.size - FRAME, HOP):
        frame = x[start : start + FRAME] * window
        if float(np.sqrt((frame**2).mean() / 0.375)) <= VOICED_RMS:
            continue
        power = np.abs(np.fft.rfft(frame)) ** 2 + 1e-12
        hf.append(float(power[hf_mask].sum() / power.sum()))
        band = power[flat_mask]
        flat.append(float(np.exp(np.log(band).mean()) / band.mean()))
    if len(hf) < 3:
        return Roughness(0.0, 0.0, bool(np.abs(x).max() >= 0.999), 0.0)
    rate = sample_rate
    body = float(np.sqrt((x[int(rate * 0.1) : -int(rate * 0.3)] ** 2).mean())) if x.size > rate else 1.0
    head = float(np.sqrt((x[: int(rate * 0.08)] ** 2).mean())) / max(body, 1e-6)
    return Roughness(
        hf90=float(np.percentile(hf, 90)),
        flat90=float(np.percentile(flat, 90)),
        clipped=bool(np.abs(x).max() >= 0.999),
        head=head,
    )


def finish(x: np.ndarray, sample_rate: int, *, ceiling: float = 0.95, fade_ms: float = 6.0) -> np.ndarray:
    """Make a take safe to play: short fades so it cannot pop, and a peak ceiling.

    Scaling is linear, so it never adds distortion. A take that is already
    hard-clipped is rejected by ``measure`` instead of being repaired here.
    """
    y = np.asarray(x, dtype=np.float32).copy()
    n = min(int(sample_rate * fade_ms / 1000.0), y.size // 2)
    if n > 0:
        ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
        y[:n] *= ramp
        y[-n:] *= ramp[::-1]
    peak = float(np.abs(y).max()) if y.size else 0.0
    if peak > ceiling:
        y *= ceiling / peak
    return y
