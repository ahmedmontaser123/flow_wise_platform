from typing import Any

from helpers.ats_config import W_PREFERRED, W_REQUIRED
from schema.criterion_schema import Criterion


# ============================================================
# 8. SCORE AGGREGATION
# ============================================================

def summarize_group(criteria: list[Criterion]) -> dict[str, Any]:
    if not criteria:
        return {
            "met": 0,
            "total": 0,
            "score": None,
            "near_miss": 0,
            "not_met": 0,
            "not_provided": 0,
        }

    # Missing information counts as zero in the score.
    total_score = sum(
        criterion.score
        if criterion.score is not None
        else 0.0
        for criterion in criteria
    )

    score = 100 * total_score / len(criteria)

    return {
        "met": sum(
            criterion.status == "met"
            for criterion in criteria
        ),
        "total": len(criteria),
        "score": round(score, 1),
        "near_miss": sum(
            criterion.status == "near_miss"
            for criterion in criteria
        ),
        "not_met": sum(
            criterion.status == "not_met"
            for criterion in criteria
        ),
        "not_provided": sum(
            criterion.status == "not_provided"
            for criterion in criteria
        ),
    }


def summarize_skill_group(skills: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize found/not-found skills as a percentage."""
    if not skills:
        return {
            "found": 0,
            "not_found": 0,
            "total": 0,
            "score": None,
        }

    found = sum(skill["status"] == "found" for skill in skills)
    total = len(skills)
    return {
        "found": found,
        "not_found": total - found,
        "total": total,
        "score": round(100 * found / total, 1),
    }


def summarize_combined_group(
    criteria: list[Criterion],
    skills: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Combine structured field criteria and skill matches for one priority group.

    Each field criterion and each skill contributes one equally weighted item.
    Near-miss field criteria contribute their existing partial score.
    A found skill contributes 1.0; a not-found skill contributes 0.0.
    """
    criterion_scores = [
        criterion.score if criterion.score is not None else 0.0
        for criterion in criteria
    ]
    skill_scores = [
        1.0 if skill["status"] == "found" else 0.0
        for skill in skills
    ]
    all_scores = criterion_scores + skill_scores

    if not all_scores:
        return {
            "met": 0,
            "total": 0,
            "score": None,
            "near_miss": 0,
            "not_met": 0,
            "not_provided": 0,
        }

    return {
        "met": (
            sum(criterion.status == "met" for criterion in criteria)
            + sum(skill["status"] == "found" for skill in skills)
        ),
        "total": len(all_scores),
        "score": round(100 * sum(all_scores) / len(all_scores), 1),
        "near_miss": sum(
            criterion.status == "near_miss"
            for criterion in criteria
        ),
        "not_met": (
            sum(criterion.status == "not_met" for criterion in criteria)
            + sum(skill["status"] == "not_found" for skill in skills)
        ),
        "not_provided": sum(
            criterion.status == "not_provided"
            for criterion in criteria
        ),
    }


def calculate_rules_score(
    required: dict[str, Any],
    preferred: dict[str, Any],
) -> float:
    """
    Required group has 3x the weight of preferred group.

    Empty groups are excluded.
    """

    weighted = []

    if required["score"] is not None:
        weighted.append(
            (W_REQUIRED, required["score"])
        )

    if preferred["score"] is not None:
        weighted.append(
            (W_PREFERRED, preferred["score"])
        )

    if not weighted:
        return 0.0

    score = (
        sum(weight * value for weight, value in weighted)
        / sum(weight for weight, _ in weighted)
    )

    return round(score, 1)
