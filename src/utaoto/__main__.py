"""Command-line interface for UtaOTO AI."""

import argparse
import json
import wave
from dataclasses import asdict
from pathlib import Path

from .audio import analyze_wav


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Measure peak and RMS amplitude in a PCM WAV recording."
    )
    parser.add_argument("wav", type=Path, help="Path to a PCM WAV file")
    parser.add_argument("--window-ms", type=float, default=20, help="Window size in ms")
    parser.add_argument(
        "--threshold-dbfs",
        type=float,
        default=-45,
        help="Low-energy threshold in dBFS",
    )
    args = parser.parse_args()

    try:
        result = analyze_wav(
            args.wav,
            window_ms=args.window_ms,
            threshold_dbfs=args.threshold_dbfs,
        )
    except (OSError, wave.Error, EOFError, ValueError) as error:
        parser.error(f"Could not analyze the WAV file: {error or 'incomplete header'}")

    print(json.dumps(asdict(result), indent=2))


if __name__ == "__main__":
    main()
