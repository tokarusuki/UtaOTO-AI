"""Extract window-level acoustic features from integer PCM WAV files."""

import math
import wave
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class AcousticFrame:
    start_ms: float
    end_ms: float
    sample_rate: int
    peak: float
    rms: float
    spectral_centroid_hz: float
    spectral_flux: float


def _decode_pcm(raw: bytes, width: int, channels: int) -> np.ndarray:
    """Decode interleaved PCM into normalized samples by frame and channel."""
    if width == 1:
        samples = np.frombuffer(raw, dtype=np.uint8).astype(np.float64) - 128
    elif width == 3:
        octets = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        packed = octets[:, 0] | (octets[:, 1] << 8) | (octets[:, 2] << 16)
        samples = (packed ^ 0x800000) - 0x800000
    else:
        samples = np.frombuffer(raw, dtype=f"<i{width}")

    full_scale = 2 ** (8 * width - 1)
    return samples.reshape(-1, channels).astype(np.float64) / full_scale


def iter_acoustic_frames(
    path: str | Path,
    *,
    window_ms: float = 20.0,
) -> Iterator[AcousticFrame]:
    """Yield features for consecutive windows, including the final partial one."""
    if not math.isfinite(window_ms) or window_ms <= 0:
        raise ValueError("Window duration must be positive and finite.")

    with wave.open(str(path), "rb") as recording:
        rate = recording.getframerate()
        channels = recording.getnchannels()
        width = recording.getsampwidth()
        total_frames = recording.getnframes()

        if width not in (1, 2, 3, 4):
            raise ValueError("Supported PCM depths are 8, 16, 24, and 32 bits.")
        if rate <= 0 or total_frames <= 0:
            raise ValueError("The WAV must contain audio and have a positive sample rate.")

        window_frames = min(total_frames, max(1, round(window_ms / 1000 * rate)))
        frequencies = np.fft.rfftfreq(window_frames, d=1 / rate)
        previous_distribution = None

        for start in range(0, total_frames, window_frames):
            frame_count = min(window_frames, total_frames - start)
            raw = recording.readframes(frame_count)
            if len(raw) != frame_count * channels * width:
                raise ValueError("The WAV file contains truncated audio data.")

            signals = _decode_pcm(raw, width, channels)
            peak = float(np.max(np.abs(signals)))
            rms = float(np.sqrt(np.mean(signals ** 2)))

            # Compute per-channel magnitudes before averaging to avoid cancellation.
            taper = np.hanning(frame_count + 2)[1:-1, None]
            fft = np.fft.rfft(signals * taper, n=window_frames, axis=0)
            magnitudes = np.mean(np.abs(fft), axis=1)
            magnitude_sum = float(magnitudes.sum())

            if magnitude_sum > 0:
                distribution = magnitudes / magnitude_sum
            else:
                distribution = np.zeros_like(magnitudes)

            centroid = float(np.dot(frequencies, distribution))
            flux = 0.0
            if previous_distribution is not None:
                difference = distribution - previous_distribution
                flux = float(np.maximum(difference, 0).sum())

            yield AcousticFrame(
                start_ms=start * 1000 / rate,
                end_ms=(start + frame_count) * 1000 / rate,
                sample_rate=rate,
                peak=peak,
                rms=rms,
                spectral_centroid_hz=centroid,
                spectral_flux=flux,
            )
            previous_distribution = distribution
