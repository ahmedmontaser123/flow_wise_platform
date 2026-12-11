from typing import Any

from helpers.ats_config import IGNORED_KEYS
from helpers.normalization import (
    alternatives,
    empty,
    exact_phrase_hit,
    flat_strings,
    is_pair,
    is_range,
    lower_keys,
    norm,
    option_index,
    pair,
    pretty,
    spec_empty,
)
from schema.criterion_schema import Criterion


# ============================================================
# 5. STRUCTURED FIELD MATCHING
# ============================================================

def numeric_score(candidate: float, required: float, mode: str) -> float:
    if mode == "equal":
        return 1.0 if candidate == required else 0.0

    gap = (
        required - candidate
        if mode == "at_least"
        else candidate - required
    )

    if gap <= 0:
        return 1.0

    tolerance = max(1, 0.2 * abs(required))

    return 0.5 if gap <= tolerance else 0.0


def score_value(
    key: str,
    job_value: Any,
    cv_value: Any,
    config: dict[str, Any],
) -> tuple[float | None, str]:
    """
    Compare one job value against one CV value.

    Returns:
        (score, detail)

    score:
        1.0  exact/met
        0.5  near match
        0.0  not met
        None missing or invalid candidate value
    """

    if empty(cv_value):
        return None, "not provided"

    shown = ", ".join(flat_strings(cv_value))[:150]

    ordinal = config["ordinals"].get(key)

    # --------------------------------------------------------
    # Ordered values: degree, experience level, proficiency
    # --------------------------------------------------------

    if ordinal:
        options = ordinal["options"]
        mode = ordinal.get("mode", "closest")

        wanted = option_index(options, job_value)

        candidate_value = (
            cv_value[0]
            if isinstance(cv_value, list)
            else cv_value
        )

        actual = option_index(options, candidate_value)

        if wanted is None or actual is None:
            return None, (
                f"'{shown}' is not a valid option "
                f"for {key}"
            )

        difference = actual - wanted

        if mode == "closest":
            score = (
                1.0 if difference == 0
                else 0.5 if abs(difference) == 1
                else 0.0
            )

        elif mode == "at_least":
            score = (
                1.0 if difference >= 0
                else 0.5 if difference == -1
                else 0.0
            )

        elif mode == "at_most":
            score = (
                1.0 if difference <= 0
                else 0.5 if difference == 1
                else 0.0
            )

        else:
            raise ValueError(
                f"Unsupported ordinal mode '{mode}' for {key}"
            )

        return score, (
            f"{candidate_value} | required: {job_value} ({mode})"
        )

    # --------------------------------------------------------
    # Numeric values
    # --------------------------------------------------------

    if (
        isinstance(job_value, (int, float))
        and not isinstance(job_value, bool)
    ):
        try:
            candidate_number = float(cv_value)

        except (TypeError, ValueError):
            return None, f"'{shown}' is not a number"

        mode = config["numeric_mode"].get(
            key,
            "at_least",
        )

        return numeric_score(
            candidate_number,
            float(job_value),
            mode,
        ), (
            f"{candidate_number:g} | "
            f"required: {mode} {job_value:g}"
        )

    # --------------------------------------------------------
    # Text values
    # --------------------------------------------------------

    alts = alternatives(job_value)

    candidate_texts = [
        norm(item)
        for item in flat_strings(cv_value)
        if norm(item)
    ]

    found = any(
        exact_phrase_hit(alt, candidate_text)
        for alt in alts
        for candidate_text in candidate_texts
    )

    return float(found), (
        f"{shown} | required: {job_value}"
    )


def eval_single(
    key: str,
    label: str,
    spec: Any,
    cv_value: Any,
    config: dict[str, Any],
    lookup_key: str | None = None,
) -> Criterion:
    lookup_key = lookup_key or key

    # --------------------------------------------------------
    # Numeric range
    # --------------------------------------------------------

    if is_range(spec):
        data = lower_keys(spec)

        required = data.get("required", True)
        lo = data.get("min")
        hi = data.get("max")

        if empty(cv_value):
            return Criterion(
                key=key,
                name=label,
                required=required,
                score=None,
                detail="not provided",
            )

        try:
            candidate = float(cv_value)

        except (TypeError, ValueError):
            return Criterion(
                key=key,
                name=label,
                required=required,
                score=None,
                detail=f"'{cv_value}' is not a number",
            )

        if lo is not None and candidate < lo:
            tolerance = max(1, 0.2 * abs(lo))

            score = (
                0.5
                if lo - candidate <= tolerance
                else 0.0
            )

            return Criterion(
                key=key,
                name=label,
                required=required,
                score=score,
                detail=f"{candidate:g} | needs at least {lo}",
            )

        if hi is not None and candidate > hi:
            return Criterion(
                key=key,
                name=label,
                required=required,
                score=1.0,
                detail=f"{candidate:g} | above the {lo}-{hi} range",
                note="Above the requested range.",
            )

        return Criterion(
            key=key,
            name=label,
            required=required,
            score=1.0,
            detail=f"{candidate:g} | range {lo}-{hi}",
        )

    # --------------------------------------------------------
    # Plain value or (value, required) pair
    # --------------------------------------------------------

    value, required = pair(spec)

    score, detail = score_value(
        lookup_key,
        value,
        cv_value,
        config,
    )

    return Criterion(
        key=key,
        name=label,
        required=required,
        score=score,
        detail=detail,
    )


def eval_set(
    key: str,
    items: list[tuple[Any, bool]],
    cv_value: Any,
) -> list[Criterion]:
    """
    Evaluate a list of (name, required) pairs.
    """

    have = {
        norm(item)
        for item in flat_strings(cv_value)
        if norm(item)
    }

    results = []

    for name, required in items:
        if empty(name):
            continue

        names = (
            name
            if isinstance(name, list)
            else [name]
        )

        label = (
            f"{pretty(key)}: "
            f"{' / '.join(map(str, names))}"
        )

        if not have:
            results.append(
                Criterion(
                    key=key,
                    name=label,
                    required=required,
                    score=None,
                    detail=f"No {key} provided",
                )
            )
            continue

        found = any(
            norm(item) in have
            for item in names
            if norm(item)
        )

        results.append(
            Criterion(
                key=key,
                name=label,
                required=required,
                score=float(found),
                detail="found" if found else "not listed",
            )
        )

    return results


def eval_records(
    key: str,
    specs: list[dict[str, Any]],
    cv_value: Any,
    config: dict[str, Any],
) -> list[Criterion]:
    """
    Evaluate records such as education or languages.

    Example:
        Job:
            education = [
                {
                    "degree": ("Bachelor's", True),
                    "field_of_study": (
                        ["Computer Science", "Data Science"],
                        True
                    )
                }
            ]

        CV:
            education = [
                {
                    "degree": "Bachelor's",
                    "field_of_study": "Data Science"
                }
            ]
    """

    results = []

    entries = (
        [cv_value]
        if isinstance(cv_value, dict)
        else cv_value
        if isinstance(cv_value, list)
        else []
    )

    normalized_entries = [
        lower_keys(entry)
        if isinstance(entry, dict)
        else {}
        for entry in entries
    ]

    for spec in specs:
        if not isinstance(spec, dict):
            continue

        items = [
            (key, value)
            for key, value in lower_keys(spec).items()
            if not spec_empty(value)
        ]

        if not items:
            continue

        # The first field identifies the record.
        id_key, id_spec = items[0]
        rest = items[1:]

        id_value, _ = pair(id_spec)

        identifier = (
            ", ".join(map(str, id_value))
            if isinstance(id_value, (list, tuple))
            else str(id_value)
        )

        label = f"{pretty(key)}: {identifier}"

        # No CV entries.
        if not normalized_entries:
            results.append(
                eval_single(
                    key,
                    label,
                    id_spec,
                    None,
                    config,
                    id_key,
                )
            )

            for field, value in rest:
                results.append(
                    eval_single(
                        key,
                        f"{label} - {pretty(field)}",
                        value,
                        None,
                        config,
                        field,
                    )
                )

            continue

        # Score every CV record on the identifier.
        candidates = []

        for entry in normalized_entries:
            identifier_result = eval_single(
                key,
                label,
                id_spec,
                entry.get(id_key),
                config,
                id_key,
            )

            extra_score = 0.0

            for field, value in rest:
                extra = eval_single(
                    key,
                    "",
                    value,
                    entry.get(field),
                    config,
                    field,
                )

                extra_score += (
                    extra.score
                    if extra.score is not None
                    else 0.0
                )

            candidates.append(
                (
                    identifier_result,
                    entry,
                    extra_score,
                )
            )

        # Prefer the best identifier match, then extra-field matches.
        best_identifier_score = max(
            (
                item[0].score
                if item[0].score is not None
                else -1
            )
            for item in candidates
        )

        pool = [
            item
            for item in candidates
            if (
                item[0].score
                if item[0].score is not None
                else -1
            ) == best_identifier_score
        ]

        def candidate_extra_score(
            item: tuple[Criterion, dict[str, Any], float],
        ) -> float:
            return item[2]

        identifier_result, selected, _ = max(
            pool,
            key=candidate_extra_score,
        )

        results.append(identifier_result)

        # Evaluate the remaining fields against the selected record.
        for field, value in rest:
            sublabel = (
                f"{label} - {pretty(field)}"
            )

            if identifier_result.score is None:
                result = eval_single(
                    key,
                    sublabel,
                    value,
                    None,
                    config,
                    field,
                )

            elif identifier_result.score == 0:
                result = Criterion(
                    key=key,
                    name=sublabel,
                    required=pair(value)[1],
                    score=0.0,
                    detail=f"No entry matches '{identifier}'",
                )

            else:
                result = eval_single(
                    key,
                    sublabel,
                    value,
                    selected.get(field),
                    config,
                    field,
                )

            results.append(result)

    return results


def eval_key(
    key: str,
    spec: Any,
    cv: dict[str, Any],
    config: dict[str, Any],
) -> list[Criterion] | None:
    cv_value = cv.get(key)

    # Single value, pair, or range.
    if (
        is_pair(spec)
        or is_range(spec)
        or (
            isinstance(spec, (str, int, float))
            and not isinstance(spec, bool)
        )
    ):
        if spec_empty(spec):
            return []

        return [
            eval_single(
                key,
                pretty(key),
                spec,
                cv_value,
                config,
            )
        ]

    # List of (name, required) pairs.
    if isinstance(spec, list) and spec:
        if all(is_pair(item) for item in spec):
            return eval_set(
                key,
                spec,
                cv_value,
            )

        # List of record specifications.
        if all(isinstance(item, dict) for item in spec):
            return eval_records(
                key,
                spec,
                cv_value,
                config,
            )

    return None


def evaluate(
    job: dict[str, Any],
    cv: dict[str, Any],
    config: dict[str, Any],
) -> tuple[list[Criterion], list[str]]:
    criteria = []
    unsupported = []

    for key, spec in lower_keys(job).items():
        if key in IGNORED_KEYS or key == "skills":
            continue

        result = eval_key(
            key,
            spec,
            lower_keys(cv),
            config,
        )

        if result is None:
            unsupported.append(key)
        else:
            criteria.extend(result)

    return criteria, unsupported
