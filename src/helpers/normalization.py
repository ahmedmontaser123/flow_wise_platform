import json
import re
from typing import Any

from helpers.spacy_cleaner import _CLEANER


# ============================================================
# 3. INPUT NORMALIZATION AND HELPERS
# ============================================================

def parse_object(data: dict[str, Any] | str, name: str = "input") -> dict[str, Any]:
    """
    Accepts either:
        - dict
        - JSON object string

    Rejects invalid input instead of silently returning {}.
    """

    if isinstance(data, str):
        try:
            data = json.loads(data)

        except json.JSONDecodeError as exc:
            raise ValueError(
                f"{name} is a string but not valid JSON."
            ) from exc

    if not isinstance(data, dict):
        raise TypeError(
            f"{name} must be a dictionary or JSON object string. "
            f"Received: {type(data).__name__}"
        )

    return data


def normalize_keys(data: Any) -> Any:
    """
    Recursively lowercase dictionary keys.
    Preserves values and list order.
    """

    if isinstance(data, dict):
        return {
            str(key).lower(): normalize_keys(value)
            for key, value in data.items()
        }

    if isinstance(data, list):
        return [normalize_keys(item) for item in data]

    if isinstance(data, tuple):
        return tuple(normalize_keys(item) for item in data)

    return data


def lower_keys(data: Any) -> dict[str, Any]:
    """Backward-compatible alias."""
    return normalize_keys(data) if isinstance(data, dict) else {}


def norm(value: Any) -> str:
    return _CLEANER.clean(value)


def empty(value: Any) -> bool:
    if value is None:
        return True

    if isinstance(value, str):
        return not value.strip()

    if isinstance(value, (list, tuple, dict, set)):
        return len(value) == 0

    return False


def is_pair(value: Any) -> bool:
    """
    True for:
        ("Python", True)
        ["Python", True]
        (["Computer Science", "Data Science"], True)
    """

    return (
        isinstance(value, (list, tuple))
        and len(value) == 2
        and isinstance(value[1], bool)
    )


def is_range(value: Any) -> bool:
    if not isinstance(value, dict):
        return False

    keys = {str(k).lower() for k in value}

    return (
        bool(keys & {"min", "max"})
        and keys <= {"min", "max", "required"}
    )


def pair(value: Any) -> tuple[Any, bool]:
    if is_pair(value):
        return value[0], value[1]

    return value, False


def spec_empty(value: Any) -> bool:
    if is_range(value):
        return False

    return empty(pair(value)[0])


def pretty(key: Any) -> str:
    return str(key).replace("_", " ").strip().capitalize()


def flat_strings(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [
            text
            for child in value.values()
            for text in flat_strings(child)
        ]

    if isinstance(value, (list, tuple, set)):
        return [
            text
            for child in value
            for text in flat_strings(child)
        ]

    return [] if empty(value) else [str(value)]


def exact_phrase_hit(phrase: Any, cleaned_text: str) -> bool:
    """
    Phrase matching with word boundaries.

    Prevents:
        java matching javascript
        git matching github
    """

    phrase = norm(phrase)

    if not phrase or not cleaned_text:
        return False

    return bool(
        re.search(
            rf"(?<!\w){re.escape(phrase)}(?!\w)",
            cleaned_text,
        )
    )


def alternatives(value: Any) -> list[str]:
    """
    Convert a requirement into acceptable alternatives.

    IMPORTANT:
    - A list means explicit alternatives.
    - 'or' and '/' can separate alternatives.
    - Commas are NOT automatically treated as separators.

    This prevents:
        'Alexandria, Egypt'
    from becoming:
        ['Alexandria', 'Egypt']
    """

    if isinstance(value, (list, tuple)):
        return [
            norm(item)
            for item in value
            if norm(item)
        ]

    if empty(value):
        return []

    text = str(value)

    text = re.sub(
        r"\b(or\s+)?related fields?\b",
        "",
        text,
        flags=re.I,
    )

    parts = re.split(r"\bor\b|/", text, flags=re.I)

    return [
        norm(part)
        for part in parts
        if norm(part)
    ]


def option_index(options: list[Any] | tuple[Any, ...], value: Any) -> int | None:
    normalized = [norm(option) for option in options]
    value = norm(value)

    return (
        normalized.index(value)
        if value in normalized
        else None
    )
