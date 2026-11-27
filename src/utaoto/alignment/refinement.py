"""Refine estimated mora boundaries using local RMS minima."""

from collections.abc import Sequence

from ..audio.analysis import Window


def refine_mora_boundaries(
    boundaries: Sequence[float],
    windows: Sequence[Window],
) -> list[float]:
    """Move internal boundaries to nearby local RMS minima.

    Candidate times are window midpoints. Each search is limited to a
    quarter of the shorter neighboring mora interval, so adjusted
    boundaries remain in order.
    """
    minima: list[tuple[float, float]] = []
    for index in range(1, len(windows) - 1):
        current = windows[index]
        previous = windows[index - 1]
        following = windows[index + 1]

        if current.rms < min(previous.rms, following.rms):
            midpoint = (current.start_ms + current.end_ms) / 2
            minima.append((midpoint, current.rms))

    refined = list(boundaries)
    for index in range(1, len(boundaries) - 1):
        boundary = boundaries[index]
        left_duration = boundary - boundaries[index - 1]
        right_duration = boundaries[index + 1] - boundary
        radius = min(left_duration, right_duration) / 4

        candidates = [
            (time_ms, rms)
            for time_ms, rms in minima
            if abs(time_ms - boundary) <= radius
        ]
        if candidates:
            best_time, _ = min(
                candidates,
                key=lambda candidate: (candidate[1], abs(candidate[0] - boundary)),
            )
            refined[index] = best_time

    return refined
