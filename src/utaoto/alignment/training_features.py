"""Export labeled acoustic frames from a validated dataset manifest."""

import argparse
import csv
import json
import wave
from collections.abc import Iterator
from dataclasses import asdict
from pathlib import Path

from ..audio.features import iter_acoustic_frames
from .manifest import DatasetEntry, load_manifest


def iter_labeled_frames(
    entry: DatasetEntry,
    manifest_directory: Path,
) -> Iterator[dict[str, object]]:
    """Label each frame by the reviewed mora containing its midpoint."""
    wav_path = entry.wav_path
    if wav_path.is_relative_to(manifest_directory.parent):
        recording_id = wav_path.relative_to(manifest_directory.parent).as_posix()
    else:
        import os

        try:
            recording_id = Path(os.path.relpath(wav_path, manifest_directory)).as_posix()
        except ValueError:
            recording_id = wav_path.as_posix()

    mora_position = 0

    for frame_index, frame in enumerate(iter_acoustic_frames(wav_path)):
        midpoint = (frame.start_ms + frame.end_ms) / 2

        while (
            mora_position < len(entry.timings)
            and midpoint >= entry.timings[mora_position].end_ms
        ):
            mora_position += 1

        mora = None
        if (
            mora_position < len(entry.timings)
            and midpoint >= entry.timings[mora_position].start_ms
        ):
            mora = entry.timings[mora_position]

        yield {
            "recording_id": recording_id,
            "speaker_id": entry.speaker_id,
            "split": entry.split,
            "frame_index": frame_index,
            **asdict(frame),
            "mora_index": mora_position + 1 if mora is not None else None,
            "kana": mora.kana if mora is not None else None,
            "phones": mora.phones if mora is not None else None,
        }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export 20 ms acoustic frames and reviewed mora labels as JSONL."
    )
    parser.add_argument("manifest", type=Path, help="Path to the dataset manifest CSV")
    parser.add_argument("output", type=Path, help="Path to a new JSONL file")
    args = parser.parse_args()

    try:
        manifest_path = args.manifest.resolve()
        entries = load_manifest(manifest_path)

        with args.output.open("x", encoding="utf-8", newline="\n") as output:
            try:
                count = 0
                for entry in entries:
                    for row in iter_labeled_frames(entry, manifest_path.parent):
                        output.write(json.dumps(row, ensure_ascii=True, allow_nan=False))
                        output.write("\n")
                        count += 1
                output.flush()
            except (OSError, wave.Error, EOFError, ValueError):
                output.close()
                args.output.unlink(missing_ok=True)
                raise
    except FileExistsError:
        parser.error(f"Output file already exists: {args.output}")
    except (OSError, csv.Error, wave.Error, EOFError, ValueError) as error:
        parser.error(f"Could not extract acoustic frames: {error or 'incomplete WAV header'}")

    print(f"Exported {count} frames from {len(entries)} recordings to {args.output}")


if __name__ == "__main__":
    main()
