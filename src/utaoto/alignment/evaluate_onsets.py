"""Evaluate predicted mora onsets against reviewed start times."""

import argparse
import csv
import json
import math
import wave
from pathlib import Path

from .annotations import load_reviewed_annotations


def load_events(path: Path) -> list[float]:
    """Keep the highest-scoring frame in each above-threshold run."""
    events: list[float] = []
    peak: tuple[float, float] | None = None
    previous_end = 0.0
    expected_index = 0

    with path.open(encoding="utf-8-sig") as source:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue

            try:
                frame = json.loads(line)
                if frame["frame_index"] != expected_index:
                    raise ValueError(f"Expected frame_index {expected_index}.")

                start = float(frame["start_ms"])
                end = float(frame["end_ms"])
                score = float(frame["onset_score"])
                above_threshold = frame["above_threshold"]

                if not all(math.isfinite(value) for value in (start, end, score)):
                    raise ValueError("Frame times and scores must be finite.")
                if not previous_end <= start < end or not 0 <= score <= 1:
                    raise ValueError("Invalid frame interval or score.")
                if not isinstance(above_threshold, bool):
                    raise ValueError("above_threshold must be a boolean.")
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(f"JSONL line {line_number}: {error}") from error

            if peak is not None and (not above_threshold or start > previous_end):
                events.append(peak[1])
                peak = None

            if above_threshold and (peak is None or score > peak[0]):
                peak = (score, (start + end) / 2)

            previous_end = end
            expected_index += 1

    if expected_index == 0:
        raise ValueError("The score file contains no frames.")
    if peak is not None:
        events.append(peak[1])

    return events


def match_events(
    predicted: list[float],
    reference: list[float],
    tolerance_ms: float,
) -> list[float]:
    """Match events in chronological order and return absolute timing errors."""
    errors: list[float] = []
    prediction_index = reference_index = 0

    while prediction_index < len(predicted) and reference_index < len(reference):
        difference = predicted[prediction_index] - reference[reference_index]

        if difference < -tolerance_ms:
            prediction_index += 1
        elif difference > tolerance_ms:
            reference_index += 1
        else:
            errors.append(abs(difference))
            prediction_index += 1
            reference_index += 1

    return errors


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate mora onset events against a reviewed annotation CSV."
    )
    parser.add_argument("scores", type=Path, help="JSONL produced by predict_onsets")
    parser.add_argument("wav", type=Path, help="WAV used to generate the scores")
    parser.add_argument("annotations", type=Path, help="Reviewed annotation CSV")
    parser.add_argument("kana", help="Kana transcription of the recording")
    parser.add_argument("--tolerance-ms", type=float, default=30.0)
    args = parser.parse_args()

    if not math.isfinite(args.tolerance_ms) or args.tolerance_ms < 0:
        parser.error("Tolerance must be finite and non-negative.")

    try:
        predicted = load_events(args.scores)
        timings = load_reviewed_annotations(args.annotations, args.wav, args.kana)
        reference = [timing.start_ms for timing in timings]
    except (OSError, EOFError, ValueError, csv.Error, wave.Error) as error:
        parser.error(f"Could not evaluate onsets: {error or 'incomplete input'}")

    errors = match_events(predicted, reference, args.tolerance_ms)
    matches = len(errors)

    report = {
        "tolerance_ms": args.tolerance_ms,
        "predicted_onsets": len(predicted),
        "reference_onsets": len(reference),
        "matched_onsets": matches,
        "false_positives": len(predicted) - matches,
        "missed_onsets": len(reference) - matches,
        "precision": matches / len(predicted) if predicted else 0.0,
        "recall": matches / len(reference),
        "f1": 2 * matches / (len(predicted) + len(reference)),
        "mean_absolute_error_ms": sum(errors) / matches if matches else None,
    }
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()