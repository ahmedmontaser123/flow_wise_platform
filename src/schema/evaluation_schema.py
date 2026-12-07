from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


# ==========================================
# 1. PYDANTIC SCHEMAS
# ==========================================

class Assessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: float = Field(
        description="A general compatibility score from 0 to 100."
    )

    summary: str = Field(
        description="A concise overall assessment of this area."
    )


class SkillReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill: str = Field(
        description="The exact skill name from the ATS missing skills list."
    )

    required: bool = Field(
        description="Whether the skill is required or preferred."
    )

    status: Literal["found", "not_found"] = Field(
        description="Whether sufficient evidence of this skill exists in the CV."
    )

    match_type: Literal["llm"] = Field(
        description="Always llm because this review is performed by the LLM."
    )

    evidence: Optional[str] = Field(
        description="Exact CV evidence supporting the skill. Null if no sufficient evidence exists."
    )

    reasoning: str = Field(
        description="Brief explanation of why the evidence supports or does not support the skill."
    )


class Evaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requirements_assessment: Assessment
    responsibilities_assessment: Assessment
    job_description_assessment: Assessment

    strengths: list[str]
    weaknesses: list[str]
    missing_information: list[str]

    skill_reviews: list[SkillReview] = Field(
        description="LLM review of skills that the keyword-based ATS marked as not_found."
    )
