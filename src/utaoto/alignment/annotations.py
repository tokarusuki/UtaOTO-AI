"""Load and validate manually reviewed mora annotations."""

import csv
import re
import wave
from decimal import Decimal
from pathlib import Path

from ..phonemes import pronounce_moras
from .baseline import MoraTiming

_COLUMNS = ("mora_index", "kana", "phones", "start_ms", "end_ms", "method")
_MILLISECONDS = re.compile(r"[0-9]+(?:[.,][0-9]{1,6})?")


def _read_time(value: str, column: str, line: int) -> Decimal:
    value = value.strip()
    if not _MILLISECONDS.fullmatch(value):
        raise ValueError(
            f"CSV line {line}: {column} must be a non-negative time in milliseconds "
            "with up to six decimal places."
        )
    return Decimal(value.replace(",", "."))


def load_reviewed_annotations(
    csv_path: str | Path,
    wav_path: str | Path,
    kana: str,
) -> tuple[MoraTiming, ...]:
    """Validate reviewed mora intervals against a PCM WAV and its transcription."""
    expected = pronounce_moras(kana)

    with wave.open(str(wav_path), "rb") as recording:
        frame_count = recording.getnframes()
        sample_rate = recording.getframerate()

    if frame_count <= 0 or sample_rate <= 0:
        raise ValueError("The WAV must contain audio and have a positive sample rate.")

    duration_ms = Decimal(frame_count) * 1000 / sample_rate

    # CSV export rounds times to six decimal places.
    end_tolerance_ms = Decimal("0.0000005")
    timings: list[MoraTiming] = []
    previous_end = Decimal(0)

    with Path(csv_path).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, delimiter=";", strict=True)
        if tuple(reader.fieldnames or ()) != _COLUMNS:
            raise ValueError(f"Expected CSV columns: {';'.join(_COLUMNS)}")

        for index, row in enumerate(reader, start=1):
            line = reader.line_num
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"CSV line {line}: incorrect number of fields.")
            if index > len(expected):
                raise ValueError(f"CSV line {line}: unexpected extra mora.")
            if row["mora_index"].strip() != str(index):
                raise ValueError(f"CSV line {line}: expected mora_index {index}.")

            mora = expected[index - 1]
            if row["kana"].strip() != mora.kana:
                raise ValueError(f"CSV line {line}: expected kana {mora.kana!r}.")
            if tuple(row["phones"].split()) != mora.phones:
                raise ValueError(
                    f"CSV line {line}: expected phones {' '.join(mora.phones)!r}."
                )
            if row["method"].strip() != "manual_review":
                raise ValueError(f"CSV line {line}: expected method manual_review.")

            start = _read_time(row["start_ms"], "start_ms", line)
            end = _read_time(row["end_ms"], "end_ms", line)
            if start < previous_end:
                raise ValueError(f"CSV line {line}: interval overlaps the previous mora.")
            if end <= start:
                raise ValueError(f"CSV line {line}: end_ms must be greater than start_ms.")
            if end > duration_ms + end_tolerance_ms:
                raise ValueError(f"CSV line {line}: interval exceeds the WAV duration.")

            timings.append(
                MoraTiming(mora.kana, mora.phones, float(start), float(end))
            )
            previous_end = end

    if len(timings) != len(expected):
        raise ValueError(f"Expected {len(expected)} moras, found {len(timings)}.")

    return tuple(timings)
