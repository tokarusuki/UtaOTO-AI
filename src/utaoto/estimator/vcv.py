"""Estimate OTO settings for a CV target with optional VCV context."""

import argparse
import csv
import json
import math
import wave
from dataclasses import asdict
from pathlib import Path

from ..alignment.alias_target import AliasTarget, locate_alias_target
from ..alignment.annotations import load_reviewed_annotations
from .cv import OtoParameters, estimate_cv

_MAX_CONTEXT_MS = 50.0


def estimate_vcv(target: AliasTarget, vowel_start_ms: float) -> OtoParameters:
    """Estimate OTO settings using reviewed timing and a marked vowel onset."""
    cv = estimate_cv(target.target, vowel_start_ms)
    previous = target.previous

    if previous is None:
        return cv

    previous_start = previous.start_ms
    previous_end = previous.end_ms
    if not all(math.isfinite(value) for value in (previous_start, previous_end)):
        raise ValueError("Previous mora times must be finite.")
    if not 0 <= previous_start < previous_end <= target.target.start_ms:
        raise ValueError("The previous mora must end at or before the target starts.")

    context_duration = min(_MAX_CONTEXT_MS, previous_end - previous_start)
    offset = previous_end - context_duration
    leading_duration = target.target.start_ms - offset

    return OtoParameters(
        offset=offset,
        consonant=leading_duration + cv.consonant,
        cutoff=-(target.target.end_ms - offset),
        preutterance=leading_duration + cv.preutterance,
        overlap=context_duration / 2,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Suggest OTO settings for a VCV alias.")
    parser.add_argument("wav", type=Path, help="PCM WAV recording")
    parser.add_argument("annotations", type=Path, help="Reviewed annotation CSV")
    parser.add_argument("transcription", help="Kana transcription of the entire WAV")
    parser.add_argument("alias", help="Target alias, such as 'a か' or '- か'")
    parser.add_argument("--mora-index", type=int, required=True, help="One-based mora index")
    parser.add_argument(
        "--vowel-start-ms",
        type=float,
        required=True,
        help="Target vowel onset in milliseconds from the start of the WAV",
    )
    args = parser.parse_args()

    try:
        timings = load_reviewed_annotations(
            args.annotations, args.wav, args.transcription
        )
        target = locate_alias_target(timings, args.alias, args.mora_index)
        parameters = estimate_vcv(target, args.vowel_start_ms)
    except (OSError, EOFError, ValueError, csv.Error, wave.Error) as error:
        parser.error(f"Could not estimate OTO settings: {error or 'incomplete input'}")

    preview = {"wav": args.wav.name, "alias": target.alias.alias, **asdict(parameters)}
    print(json.dumps(preview, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()