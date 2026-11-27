"""Estimate mora timings from the active region of a WAV file."""

from dataclasses import dataclass
from pathlib import Path

from ..audio import analyze_wav
from ..phonemes import pronounce_moras
from .refinement import refine_mora_boundaries


@dataclass(frozen=True)
class MoraTiming:
    """A mora, its pronunciation labels, and its estimated time interval."""

    kana: str
    phones: tuple[str, ...]
    start_ms: float
    end_ms: float


def align_moras(
    path: str | Path,
    kana: str,
    *,
    window_ms: float = 20,
    threshold_dbfs: float = -45,
    refine_boundaries: bool = False,
) -> tuple[MoraTiming, ...]:
    """Estimate mora intervals within the active audio region.

    The region runs from the first window above the energy threshold to
    the last. Initial intervals have equal duration. When refinement is
    enabled, nearby local RMS minima may adjust the internal boundaries.
    """
    pronunciation = pronounce_moras(kana)
    analysis = analyze_wav(
        path,
        window_ms=window_ms,
        threshold_dbfs=threshold_dbfs,
    )

    active_windows = [
        window for window in analysis.windows if not window.below_threshold
    ]
    if not active_windows:
        raise ValueError("No audio windows exceed the energy threshold.")

    start_ms = active_windows[0].start_ms
    end_ms = active_windows[-1].end_ms
    duration_ms = end_ms - start_ms
    mora_count = len(pronunciation)

    boundaries = [
        start_ms + duration_ms * index / mora_count
        for index in range(mora_count)
    ]
    boundaries.append(end_ms)

    if refine_boundaries:
        boundaries = refine_mora_boundaries(boundaries, analysis.windows)

    return tuple(
        MoraTiming(
            kana=mora.kana,
            phones=mora.phones,
            start_ms=boundaries[index],
            end_ms=boundaries[index + 1],
        )
        for index, mora in enumerate(pronunciation)
    )
