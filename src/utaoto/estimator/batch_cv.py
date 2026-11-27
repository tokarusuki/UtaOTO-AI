"""Estimate and export OTO entries from a reviewed CV manifest."""

import argparse
import csv
import wave
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

from ..alignment.annotations import load_reviewed_annotations
from ..formats.oto import format_oto_line
from .cv import estimate_cv

_COLUMNS = ("wav_path", "annotation_path", "kana", "alias", "vowel_start_ms")


def build_oto_lines(manifest: Path, output_directory: Path) -> list[str]:
    """Validate the manifest and return OTO lines in manifest order."""
    manifest = manifest.resolve()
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
                    raise ValueError("Expected five non-empty fields.")

                wav_name, annotation_name, kana, alias, vowel_start = fields
                wav = manifest.parent / wav_name
                annotations = manifest.parent / annotation_name

                if wav.parent.resolve() != output_directory:
                    raise ValueError("The WAV must be in the same directory as the output.")

                timings = load_reviewed_annotations(annotations, wav, kana)
                if len(timings) != 1:
                    raise ValueError("Expected exactly one reviewed CV mora.")

                parameters = estimate_cv(timings[0], float(vowel_start.replace(",", ".")))
                numbers = {
                    name: Decimal(str(value))
                    for name, value in asdict(parameters).items()
                }
                lines.append(format_oto_line({"wav": wav.name, "alias": alias, **numbers}))
            except (OSError, EOFError, ValueError, csv.Error, wave.Error) as error:
                detail = str(error) or "incomplete WAV header"
                raise ValueError(f"Manifest line {reader.line_num}: {detail}") from error

    if not lines:
        raise ValueError("The manifest contains no CV entries.")

    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description="Export CV entries to an oto.ini file.")
    parser.add_argument("manifest", type=Path, help="Semicolon-separated CV manifest")
    parser.add_argument("output", type=Path, help="New OTO file in the WAV directory")
    parser.add_argument("--encoding", choices=("cp932", "utf-8"), default="cp932")
    args = parser.parse_args()

    try:
        lines = build_oto_lines(args.manifest, args.output.parent.resolve())
        contents = ("\r\n".join(lines) + "\r\n").encode(args.encoding)

        with args.output.open("xb") as output:
            output.write(contents)
    except FileExistsError:
        parser.error(f"Output file already exists: {args.output}")
    except (OSError, ValueError, csv.Error) as error:
        parser.error(f"Could not export CV entries: {error}")

    print(f"Exported {len(lines)} OTO entries to {args.output}")


if __name__ == "__main__":
    main()