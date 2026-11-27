"""Generate the reference OTO and compare it with CV suggestions."""

import argparse
import csv
from dataclasses import asdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

from ..alignment import MoraTiming
from ..estimator.cv import estimate_cv
from ..phonemes import pronounce_moras
from .oto import format_oto_line

_FIELDS = ("offset", "consonant", "cutoff", "preutterance", "overlap")
_REFERENCE_VALUES = tuple(map(Decimal, ("1000", "450", "-900", "100", "25")))
_VOWELS = {"a", "i", "ɯ", "e", "o"}

_REFERENCE_PAIRS = """
ka:か ki:き ku:く ke:け ko:こ kya:きゃ kyu:きゅ kyo:きょ
ga:が gi:ぎ gu:ぐ ge:げ go:ご gya:ぎゃ gyu:ぎゅ gyo:ぎょ
sa:さ shi:し su:す se:せ so:そ sha:しゃ shu:しゅ sho:しょ
za:ざ ji:じ zu:ず ze:ぜ zo:ぞ ja:じゃ ju:じゅ jo:じょ
ta:た chi:ち tsu:つ te:て to:と cha:ちゃ chu:ちゅ cho:ちょ
da:だ de:で do:ど
na:な ni:に nu:ぬ ne:ね no:の nya:にゃ nyu:にゅ nyo:にょ
ha:は hi:ひ fu:ふ he:へ ho:ほ hya:ひゃ hyu:ひゅ hyo:ひょ
ba:ば bi:び bu:ぶ be:べ bo:ぼ bya:びゃ byu:びゅ byo:びょ
pa:ぱ pi:ぴ pu:ぷ pe:ぺ po:ぽ pya:ぴゃ pyu:ぴゅ pyo:ぴょ
ma:ま mi:み mu:む me:め mo:も mya:みゃ myu:みゅ myo:みょ
ya:や yu:ゆ yo:よ
ra:ら ri:り ru:る re:れ ro:ろ rya:りゃ ryu:りゅ ryo:りょ
wa:わ wo:を a:あ i:い u:う e:え o:お n:ん
"""

type OtoEntry = tuple[str, tuple[Decimal, ...]]


def build_reference() -> dict[str, OtoEntry]:
    entries = {}
    for pair in _REFERENCE_PAIRS.split():
        stem, alias = pair.split(":")
        entries[alias] = (f"{stem}.wav", _REFERENCE_VALUES)
    return entries


def load_suggestions(path: Path, encoding: str) -> dict[str, OtoEntry]:
    """Read one suggested OTO entry per alias."""
    entries: dict[str, OtoEntry] = {}

    with path.open(encoding=encoding) as source:
        for line_number, raw_line in enumerate(source, start=1):
            line = raw_line.rstrip("\r\n")
            if not line.strip():
                continue

            wav, separator, settings = line.partition("=")
            alias, *numbers = settings.split(",")
            if not separator or not wav.lower().endswith(".wav") or len(numbers) != 5:
                raise ValueError(f"Line {line_number}: expected a valid OTO entry.")

            # A blank OTO alias uses the WAV stem for comparison.
            alias = alias or Path(wav).stem
            if alias in entries:
                raise ValueError(f"Line {line_number}: duplicate alias {alias!r}.")

            try:
                values = tuple(Decimal(number.strip()) for number in numbers)
            except InvalidOperation as error:
                raise ValueError(f"Line {line_number}: invalid numeric field.") from error

            if not all(value.is_finite() for value in values):
                raise ValueError(f"Line {line_number}: numeric fields must be finite.")

            entries[alias] = (wav, values)

    if not entries:
        raise ValueError("The suggested OTO contains no entries.")

    return entries


def build_demo_suggestions(reference: dict[str, OtoEntry]) -> dict[str, OtoEntry]:
    """Exercise the CV estimator with fictional timings and no WAV files."""
    entries = {}
    for alias, (wav, _) in reference.items():
        mora, = pronounce_moras(alias)
        if len(mora.phones) != 2 or mora.phones[-1] not in _VOWELS:
            continue

        timing = MoraTiming(mora.kana, mora.phones, 980.0, 1880.0)
        parameters = asdict(estimate_cv(timing, vowel_start_ms=1110.0))
        values = tuple(Decimal(str(parameters[field])) for field in _FIELDS)
        entries[alias] = (wav, values)

    return entries


def write_report(
    path: Path,
    reference: dict[str, OtoEntry],
    suggested: dict[str, OtoEntry],
    source: str,
) -> None:
    """Write an Excel-compatible CSV with signed differences in milliseconds."""
    header = ["alias", "status", "source", "reference_wav", "suggested_wav"]
    for field in _FIELDS:
        header.extend((f"{field}_reference", f"{field}_suggested", f"{field}_delta"))

    with path.open("x", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output, delimiter=";")
        writer.writerow(header)

        for alias in dict.fromkeys([*reference, *suggested]):
            old = reference.get(alias)
            new = suggested.get(alias)

            if old is None:
                status = "suggested_only"
            elif new is None:
                status = "reference_only"
            elif old == new:
                status = "unchanged"
            else:
                status = "changed"

            row = [alias, status, source, old[0] if old else "", new[0] if new else ""]
            for index in range(len(_FIELDS)):
                before = old[1][index] if old else None
                after = new[1][index] if new else None
                delta = after - before if before is not None and after is not None else None

                for value in (before, after, delta):
                    row.append("" if value is None else format(value, "f").replace(".", ","))

            writer.writerow(row)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate the reference OTO and compare it by alias."
    )
    parser.add_argument("output_dir", type=Path, help="A new directory for the output files")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true", help="Use fictional CV timings")
    mode.add_argument("--suggested", type=Path, help="Path to the suggested oto.ini")
    parser.add_argument("--suggested-encoding", choices=("cp932", "utf-8"), default="cp932")
    args = parser.parse_args()

    try:
        reference = build_reference()
        if args.demo:
            suggested = build_demo_suggestions(reference)
            source = "synthetic_demo"
        else:
            encoding = "utf-8-sig" if args.suggested_encoding == "utf-8" else "cp932"
            suggested = load_suggestions(args.suggested, encoding)
            source = "suggested_oto"

        lines = [
            format_oto_line(
                {"wav": wav, "alias": alias, **dict(zip(_FIELDS, values, strict=True))}
            )
            for alias, (wav, values) in reference.items()
        ]

        args.output_dir.mkdir()
        (args.output_dir / "oto.ini").write_bytes(
            ("\r\n".join(lines) + "\r\n").encode("cp932")
        )
        write_report(args.output_dir / "oto_comparison.csv", reference, suggested, source)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(f"Could not compare OTO entries: {error}")

    print(f"Generated {len(reference)} reference entries and compared {len(suggested)} suggestions.")
    print(f"Files saved in {args.output_dir}")


if __name__ == "__main__":
    main()