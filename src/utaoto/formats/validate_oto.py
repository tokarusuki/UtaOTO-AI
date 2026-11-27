"""Validate OTO entries against PCM WAV recordings."""

import argparse
import math
import wave
from pathlib import Path

_FIELDS = ("offset", "consonant", "cutoff", "preutterance", "overlap")
_TOLERANCE_MS = 0.000001


def read_wav_duration(path: Path) -> float:
    """Return the declared duration of a non-empty PCM WAV in milliseconds."""
    with wave.open(str(path), "rb") as recording:
        rate = recording.getframerate()
        frames = recording.getnframes()

    if rate <= 0 or frames <= 0:
        raise ValueError("The WAV must contain audio and have a positive sample rate.")

    return frames * 1000 / rate

def validate_oto_timing(
    duration_ms: float,
    offset: float,
    consonant: float,
    cutoff: float,
    preutterance: float,
    overlap: float,
) -> list[str]:
    """Return timing errors for an OTO entry and its WAV duration."""
    values = (offset, consonant, cutoff, preutterance, overlap)
    if not all(math.isfinite(value) for value in values):
        return ["All five timing fields must contain finite numbers."]

    usable_start = max(0.0, offset)
    usable_end = offset - cutoff if cutoff < 0 else duration_ms - cutoff
    if usable_end <= usable_start or usable_end > duration_ms + _TOLERANCE_MS:
        return [
            f"offset and cutoff define an invalid region "
            f"for a {duration_ms:.3f} ms WAV."
        ]

    errors = []
    for field, relative_time in (
        ("consonant", consonant),
        ("preutterance", preutterance),
    ):
        position = offset + relative_time
        if not usable_start - _TOLERANCE_MS <= position <= usable_end + _TOLERANCE_MS:
            errors.append(
                f"{field} falls outside the usable region "
                f"({position:.3f} ms from the WAV start)."
            )

    return errors


def validate_oto(path: Path, encoding: str = "cp932") -> tuple[int, list[str]]:
    """Return the entry count and all detected validation errors."""
    errors: list[str] = []
    durations: dict[Path, float] = {}
    entry_count = 0

    with path.open(encoding=encoding) as source:
        for line_number, raw_line in enumerate(source, start=1):
            line = raw_line.rstrip("\r\n")
            if not line.strip():
                continue

            entry_count += 1
            try:
                wav_name, separator, settings = line.partition("=")
                fields = settings.split(",")
                if not separator or len(fields) != 6:
                    raise ValueError("Expected WAV=alias followed by five numeric fields.")
                if (
                    not wav_name.lower().endswith(".wav")
                    or any(char in wav_name for char in "/\\:\0")
                ):
                    raise ValueError("Expected a WAV filename in the OTO directory.")

                values = []
                for field, text in zip(_FIELDS, fields[1:], strict=True):
                    try:
                        value = float(text)
                    except ValueError:
                        raise ValueError(f"{field} must be a number.") from None
                    if not math.isfinite(value):
                        raise ValueError(f"{field} must be finite.")
                    values.append(value)

                wav = path.parent / wav_name
                if not wav.is_file():
                    raise ValueError(f"WAV not found: {wav_name}")
                if wav not in durations:
                    durations[wav] = read_wav_duration(wav)

                for message in validate_oto_timing(durations[wav], *values):
                    errors.append(f"Line {line_number}: {message}")
                    
            except (OSError, EOFError, ValueError, wave.Error) as error:
                errors.append(f"Line {line_number}: {error or 'incomplete WAV header'}")

    if entry_count == 0:
        errors.append("The OTO file contains no entries.")

    return entry_count, errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate an oto.ini file.")
    parser.add_argument("oto", type=Path, help="OTO file next to its WAV recordings")
    parser.add_argument("--encoding", choices=("cp932", "utf-8"), default="cp932")
    args = parser.parse_args()

    encoding = "utf-8-sig" if args.encoding == "utf-8" else args.encoding
    try:
        count, errors = validate_oto(args.oto, encoding)
    except (OSError, UnicodeError) as error:
        parser.error(f"Could not read the OTO file: {error}")

    if errors:
        for error in errors:
            print(error)
        parser.exit(1, f"Found {len(errors)} errors in {count} OTO entries.\n")

    print(f"Validated {count} OTO entries.")


if __name__ == "__main__":
    main()