"""Convert Japanese kana into mora-level pronunciation labels."""

from dataclasses import dataclass

from .japanese import split_moras

_VOWELS = ("a", "i", "ɯ", "e", "o")

_ROWS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("あいうえお", ("", "", "", "", "")),
    ("かきくけこ", ("k", "k", "k", "k", "k")),
    ("がぎぐげご", ("g", "g", "g", "g", "g")),
    ("さしすせそ", ("s", "ɕ", "s", "s", "s")),
    ("ざじずぜぞ", ("z", "dʑ", "z", "z", "z")),
    ("たちつてと", ("t", "tɕ", "ts", "t", "t")),
    ("だぢづでど", ("d", "dʑ", "z", "d", "d")),
    ("なにぬねの", ("n", "n", "n", "n", "n")),
    ("はひふへほ", ("h", "ç", "ɸ", "h", "h")),
    ("ばびぶべぼ", ("b", "b", "b", "b", "b")),
    ("ぱぴぷぺぽ", ("p", "p", "p", "p", "p")),
    ("まみむめも", ("m", "m", "m", "m", "m")),
    ("らりるれろ", ("ɾ", "ɾ", "ɾ", "ɾ", "ɾ")),
)

_SINGLE_PHONES = {
    kana: (onset, vowel) if onset else (vowel,)
    for row, onsets in _ROWS
    for kana, onset, vowel in zip(row, onsets, _VOWELS, strict=True)
}
_SINGLE_PHONES.update(
    {
        "や": ("j", "a"),
        "ゆ": ("j", "ɯ"),
        "よ": ("j", "o"),
        "わ": ("w", "a"),
        "を": ("o",),
        "ゔ": ("v", "ɯ"),
        "ん": ("N",),
        "っ": ("Q",),
    }
)

_PALATAL_ONSETS = {
    "き": "kʲ",
    "ぎ": "gʲ",
    "し": "ɕ",
    "じ": "dʑ",
    "ち": "tɕ",
    "ぢ": "dʑ",
    "に": "ɲ",
    "ひ": "ç",
    "び": "bʲ",
    "ぴ": "pʲ",
    "み": "mʲ",
    "り": "ɾʲ",
}

_SMALL_KANA_VOWELS = {
    "ぁ": "a",
    "ぃ": "i",
    "ぅ": "ɯ",
    "ぇ": "e",
    "ぉ": "o",
    "ゃ": "a",
    "ゅ": "ɯ",
    "ょ": "o",
}

_COMBINED_ONSETS = {
    "い": "j",
    "う": "w",
    "つ": "ts",
    "て": "t",
    "と": "t",
    "で": "d",
    "ど": "d",
    "ふ": "ɸ",
    "ゔ": "v",
}

_SPECIAL_COMBINED_ONSETS = {
    "てゅ": "tʲ",
    "でゅ": "dʲ",
    "ふゅ": "ɸʲ",
    "ゔゅ": "vʲ",
}


@dataclass(frozen=True)
class MoraPronunciation:
    """Normalized kana and pronunciation labels for a single mora."""

    kana: str
    phones: tuple[str, ...]


def pronounce_moras(text: str) -> tuple[MoraPronunciation, ...]:
    """Return pronunciation labels grouped by mora.

    N marks a moraic nasal and Q marks gemination. A long-vowel mark
    repeats the preceding vowel as its own mora. Labels are intended
    for alignment and omit context-dependent pronunciation detail.
    """
    result: list[MoraPronunciation] = []

    for mora in split_moras(text):
        if mora == "ー":
            phones = (result[-1].phones[-1],)
        elif len(mora) == 1:
            phones = _SINGLE_PHONES[mora]
        else:
            base, small_kana = mora
            onset = _SPECIAL_COMBINED_ONSETS.get(mora)
            if onset is None:
                onset = _PALATAL_ONSETS.get(base) or _COMBINED_ONSETS[base]
            phones = (onset, _SMALL_KANA_VOWELS[small_kana])

        result.append(MoraPronunciation(mora, phones))

    return tuple(result)


def kana_to_phones(text: str) -> tuple[str, ...]:
    """Return a flat sequence of pronunciation labels for a kana string."""
    return tuple(phone for mora in pronounce_moras(text) for phone in mora.phones)
