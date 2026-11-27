"""Evaluate mora onset detection across the test partition of a manifest."""

import argparse
import csv
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from .evaluate_onsets import load_events, match_events
from .manifest import load_manifest


def summarize(
    predicted_count: int,
    reference_count: int,
    absolute_errors: list[float],
) -> dict[str, int | float | None]:
    """Compute event metrics from pooled counts and matched timing errors."""
    matches = len(absolute_errors)
    return {
        "predicted_onsets": predicted_count,
        "reference_onsets": reference_count,
        "matched_onsets": matches,
        "false_positives": predicted_count - matches,
        "missed_onsets": reference_count - matches,
        "precision": matches / predicted_count if predicted_count else 0.0,
        "recall": matches / reference_count if reference_count else 0.0,
        "f1": 2 * matches / max(1, predicted_count + reference_count),
        "mean_absolute_error_ms": (
            sum(absolute_errors) / matches if matches else None
        ),
    }


def evaluate_manifest(
    checkpoint: Path,
    manifest: Path,
    tolerance_ms: float,
) -> dict[str, object]:
    """Score each test recording and aggregate its onset metrics."""
    if not checkpoint.is_file():
        raise ValueError(f"Checkpoint not found: {checkpoint}")

    entries = [entry for entry in load_manifest(manifest) if entry.split == "test"]
    if not entries:
        raise ValueError("The manifest contains no recordings in the test split.")

    recordings = []
    all_errors: list[float] = []
    total_predicted = total_reference = 0

    with tempfile.TemporaryDirectory() as directory:
        scores_path = Path(directory) / "scores.jsonl"

        for entry in entries:
            command = [
                sys.executable,
                "-m",
                "utaoto.alignment.predict_onsets",
                str(checkpoint),
                str(entry.wav_path),
            ]
            with scores_path.open("w", encoding="utf-8") as output:
                result = subprocess.run(
                    command,
                    stdout=output,
                    stderr=subprocess.PIPE,
                    text=True,
                    check=False,
                )

            if result.returncode:
                detail = result.stderr.strip() or f"exit code {result.returncode}"
                raise ValueError(f"Could not score {entry.wav_path}: {detail}")

            predicted = load_events(scores_path)
            reference = [timing.start_ms for timing in entry.timings]
            errors = match_events(predicted, reference, tolerance_ms)

            recordings.append(
                {
                    "wav_path": str(entry.wav_path),
                    "speaker_id": entry.speaker_id,
                    "kana": entry.kana,
                    **summarize(len(predicted), len(reference), errors),
                }
            )
            total_predicted += len(predicted)
            total_reference += len(reference)
            all_errors.extend(errors)

    return {
        "split": "test",
        "tolerance_ms": tolerance_ms,
        "recording_count": len(recordings),
        "overall": summarize(total_predicted, total_reference, all_errors),
        "recordings": recordings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate a mora onset checkpoint on the manifest test split."
    )
    parser.add_argument("checkpoint", type=Path, help="Trained PyTorch checkpoint")
    parser.add_argument("manifest", type=Path, help="Validated dataset manifest CSV")
    parser.add_argument("output", type=Path, help="Path to a new JSON report")
    parser.add_argument("--tolerance-ms", type=float, default=30.0)
    args = parser.parse_args()

    if not math.isfinite(args.tolerance_ms) or args.tolerance_ms < 0:
        parser.error("Tolerance must be finite and non-negative.")
    if args.output.exists():
        parser.error(f"Output file already exists: {args.output}")

    try:
        report = evaluate_manifest(args.checkpoint, args.manifest, args.tolerance_ms)
        payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
        with args.output.open("x", encoding="utf-8") as output:
            output.write(payload + "\n")
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))

    print(f"Evaluated {report['recording_count']} test recordings.")
    print(f"Saved report to {args.output}")


if __name__ == "__main__":
    main()