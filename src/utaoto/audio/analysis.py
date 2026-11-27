"""Measure peak and RMS amplitude across PCM WAV channels."""

import math
import wave
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Window:
    start_ms: float
    end_ms: float
    peak: float
    rms: float
    below_threshold: bool


@dataclass(frozen=True)
class Analysis:
    sample_rate: int
    channels: int
    bit_depth: int
    duration_ms: float
    window_ms: float
    threshold_dbfs: float
    windows: list[Window]


def analyze_wav(
    path: str | Path,
    window_ms: float = 20,
    threshold_dbfs: float = -45,
) -> Analysis:
    """Analyze an integer PCM WAV file using consecutive windows."""
    if not math.isfinite(window_ms) or window_ms <= 0:
        raise ValueError("Window duration must be positive and finite.")
    if not math.isfinite(threshold_dbfs) or threshold_dbfs > 0:
        raise ValueError("The threshold must be finite and at or below 0 dBFS.")

    with wave.open(str(path), "rb") as recording:
        sample_rate = recording.getframerate()
        channels = recording.getnchannels()
        width = recording.getsampwidth()
        total_frames = recording.getnframes()

        if width not in (1, 2, 3, 4):
            raise ValueError("Supported PCM depths are 8, 16, 24, and 32 bits.")
        if not total_frames:
            raise ValueError("The WAV file contains no audio frames.")

        frame_bytes = channels * width
        window_frames = max(1, round(window_ms / 1000 * sample_rate))
        full_scale = 2 ** (8 * width - 1)
        bias = 128 if width == 1 else 0
        threshold = 10 ** (threshold_dbfs / 20)
        windows: list[Window] = []

        for start in range(0, total_frames, window_frames):
            frame_count = min(window_frames, total_frames - start)
            raw = recording.readframes(frame_count)
            if len(raw) != frame_count * frame_bytes:
                raise ValueError("The WAV file contains truncated audio data.")

            peak = 0
            sum_squares = 0
            for index in range(0, len(raw), width):
                sample = int.from_bytes(
                    raw[index:index + width], "little", signed=width > 1
                ) - bias
                peak = max(peak, abs(sample))
                sum_squares += sample * sample

            rms = math.sqrt(sum_squares / (frame_count * channels)) / full_scale
            windows.append(
                Window(
                    start_ms=start * 1000 / sample_rate,
                    end_ms=(start + frame_count) * 1000 / sample_rate,
                    peak=peak / full_scale,
                    rms=rms,
                    below_threshold=rms <= threshold,
                )
            )

    return Analysis(
        sample_rate=sample_rate,
        channels=channels,
        bit_depth=width * 8,
        duration_ms=total_frames * 1000 / sample_rate,
        window_ms=window_ms,
        threshold_dbfs=threshold_dbfs,
        windows=windows,
    )
