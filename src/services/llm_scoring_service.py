from typing import Any

from schema.evaluation_schema import Evaluation


# ==========================================
# 4. SCORING
# ==========================================

def calculate_scores(result: Evaluation) -> dict[str, Any]:

    requirements_score = result.requirements_assessment.score
    responsibilities_score = result.responsibilities_assessment.score
    job_description_score = result.job_description_assessment.score

    scores = [
        requirements_score,
        responsibilities_score,
        job_description_score
    ]

    if any(not 0 <= score <= 100 for score in scores):
        raise ValueError("All assessment scores must be between 0 and 100.")

    overall_score = (
        requirements_score * 0.50
        + responsibilities_score * 0.30
        + job_description_score * 0.20
    )

    if overall_score >= 80:
        recommendation = "strong_match"
    elif overall_score >= 60:
        recommendation = "potential_match"
    else:
        recommendation = "weak_match"

    return {
        "overall_score": round(overall_score, 2),
        "recommendation": recommendation,
        "scores": {
            "requirements": round(requirements_score, 2),
            "responsibilities": round(responsibilities_score, 2),
            "job_description": round(job_description_score, 2)
        }
    }
