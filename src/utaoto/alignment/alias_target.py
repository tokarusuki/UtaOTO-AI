"""Locate a Japanese alias target in reviewed mora timings."""

from collections.abc import Sequence
from dataclasses import dataclass

from ..formats.aliases import ParsedAlias, parse_alias
from .baseline import MoraTiming


@dataclass(frozen=True)
class AliasTarget:
    """The target mora and its preceding mora when required by the alias."""

    alias: ParsedAlias
    mora_index: int
    target: MoraTiming
    previous: MoraTiming | None


def locate_alias_target(
    timings: Sequence[MoraTiming],
    alias: str,
    mora_index: int,
) -> AliasTarget:
    """Resolve an alias using the one-based index from the reviewed CSV."""
    parsed = parse_alias(alias)

    if not 1 <= mora_index <= len(timings):
        raise ValueError(f"mora_index must be between 1 and {len(timings)}.")

    target = timings[mora_index - 1]
    if target.kana != parsed.target_kana:
        raise ValueError(
            f"Mora {mora_index} is {target.kana!r}; "
            f"the alias requires {parsed.target_kana!r}."
        )

    if parsed.phrase_initial and mora_index != 1:
        raise ValueError("The '-' prefix requires the first mora in the recording.")

    previous = None
    if parsed.previous_phone is not None:
        if mora_index == 1:
            raise ValueError("A vowel context requires a preceding mora.")

        previous = timings[mora_index - 2]
        actual_phone = previous.phones[-1] if previous.phones else None
        if actual_phone != parsed.previous_phone:
            raise ValueError(
                f"Mora {mora_index - 1} ends with {actual_phone!r}; "
                f"the alias requires {parsed.previous_phone!r}."
            )

    return AliasTarget(parsed, mora_index, target, previous)