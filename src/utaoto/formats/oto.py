"""Export a single OTO entry from an estimator preview."""

import argparse
import json
from decimal import Decimal
from pathlib import Path

_FIELDS = ("offset", "consonant", "cutoff", "preutterance", "overlap")


def format_oto_line(preview: dict) -> str:
    """Serialize a preview using the field order expected by oto.ini."""
    wav = preview["wav"]
    alias = preview["alias"]

    if (
        not isinstance(wav, str)
        or not wav.lower().endswith(".wav")
        or any(char in wav for char in "/\\=\r\n\0")
    ):
        raise ValueError("wav must be a WAV filename without a directory.")

    if (
        not isinstance(alias, str)
        or not alias.strip()
        or any(char in alias for char in ",\r\n\0")
    ):
        raise ValueError("alias must be non-empty and contain no commas or line breaks.")

    values = []
    for field in _FIELDS:
        value = preview[field]
        if not isinstance(value, Decimal) or not value.is_finite():
            raise ValueError(f"{field} must be a finite JSON number.")

        text = format(value, "f")
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        values.append(text)

    return f"{wav}={alias},{','.join(values)}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Export one oto.ini entry.")
    parser.add_argument("preview", type=Path, help="JSON preview from the CV estimator")
    parser.add_argument("output", type=Path, help="Path to a new oto.ini file")
    parser.add_argument("--encoding", choices=("cp932", "utf-8"), default="cp932")
    args = parser.parse_args()

    try:
        with args.preview.open(encoding="utf-8-sig") as source:
            preview = json.load(source, parse_float=Decimal, parse_int=Decimal)

        line = format_oto_line(preview)
        encoded = (line + "\r\n").encode(args.encoding)

        with args.output.open("xb") as output:
            output.write(encoded)
    except FileExistsError:
        parser.error(f"Output file already exists: {args.output}")
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(f"Could not export the OTO entry: {error}")

    print(f"Exported one OTO entry to {args.output}")


if __name__ == "__main__":
    main()