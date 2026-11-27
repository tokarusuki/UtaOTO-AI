"""Load and validate a dataset manifest for mora alignment training."""

import argparse
import csv
import wave
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .annotations import load_reviewed_annotations
from .baseline import MoraTiming

_COLUMNS = ("wav_path", "annotation_path", "kana", "speaker_id", "split")
_SPLITS = ("train", "validation", "test")


@dataclass(frozen=True)
class DatasetEntry:
    """A recording and its validated mora timings."""

    wav_path: Path
    annotation_path: Path
    kana: str
    speaker_id: str
    split: str
    timings: tuple[MoraTiming, ...]


def load_manifest(path: str | Path) -> tuple[DatasetEntry, ...]:
    """Resolve manifest paths and validate every reviewed annotation."""
    manifest = Path(path).resolve()
    entries: list[DatasetEntry] = []
    wav_lines: dict[Path, int] = {}
    speaker_splits: dict[str, str] = {}

    with manifest.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, delimiter=";", strict=True)
        if tuple(next(reader, [])) != _COLUMNS:
            raise ValueError(f"Expected manifest columns: {';'.join(_COLUMNS)}")

        for row in reader:
            line = reader.line_num
            if not row:
                continue
            fields = [field.strip() for field in row]
            if len(fields) != len(_COLUMNS) or not all(fields):
                raise ValueError(f"Manifest line {line}: expected five non-empty fields.")

            wav_name, annotation_name, kana, speaker_id, split = fields
            if split not in _SPLITS:
                raise ValueError(
                    f"Manifest line {line}: split must be train, validation, or test."
                )

            wav_path = (manifest.parent / wav_name).resolve()
            annotation_path = (manifest.parent / annotation_name).resolve()

            if wav_path in wav_lines:
                raise ValueError(
                    f"Manifest line {line}: WAV already listed on line "
                    f"{wav_lines[wav_path]}."
                )

            previous_split = speaker_splits.get(speaker_id)
            if previous_split is not None and previous_split != split:
                raise ValueError(
                    f"Manifest line {line}: speaker {speaker_id!r} already belongs "
                    f"to {previous_split!r} and cannot also belong to {split!r}."
                )

            try:
                timings = load_reviewed_annotations(annotation_path, wav_path, kana)
            except (OSError, wave.Error, EOFError, ValueError, csv.Error) as error:
                detail = str(error) or "incomplete WAV header"
                raise ValueError(
                    f"Manifest line {line} ({wav_name}): {detail}"
                ) from error

            entries.append(
                DatasetEntry(
                    wav_path=wav_path,
                    annotation_path=annotation_path,
                    kana=kana,
                    speaker_id=speaker_id,
                    split=split,
                    timings=timings,
                )
            )
            wav_lines[wav_path] = line
            speaker_splits[speaker_id] = split

    if not entries:
        raise ValueError("The manifest contains no recordings.")

    return tuple(entries)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate a mora alignment dataset manifest."
    )
    parser.add_argument("manifest", type=Path, help="Path to the dataset manifest CSV")
    args = parser.parse_args()

    try:
        entries = load_manifest(args.manifest)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))

    recordings = Counter(entry.split for entry in entries)
    speakers = {split: set() for split in _SPLITS}
    for entry in entries:
        speakers[entry.split].add(entry.speaker_id)

    print(f"Validated {len(entries)} recordings.")
    for split in _SPLITS:
        print(f"{split}: {recordings[split]} recordings, {len(speakers[split])} speakers")


if __name__ == "__main__":
    main()
