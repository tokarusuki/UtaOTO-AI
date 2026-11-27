"""Parse Japanese UTAU aliases with optional leading context."""

from dataclasses import dataclass

from ..phonemes import pronounce_moras

_CONTEXT_PHONES = {
    "a": "a",
    "i": "i",
    "u": "ɯ",
    "e": "e",
    "o": "o",
}


@dataclass(frozen=True)
class ParsedAlias:
    """Preserve the original alias and expose its normalized target mora."""

    alias: str
    target_kana: str
    target_phones: tuple[str, ...]
    context_prefix: str | None
    previous_phone: str | None

    @property
    def phrase_initial(self) -> bool:
        return self.context_prefix == "-"


def parse_alias(alias: str) -> ParsedAlias:
    """Parse a single kana mora, optionally preceded by a context prefix."""
    if any(character in alias for character in "\r\n\0"):
        raise ValueError("An alias must fit on one line.")

    parts = alias.split()
    if len(parts) == 1:
        prefix = None
        target_text = parts[0]
    elif len(parts) == 2:
        prefix, target_text = parts
        if prefix != "-" and prefix not in _CONTEXT_PHONES:
            raise ValueError(f"Unsupported alias context: {prefix!r}.")
    else:
        raise ValueError("Expected one kana mora with an optional context prefix.")

    moras = pronounce_moras(target_text)
    if len(moras) != 1:
        raise ValueError("The alias target must contain exactly one mora.")

    target = moras[0]
    return ParsedAlias(
        alias=alias,
        target_kana=target.kana,
        target_phones=target.phones,
        context_prefix=prefix,
        previous_phone=_CONTEXT_PHONES.get(prefix) if prefix is not None else None,
    )