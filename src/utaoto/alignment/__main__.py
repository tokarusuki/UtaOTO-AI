"""Export estimated mora timings to a CSV file."""

import argparse
import csv
import wave
from pathlib import Path

from . import align_moras


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export estimated mora timings from a PCM WAV recording."
    )
    parser.add_argument("wav", type=Path, help="Path to the PCM WAV recording")
    parser.add_argument("kana", help="Kana transcription of the recording")
    parser.add_argument("output", type=Path, help="Path to a new CSV file")
    parser.add_argument("--window-ms", type=float, default=20, help="Window size in ms")
    parser.add_argument(
        "--threshold-dbfs",
        type=float,
        default=-45,
        help="Low-energy threshold in dBFS",
    )
    parser.add_argument(
        "--refine",
        action="store_true",
        help="Adjust internal boundaries using nearby RMS minima",
    )
    args = parser.parse_args()

    try:
        timings = align_moras(
            args.wav,
            args.kana,
            window_ms=args.window_ms,
            threshold_dbfs=args.threshold_dbfs,
            refine_boundaries=args.refine,
        )
    except (OSError, wave.Error, EOFError, ValueError) as error:
        parser.error(f"Could not align the recording: {error or 'incomplete WAV header'}")

    method = "rms_refined" if args.refine else "uniform"
    try:
        with args.output.open("x", encoding="utf-8-sig", newline="") as output:
            writer = csv.writer(output, delimiter=";")
            writer.writerow(
                ["mora_index", "kana", "phones", "start_ms", "end_ms", "method"]
            )
            for index, timing in enumerate(timings, start=1):
                writer.writerow(
                    [
                        index,
                        timing.kana,
                        " ".join(timing.phones),
                        f"{timing.start_ms:.6f}".replace(".", ","),
                        f"{timing.end_ms:.6f}".replace(".", ","),
                        method,
                    ]
                )
    except FileExistsError:
        parser.error(f"Output file already exists: {args.output}")
    except OSError as error:
        parser.error(f"Could not write the CSV file: {error}")

    print(f"Exported {len(timings)} mora timings to {args.output}")


if __name__ == "__main__":
    main()
