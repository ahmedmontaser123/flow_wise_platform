import math
from enum import Enum

from fastapi import HTTPException, status

from models.enums import ApplicationStatus


_RECOMMENDATIONS = {
    "strong_match",
    "potential_match",
    "weak_match",
}
_EXPERIENCE_LEVELS = {
    "Entry Level",
    "Mid Level",
    "Senior Level",
    "Director Level",
    "Executive Level",
}


def _optional_text(value: str | Enum | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, Enum):
        value = value.value
    normalized = str(value).strip()
    if not normalized or normalized.casefold() == "all":
        return None
    return normalized


def _optional_score(value: str | float | None, field_name: str) -> float | None:
    normalized = _optional_text(value)
    if normalized is None:
        return None

    try:
        score = float(normalized)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{field_name} must be a number between 0 and 100",
        ) from exc

    if not math.isfinite(score) or not 0 <= score <= 100:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{field_name} must be a number between 0 and 100",
        )
    return score


def normalize_applicant_filters(
    *,
    status_filter: str | ApplicationStatus | None,
    min_score: str | float | None,
    max_score: str | float | None,
    recommendation: str | None,
    experience_level: str | None,
    skills: list[str] | None,
    education_degree: str | None,
    education_field: str | None,
) -> dict:
    normalized_status = _optional_text(status_filter)
    try:
        application_status = (
            ApplicationStatus(normalized_status)
            if normalized_status is not None
            else None
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid application status",
        ) from exc

    min_value = _optional_score(min_score, "min_score")
    max_value = _optional_score(max_score, "max_score")
    if min_value is not None and max_value is not None and min_value > max_value:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="min_score cannot exceed max_score",
        )

    normalized_recommendation = _optional_text(recommendation)
    if (
        normalized_recommendation is not None
        and normalized_recommendation not in _RECOMMENDATIONS
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid applicant recommendation",
        )

    normalized_experience = _optional_text(experience_level)
    if (
        normalized_experience is not None
        and normalized_experience not in _EXPERIENCE_LEVELS
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid experience level",
        )

    normalized_skills = [
        skill
        for value in skills or []
        if (skill := _optional_text(value)) is not None
    ]

    return {
        "status": application_status,
        "min_score": min_value,
        "max_score": max_value,
        "recommendation": normalized_recommendation,
        "experience_level": normalized_experience,
        "skills": normalized_skills or None,
        "education_degree": _optional_text(education_degree),
        "education_field": _optional_text(education_field),
    }
