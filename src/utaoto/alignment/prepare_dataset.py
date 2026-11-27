"""Prepare acoustic frame sequences and mora onset targets for training."""

import argparse
import json
from pathlib import Path

import numpy as np

_FEATURE_NAMES = ("peak", "rms", "spectral_centroid_hz", "spectral_flux")
_SPLITS = {"train", "validation", "test"}


def prepare_dataset(path: str | Path) -> dict[str, object]:
    """Group frames by recording and normalize features with training statistics."""
    recordings = {}

    with Path(path).open(encoding="utf-8-sig") as source:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue

            try:
                row = json.loads(line)
                recording_id = row["recording_id"]
                speaker_id = row["speaker_id"]
                split = row["split"]
                frame_index = row["frame_index"]
                start_ms = float(row["start_ms"])
                end_ms = float(row["end_ms"])
                mora_index = row["mora_index"]
                features = [float(row[name]) for name in _FEATURE_NAMES]

                if not isinstance(recording_id, str) or not recording_id:
                    raise ValueError("recording_id must be a non-empty string.")
                if not isinstance(speaker_id, str) or not speaker_id:
                    raise ValueError("speaker_id must be a non-empty string.")
                if split not in _SPLITS:
                    raise ValueError("Invalid dataset split.")
                if not np.isfinite([start_ms, end_ms, *features]).all():
                    raise ValueError("Timestamps and features must be finite.")
                if not 0 <= start_ms < end_ms:
                    raise ValueError("Expected 0 <= start_ms < end_ms.")
                if mora_index is not None and (
                    type(mora_index) is not int or mora_index < 1
                ):
                    raise ValueError("mora_index must be a positive integer or null.")

                recording = recordings.setdefault(
                    recording_id,
                    {
                        "recording_id": recording_id,
                        "speaker_id": speaker_id,
                        "split": split,
                        "frames": [],
                    },
                )
                if recording["split"] != split or recording["speaker_id"] != speaker_id:
                    raise ValueError("Recording has conflicting speaker or split metadata.")

                frames = recording["frames"]
                if type(frame_index) is not int or frame_index != len(frames):
                    raise ValueError(f"Expected frame_index {len(frames)}.")
                if frames and start_ms < frames[-1]["end_ms"]:
                    raise ValueError("Frame overlaps the previous frame.")

                previous_mora = frames[-1]["mora_index"] if frames else None
                onset_target = (
                    None if mora_index is None else int(mora_index != previous_mora)
                )
                frames.append(
                    {
                        "frame_index": frame_index,
                        "start_ms": start_ms,
                        "end_ms": end_ms,
                        "mora_index": mora_index,
                        "onset_target": onset_target,
                        "features": features,
                    }
                )
            except (KeyError, TypeError, ValueError, OverflowError) as error:
                raise ValueError(f"JSONL line {line_number}: {error}") from error

    training_frames = [
        frame
        for recording in recordings.values()
        if recording["split"] == "train"
        for frame in recording["frames"]
    ]
    if not training_frames:
        raise ValueError("Expected at least one frame in the train split.")
    if not any(frame["onset_target"] == 1 for frame in training_frames):
        raise ValueError("The train split contains no labeled mora onsets.")
    if not any(frame["onset_target"] == 0 for frame in training_frames):
        raise ValueError("The train split contains no labeled mora continuations.")

    training_values = np.asarray(
        [frame["features"] for frame in training_frames],
        dtype=np.float64,
    )
    mean = training_values.mean(axis=0)
    std = training_values.std(axis=0)
    scale = np.where(std > 0, std, 1.0)

    for recording in recordings.values():
        frames = recording["frames"]
        values = np.asarray([frame["features"] for frame in frames], dtype=np.float64)
        normalized = ((values - mean) / scale).tolist()
        for frame, features in zip(frames, normalized, strict=True):
            frame["features"] = features

    return {
        "schema_version": 1,
        "feature_names": list(_FEATURE_NAMES),
        "normalization": {
            "fitted_on": "train",
            "mean": mean.tolist(),
            "scale": scale.tolist(),
        },
        "recordings": list(recordings.values()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Prepare normalized frame sequences for mora onset training."
    )
    parser.add_argument("input", type=Path, help="Acoustic frames JSONL")
    parser.add_argument("output", type=Path, help="Path to a new dataset JSON file")
    args = parser.parse_args()

    try:
        dataset = prepare_dataset(args.input)
        payload = json.dumps(dataset, ensure_ascii=True, allow_nan=False)
        with args.output.open("x", encoding="utf-8", newline="\n") as output:
            output.write(payload)
            output.write("\n")
    except FileExistsError:
        parser.error(f"Output file already exists: {args.output}")
    except (OSError, ValueError) as error:
        parser.error(f"Could not prepare the dataset: {error}")

    print(f"Prepared {len(dataset['recordings'])} recordings in {args.output}")


if __name__ == "__main__":
    main()
