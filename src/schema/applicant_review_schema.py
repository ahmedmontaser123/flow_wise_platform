from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from models.enums import ApplicationStatus, ParsingStatus
from schema.candidate_schema import CandidateSnapshot


class CandidateBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    full_name: str
    email: str
    phone: str | None = None
    education: str | None = None
    portfolio: str | None = None


class ApplicantSummaryOut(BaseModel):
    """One row in a posting's applicant list."""

    application_id: int
    job_id: int
    status: ApplicationStatus
    applied_at: datetime
    updated_at: datetime
    candidate: CandidateBrief
    cv_file_id: int
    ats_score: float | None = None
    ats_recommendation: str | None = None


class ApplicantDetailOut(ApplicantSummaryOut):
    job_title: str
    cv_file_path: str
    cv_parsing_status: ParsingStatus | None = None
    cv_parsed_data: Any | None = None
    allowed_next_statuses: list[ApplicationStatus]
    snapshot_status: str
    candidate_snapshot: CandidateSnapshot | None = None
    ats_score: float | None = None
    ats_evaluation_status: Literal["completed", "pending", "unavailable"] = "pending"
    llm_recommendation: str | None = None
    requirements_assessment_summary: str | None = None
    responsibilities_assessment_summary: str | None = None
    job_description_assessment_summary: str | None = None
    llm_strengths: list[str] = Field(default_factory=list)
    llm_weaknesses: list[str] = Field(default_factory=list)
    submitted_full_name: str | None = None
    submitted_email: str | None = None
    submitted_phone: str | None = None
    submitted_education: str | None = None
    submitted_portfolio: str | None = None


class ApplicationStatusUpdateRequest(BaseModel):
    status: ApplicationStatus
