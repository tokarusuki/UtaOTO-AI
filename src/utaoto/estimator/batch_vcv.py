"""Export reviewed VCV aliases from a manifest to a single OTO file."""

import argparse
import csv
import wave
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

from ..alignment import MoraTiming
from ..alignment.alias_target import locate_alias_target
from ..alignment.annotations import load_reviewed_annotations
from ..formats.oto import format_oto_line
from .vcv import estimate_vcv

_COLUMNS = (
    "wav_path",
    "annotation_path",
    "transcription",
    "alias",
    "mora_index",
    "vowel_start_ms",
)


def build_oto_lines(manifest: Path, output_directory: Path) -> list[str]:
    """Validate each manifest row and return its formatted OTO entry."""
    manifest_directory = manifest.resolve().parent
    output_directory = output_directory.resolve()
    annotations_cache: dict[tuple[Path, Path, str], tuple[MoraTiming, ...]] = {}
    lines: list[str] = []

    with manifest.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, delimiter=";", strict=True)
        if tuple(next(reader, [])) != _COLUMNS:
            raise ValueError(f"Expected manifest columns: {';'.join(_COLUMNS)}")

        for row in reader:
            if not row:
                continue

            try:
                fields = [field.strip() for field in row]
                if len(fields) != len(_COLUMNS) or not all(fields):
                    raise ValueError("Expected six non-empty fields.")

                wav_name, csv_name, transcription, alias, index, vowel_start = fields
                wav = manifest_directory / wav_name
                annotations = manifest_directory / csv_name
                if wav.parent.resolve() != output_directory:
                    raise ValueError("The WAV must be in the same directory as the OTO file.")

                key = (wav.resolve(), annotations.resolve(), transcription)
                if key not in annotations_cache:
                    annotations_cache[key] = load_reviewed_annotations(
                        annotations, wav, transcription
                    )

                target = locate_alias_target(annotations_cache[key], alias, int(index))
                parameters = estimate_vcv(target, float(vowel_start.replace(",", ".")))
                values = {
                    name: Decimal(str(value))
                    for name, value in asdict(parameters).items()
                }
                lines.append(
                    format_oto_line({"wav": wav.name, "alias": target.alias.alias, **values})
                )
            except (OSError, EOFError, ValueError, csv.Error, wave.Error) as error:
                detail = str(error) or "incomplete WAV header"
                raise ValueError(f"Manifest line {reader.line_num}: {detail}") from error

    if not lines:
        raise ValueError("The manifest contains no OTO entries.")

    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description="Export VCV aliases from a manifest.")
    parser.add_argument("manifest", type=Path, help="Semicolon-separated VCV manifest")
    parser.add_argument("output", type=Path, help="New OTO file in the WAV directory")
    parser.add_argument("--encoding", choices=("cp932", "utf-8"), default="cp932")
    args = parser.parse_args()

    try:
        lines = build_oto_lines(args.manifest, args.output.parent)
        contents = ("\r\n".join(lines) + "\r\n").encode(args.encoding)
        with args.output.open("xb") as output:
            output.write(contents)
    except FileExistsError:
        parser.error(f"Output file already exists: {args.output}")
    except (OSError, ValueError, csv.Error) as error:
        parser.error(f"Could not export VCV entries: {error}")

    print(f"Exported {len(lines)} OTO entries to {args.output}")


if __name__ == "__main__":
    main()