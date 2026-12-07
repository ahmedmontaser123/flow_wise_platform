"""
Rule-based ATS matcher.

Flow:
    run_ats()
        -> ATS.match()
            -> evaluate()       # Structured field-by-field matching
            -> search_skills()  # Structured skills, then original CV text
            -> calculate combined field + skill scores

Python 3.10+
"""

from typing import Any

from helpers.normalization import normalize_keys, parse_object
from services.ats_engine import ATS


# ============================================================
# 11. PUBLIC FUNCTION
# ============================================================

def run_ats(
    job_data: dict[str, Any] | str,
    cv_data_list: dict[str, Any] | str | list[dict[str, Any] | str],
    config_path: str | None = None,
    cv_text: str | list[str | None] | None = None,
) -> dict[str, Any] | list[dict[str, Any]]:
    """
    Match one job against one CV or multiple CVs.

    Supported:
        run_ats(job_dict, cv_dict)
        run_ats(job_dict, [cv1, cv2])
        run_ats(job_json_string, cv_json_string)

    cv_text:
        - One raw CV text string shared by all candidates.
        - A list containing one raw CV text string per candidate.
        - None: skill search has no text source and returns no skill matches.
          The structured CV JSON is never used for skill searching.
    """

    job_data = normalize_keys(
        parse_object(job_data, "job_data")
    )

    # A single CV can be passed directly.
    if isinstance(cv_data_list, (dict, str)):
        cv_data_list = [cv_data_list]

    if not isinstance(cv_data_list, list):
        raise TypeError(
            "cv_data_list must be a CV dictionary, "
            "JSON object string, or a list of CVs."
        )

    if not cv_data_list:
        raise ValueError(
            "cv_data_list cannot be empty."
        )

    normalized_cvs = [
        normalize_keys(
            parse_object(
                cv,
                f"cv_data_list[{index}]",
            )
        )
        for index, cv in enumerate(cv_data_list)
    ]

    # Handle CV text input.
    if isinstance(cv_text, str) or cv_text is None:
        cv_texts = [
            cv_text
        ] * len(normalized_cvs)

    elif isinstance(cv_text, list):
        cv_texts = cv_text

    else:
        raise TypeError(
            "cv_text must be a string, a list of strings, or None."
        )

    if len(cv_texts) != len(normalized_cvs):
        raise ValueError(
            "cv_text must contain one text per candidate CV."
        )

    for index, text in enumerate(cv_texts):
        if text is not None and not isinstance(text, str):
            raise TypeError(
                f"cv_text[{index}] must be a string or None."
            )

    ats = ATS(config=config_path)

    results = [
        ats.match(
            job=job_data,
            cv=cv,
            cv_text=text,
        )
        for cv, text in zip(normalized_cvs, cv_texts)
    ]

    return (
        results[0]
        if len(results) == 1
        else results
    )
