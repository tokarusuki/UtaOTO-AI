"""Estimate OTO settings for a reviewed single-mora CV recording."""

import argparse
import csv
import json
import math
import wave
from dataclasses import asdict, dataclass
from pathlib import Path

from ..alignment.annotations import load_reviewed_annotations
from ..alignment.baseline import MoraTiming

_VOWELS = frozenset({"a", "i", "ɯ", "e", "o"})
_FIXED_VOWEL_FRACTION = 0.35
_OVERLAP_FRACTION = 1 / 3


@dataclass(frozen=True)
class OtoParameters:
    """Suggested OTO parameters in milliseconds."""

    offset: float
    consonant: float
    cutoff: float
    preutterance: float
    overlap: float


def estimate_cv(timing: MoraTiming, vowel_start_ms: float) -> OtoParameters:
    """Estimate OTO settings using a manually marked vowel onset."""
    phones = timing.phones
    if (
        len(phones) != 2
        or phones[0] in _VOWELS
        or phones[1] not in _VOWELS
    ):
        raise ValueError("Expected a single mora with consonant and vowel labels.")

    start, end = timing.start_ms, timing.end_ms
    if not all(math.isfinite(value) for value in (start, vowel_start_ms, end)):
        raise ValueError("Mora and vowel times must be finite.")
    if not 0 <= start < vowel_start_ms < end:
        raise ValueError("The vowel onset must be strictly inside the mora interval.")

    preutterance = vowel_start_ms - start
    vowel_duration = end - vowel_start_ms

    return OtoParameters(
        offset=start,
        consonant=preutterance + vowel_duration * _FIXED_VOWEL_FRACTION,
        cutoff=-(end - start),
        preutterance=preutterance,
        overlap=preutterance * _OVERLAP_FRACTION,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Suggest OTO settings for one reviewed CV mora."
    )
    parser.add_argument("wav", type=Path, help="PCM WAV recording")
    parser.add_argument("annotations", type=Path, help="Reviewed annotation CSV")
    parser.add_argument("kana", help="Kana transcription of one CV mora")
    parser.add_argument(
        "--vowel-start-ms",
        type=float,
        required=True,
        help="Vowel onset in milliseconds from the start of the WAV",
    )
    args = parser.parse_args()

    try:
        timings = load_reviewed_annotations(args.annotations, args.wav, args.kana)
        if len(timings) != 1:
            raise ValueError("Expected exactly one reviewed mora.")
        parameters = estimate_cv(timings[0], args.vowel_start_ms)
    except (OSError, EOFError, ValueError, csv.Error, wave.Error) as error:
        parser.error(f"Could not estimate OTO settings: {error or 'incomplete input'}")

    print(
        json.dumps(
            {
                "wav": args.wav.name,
                "alias": args.kana,
                **asdict(parameters),
            },
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()