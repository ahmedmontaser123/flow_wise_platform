from pathlib import Path
from typing import Any

from helpers.ats_config import W_PREFERRED, W_REQUIRED
from helpers.config_loader import load_config
from helpers.cv_text import cv_to_text
from helpers.normalization import normalize_keys, parse_object
from services.scoring_service import (
    calculate_rules_score,
    summarize_combined_group,
    summarize_group,
    summarize_skill_group,
)
from services.skill_matcher import search_skills
from services.structured_matcher import evaluate


# ============================================================
# 10. ATS ENGINE
# ============================================================

class ATS:
    def __init__(
        self,
        config: dict[str, Any] | str | Path | None = None,
    ) -> None:
        self.config = (
            config
            if isinstance(config, dict)
            else load_config(config)
        )

    def match(
        self,
        job: dict[str, Any] | str,
        cv: dict[str, Any] | str,
        cv_text: str | None = None,
    ) -> dict[str, Any]:
        job = normalize_keys(
            parse_object(job, "job")
        )

        cv = normalize_keys(
            parse_object(cv, "cv")
        )

        # 1. Structured field matching.
        criteria, unsupported = evaluate(
            job,
            cv,
            self.config,
        )

        # 2. Build full CV text.
        full_cv_text = (
            cv_text
            if cv_text
            else cv.get("cv_text")
            if cv.get("cv_text")
            else cv_to_text(cv)
        )

        # 3. Skill matching and evidence.
        # Search structured cv["skills"] first, then the original cv_text
        # argument supplied to run_ats(). Do not pass full_cv_text here,
        # because that may have been reconstructed from the JSON CV.
        skill_evidence = search_skills(
            job,
            cv,
            cv_text,
        )

        # 4. Split fields and skills by priority.
        required_criteria = [
            item for item in criteria if item.required
        ]
        preferred_criteria = [
            item for item in criteria if not item.required
        ]
        required_skills = [
            item for item in skill_evidence if item["required"]
        ]
        preferred_skills = [
            item for item in skill_evidence if not item["required"]
        ]

        # 5. Keep the component scores visible, then combine fields + skills.
        field_required = summarize_group(required_criteria)
        field_preferred = summarize_group(preferred_criteria)
        skill_required = summarize_skill_group(required_skills)
        skill_preferred = summarize_skill_group(preferred_skills)

        required = summarize_combined_group(
            required_criteria,
            required_skills,
        )
        preferred = summarize_combined_group(
            preferred_criteria,
            preferred_skills,
        )

        # 6. Final score now includes both field matching and skill matching.
        rules_score = calculate_rules_score(
            required,
            preferred,
        )

        # 7. Missing field criteria.
        missing = [
            item
            for item in criteria
            if item.status != "met"
        ]

        # 8. Skill summary.
        found_skills = [
            item
            for item in skill_evidence
            if item["status"] == "found"
        ]

        missing_skills = [
            item
            for item in skill_evidence
            if item["status"] == "not_found"
        ]

        # 9. Warnings.
        warnings = [
            (
                f"MISSING REQUIRED - {item.name}: "
                f"{item.status.replace('_', ' ')} "
                f"({item.detail})"
            )
            for item in missing
            if item.required
        ]

        # Skills are reported separately from field criteria.
        warnings.extend(
            f"MISSING REQUIRED SKILL - {item['skill']}"
            for item in missing_skills
            if item["required"]
        )

        candidate_name = (
            cv.get("full_name")
            or cv.get("name")
        )

        return {
            "candidate": {
                "full_name": candidate_name,
                "email": cv.get("email"),
            },

            "scores": {
                "final": rules_score,
                "required": required,
                "preferred": preferred,
                "field_required": field_required,
                "field_preferred": field_preferred,
                "skill_required": skill_required,
                "skill_preferred": skill_preferred,
            },

            "criteria": [
                item.as_dict()
                for item in criteria
            ],

            "has": [
                item.as_dict()
                for item in criteria
                if item.status == "met"
            ],

            "missing": [
                item.as_dict()
                for item in missing
            ],

            "skill_evidence": skill_evidence,
            "has_skills": found_skills,
            "missing_skills": missing_skills,

            "skill_summary": {
                "total": len(skill_evidence),
                "found": len(found_skills),
                "not_found": len(missing_skills),
                "required_total": len(required_skills),
                "required_found": sum(
                    item["status"] == "found"
                    for item in required_skills
                ),
                "preferred_total": len(preferred_skills),
                "preferred_found": sum(
                    item["status"] == "found"
                    for item in preferred_skills
                ),
                "required_score": skill_required["score"],
                "preferred_score": skill_preferred["score"],
                "overall_score": (
                    round(100 * len(found_skills) / len(skill_evidence), 1)
                    if skill_evidence else None
                ),
            },

            "warnings": warnings,

            "notes": [
                f"{item.name}: {item.note}"
                for item in criteria
                if item.note
            ],

            "skill_evidence_info": {
                "affects_final_score": True,
                "scoring": (
                    "Found skill = 1.0; not-found skill = 0.0. "
                    "Each skill has the same per-item contribution as a field "
                    "criterion within its required/preferred group."
                ),
                "search_order": [
                    "structured_skills",
                    "original_cv_text",
                ],
            },

            "unsupported_keys": unsupported,

            "diagnostics": {
                "criteria_count": len(criteria),
                "required_criteria_count": len(required_criteria),
                "preferred_criteria_count": len(preferred_criteria),
                "skill_count": len(skill_evidence),
                "cv_text_length": len(full_cv_text or ""),
            },

            "config": {
                "required_weight": W_REQUIRED,
                "preferred_weight": W_PREFERRED,
            },
        }
