import re
from typing import Any

from helpers.ats_config import EXCLUDE_TEXT, IGNORED_KEYS
from helpers.normalization import empty, lower_keys, pretty


# ============================================================
# 7. CV TEXT HELPERS
# ============================================================

def redact(text: Any, cv: dict[str, Any]) -> str:
    """
    Remove personal information before keyword searching.
    """

    text = str(text or "")

    # Emails.
    text = re.sub(
        r"[\w.+-]+@[\w-]+\.[\w.-]+",
        " ",
        text,
    )

    # URLs.
    text = re.sub(
        r"(https?://\S+|www\.\S+|\S*linkedin\.com\S*)",
        " ",
        text,
        flags=re.I,
    )

    def redact_phone(match: re.Match[str]) -> str:
        return (
            " "
            if sum(
                char.isdigit()
                for char in match.group()
            ) >= 9
            else match.group()
        )

    # Phone numbers.
    text = re.sub(
        r"\+?\d[\d\s().-]{7,}\d",
        redact_phone,
        text,
    )

    # Candidate name.
    full_name = (
        lower_keys(cv).get("full_name")
        or lower_keys(cv).get("name")
        or ""
    )

    for part in str(full_name).split():
        if len(part) > 2:
            text = re.sub(
                re.escape(part),
                " ",
                text,
                flags=re.I,
            )

    return re.sub(
        r"\s+",
        " ",
        text,
    ).strip()


def flatten_text(value: Any) -> str:
    if isinstance(value, dict):
        parts = []

        for key, child in value.items():
            if str(key).lower() in EXCLUDE_TEXT:
                continue

            if empty(child):
                continue

            text = flatten_text(child)

            if text:
                parts.append(text)

        return "; ".join(parts)

    if isinstance(value, (list, tuple, set)):
        return ", ".join(
            text
            for text in (
                flatten_text(item)
                for item in value
            )
            if text
        )

    return "" if empty(value) else str(value)


def cv_to_text(cv: dict[str, Any]) -> str:
    cv = lower_keys(cv)

    if cv.get("cv_text"):
        return redact(
            cv["cv_text"],
            cv,
        )

    lines = []

    for key, value in cv.items():
        if key in EXCLUDE_TEXT or key in IGNORED_KEYS:
            continue

        text = flatten_text(value)

        if text:
            lines.append(
                f"{pretty(key)}: {text}"
            )

    return redact(
        "\n".join(lines),
        cv,
    )
