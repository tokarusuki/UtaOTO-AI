"""Generate Japanese CV OTO entries and package them with the source voicebank."""

import argparse
import shutil
import tempfile
import wave
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from ..alignment import MoraTiming
from ..audio import analyze_wav
from ..formats.compare_oto import build_reference
from ..formats.oto import format_oto_line
from ..phonemes import pronounce_moras
from .cv import OtoParameters, estimate_cv


def estimate_recording(wav: Path, alias: str) -> OtoParameters:
    """Estimate a CV entry from short-window RMS and a vowel-onset heuristic."""
    mora, = pronounce_moras(alias)
    windows = analyze_wav(wav, window_ms=10).windows
    loudest = max(window.rms for window in windows)
    if loudest == 0:
        raise ValueError("The recording is silent.")

    active_threshold = max(10 ** (-55 / 20), loudest * 0.08)
    active = [
        index for index, window in enumerate(windows)
        if window.rms >= active_threshold
    ]
    if not active:
        raise ValueError("No audio was detected above the minimum level.")

    first, last = active[0], active[-1]
    start = windows[first].start_ms
    end = windows[last].end_ms
    duration = end - start

    if len(mora.phones) == 1:
        # Vowel-only and moraic nasal recordings use a separate initial rule.
        return OtoParameters(
            offset=start,
            consonant=duration * 0.35,
            cutoff=-duration,
            preutterance=0.0,
            overlap=0.0,
        )

    # Look for two consecutive stronger windows early in the active region.
    # Their energy is a proxy for vowel onset, especially for stop consonants.
    search_end = start + duration * 0.5
    vowel_threshold = loudest * 0.55
    vowel_start = start + duration * 0.25

    for index in range(first, last):
        current = windows[index]
        following = windows[index + 1]
        midpoint = (current.start_ms + current.end_ms) / 2
        if midpoint > search_end:
            break
        if min(current.rms, following.rms) >= vowel_threshold:
            vowel_start = midpoint
            break

    timing = MoraTiming(mora.kana, mora.phones, start, end)
    return estimate_cv(timing, vowel_start)


def resolve_alias(stem: str, romanized: dict[str, str]) -> str:
    """Resolve a filename stem to one supported Japanese mora."""
    alias = romanized.get(stem.casefold(), stem)
    moras = pronounce_moras(alias)
    if len(moras) != 1 or moras[0].kana == "っ":
        raise ValueError("Expected a supported single-mora kana or romaji filename.")
    return moras[0].kana


def zip_member_path(name: str) -> PurePosixPath:
    """Validate a ZIP path that will be carried into the output archive."""
    path = PurePosixPath(name)
    if (
        not path.parts
        or path.is_absolute()
        or ".." in path.parts
        or "\\" in name
        or ":" in name
    ):
        raise ValueError(f"Unsupported ZIP path: {name!r}.")
    return path


def generate_zip(source: Path, output: Path) -> int:
    """Generate one OTO file per WAV directory and preserve the input files."""
    romanized = {
        Path(wav).stem.casefold(): alias
        for alias, (wav, _) in build_reference().items()
    }
    entries: dict[PurePosixPath, list[str]] = {}

    with ZipFile(source) as original, tempfile.TemporaryDirectory() as temporary:
        members = []
        seen: set[str] = set()
        for member in original.infolist():
            path = zip_member_path(member.filename)
            key = path.as_posix().casefold()
            if key in seen:
                raise ValueError(f"Duplicate ZIP path: {member.filename!r}.")
            seen.add(key)
            if not member.is_dir():
                members.append((member, path))

        wav_path = Path(temporary) / "sample.wav"
        for member, path in members:
            if path.suffix.lower() != ".wav":
                continue

            try:
                alias = resolve_alias(path.stem, romanized)
                with original.open(member) as source_wav, wav_path.open("wb") as local:
                    shutil.copyfileobj(source_wav, local)

                parameters = estimate_recording(wav_path, alias)
                values = {
                    key: Decimal(str(value))
                    for key, value in asdict(parameters).items()
                }
                line = format_oto_line({"wav": path.name, "alias": alias, **values})
                line.encode("cp932")
            except (OSError, EOFError, ValueError, wave.Error) as error:
                raise ValueError(
                    f"{member.filename}: {error or 'incomplete WAV header'}"
                ) from error

            entries.setdefault(path.parent / "oto.ini", []).append(line)

        if not entries:
            raise ValueError("The ZIP contains no WAV recordings.")

        replaced = {path.as_posix().casefold() for path in entries}
        package = Path(temporary) / "generated.zip"
        with ZipFile(package, "w", compression=ZIP_DEFLATED) as result:
            for member, path in members:
                if path.as_posix().casefold() in replaced:
                    continue
                with original.open(member) as incoming, result.open(
                    path.as_posix(), "w", force_zip64=True
                ) as outgoing:
                    shutil.copyfileobj(incoming, outgoing)

            for path, lines in entries.items():
                contents = ("\r\n".join(lines) + "\r\n").encode("cp932")
                result.writestr(path.as_posix(), contents)

        with package.open("rb") as generated, output.open("xb") as destination:
            shutil.copyfileobj(generated, destination)

    return sum(len(lines) for lines in entries.values())


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate Japanese CV OTO settings from a voicebank ZIP."
    )
    parser.add_argument("input", type=Path, help="ZIP containing the source WAVs")
    parser.add_argument("output", type=Path, help="Path to a new output ZIP")
    args = parser.parse_args()

    try:
        count = generate_zip(args.input, args.output)
    except (OSError, ValueError, BadZipFile, RuntimeError) as error:
        parser.error(f"Could not generate the voicebank ZIP: {error}")

    print(f"Generated {count} JP CV OTO entries in {args.output}")


if __name__ == "__main__":
    main()
