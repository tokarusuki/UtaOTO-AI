"""Split Japanese kana into moras for voicebank alias analysis."""

import unicodedata

_SINGLE_MORAS = frozenset(
    "あいうえお"
    "かきくけこがぎぐげご"
    "さしすせそざじずぜぞ"
    "たちつてとだぢづでど"
    "なにぬねの"
    "はひふへほばびぶべぼぱぴぷぺぽ"
    "まみむめも"
    "やゆよ"
    "らりるれろ"
    "わをんっゔ"
)

_COMBINED_MORAS = frozenset(
    {
        base + vowel
        for base in "きぎしじちぢにひびぴみり"
        for vowel in "ゃゅょ"
    }
    | set(
        """
        いぇ うぃ うぇ うぉ
        きぇ ぎぇ しぇ じぇ ちぇ にぇ ひぇ びぇ ぴぇ みぇ りぇ
        つぁ つぃ つぇ つぉ
        てぃ てゅ とぅ でぃ でゅ どぅ
        ふぁ ふぃ ふぇ ふぉ ふゅ
        ゔぁ ゔぃ ゔぇ ゔぉ ゔゅ
        """.split()
    )
)

_SMALL_KANA = frozenset("ぁぃぅぇぉゃゅょゎ")
_LONG_VOWEL_MARK = "ー"
_KATAKANA_TO_HIRAGANA = str.maketrans(
    {
        chr(codepoint): chr(codepoint - 0x60)
        for codepoint in range(ord("ァ"), ord("ヶ") + 1)
    }
)


def split_moras(text: str) -> tuple[str, ...]:
    """Return normalized hiragana moras from a single kana sequence.

    Full-width and half-width katakana are accepted. The moraic nasal
    (ん), gemination marker (っ), and long-vowel marker (ー) each count
    as one mora. Unsupported characters and combinations raise ValueError.
    """
    kana = unicodedata.normalize("NFKC", text).strip()
    kana = kana.translate(_KATAKANA_TO_HIRAGANA)
    if not kana:
        raise ValueError("Expected a non-empty kana sequence.")

    moras: list[str] = []
    for index, char in enumerate(kana):
        if char in _SMALL_KANA:
            combined = moras[-1] + char if moras else char
            if combined not in _COMBINED_MORAS:
                raise ValueError(
                    f"Unsupported kana combination at position {index + 1}: "
                    f"{combined!r}."
                )
            moras[-1] = combined
        elif char == _LONG_VOWEL_MARK:
            if not moras or moras[-1] in {"ん", "っ"}:
                raise ValueError(
                    f"Expected a vowel-bearing mora before ー at position {index + 1}."
                )
            moras.append(char)
        elif char in _SINGLE_MORAS:
            moras.append(char)
        else:
            raise ValueError(f"Unsupported character at position {index + 1}: {char!r}.")

    return tuple(moras)
