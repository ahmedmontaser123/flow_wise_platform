
import logging
import math

from sqlalchemy.ext.asyncio import AsyncSession

from helpers.hr_errors import conflict, not_found
from helpers.hr_utils import utcnow
from models.db.flow_wise.schema import HRUser, Job
from models.enums import ApplicationStatus

from repositories.applicant_repository import ApplicantRepository

from schema.applicant_review_schema import (
    ApplicantDetailOut,
    ApplicantSummaryOut,
    ApplicationStatusUpdateRequest,
    CandidateBrief,
)
from schema.candidate_schema import CandidateSnapshot
from schema.hr_common_schema import Page
from schema.job_schema import JobCreateRequest, JobOut, JobUpdateRequest
from schema.job_title_schema import (
    JobTitleCreateRequest,
    JobTitleOut,
    JobTitleUpdateRequest,
)

from services.job_service import JobService
from services.job_title_service import JobTitleService


logger = logging.getLogger(__name__)


# Hiring pipeline, in order. An applicant can move forward (skipping steps is
# allowed) or be rejected at any step. HIRED and REJECTED are final.
PIPELINE: list[ApplicationStatus] = [
    ApplicationStatus.NOT_RECEIVED,
    ApplicationStatus.RECEIVED,
    ApplicationStatus.SCREENED,
    ApplicationStatus.SHORTLISTED,
    ApplicationStatus.INTERVIEW,
    ApplicationStatus.OFFER,
    ApplicationStatus.HIRED,
]

FINAL_STATUSES = {
    ApplicationStatus.HIRED,
    ApplicationStatus.REJECTED,
}


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def _format_education(education):
    if not education:
        return None

    if isinstance(education, str):
        return education

    if isinstance(education, list):
        parts = []

        for item in education:
            if not isinstance(item, dict):
                continue

            details = [
                str(value)
                for value in (
                    item.get("degree"),
                    item.get("field_of_study"),
                    item.get("University"),
                    item.get("graduation_year"),
                )
                if value is not None and str(value).strip()
            ]

            if details:
                parts.append(" - ".join(details))

        return "; ".join(parts) or None

    return None


def _format_portfolio(portfolio):
    if not portfolio:
        return None

    if isinstance(portfolio, str):
        return portfolio

    if isinstance(portfolio, list):
        return ", ".join(
            str(item) for item in portfolio if item
        )

    return str(portfolio)


def _build_candidate_brief(candidate, application):
    # Prefer the existing Candidate database record when available.
    if candidate is not None:
        return CandidateBrief.model_validate(candidate)

    snapshot = application.candidate_snapshot
    if not isinstance(snapshot, dict):
        snapshot = {}

    return CandidateBrief(
        id=None,
        full_name=(
            snapshot.get("full_name")
            or application.full_name_snapshot
            or ""
        ),
        email=(
            snapshot.get("email")
            or application.email_snapshot
            or ""
        ),
        phone=snapshot.get("phone") or application.phone_snapshot,
        education=_format_education(snapshot.get("education")),
        portfolio=_format_portfolio(snapshot.get("portfolio")),
    )


def _score_breakdown_evaluation(app: object) -> dict:
    if not isinstance(getattr(app, "score_breakdown", None), dict):
        return {}

    llm = app.score_breakdown.get("llm")

    if not isinstance(llm, dict):
        return {}

    evaluation = llm.get("evaluation")

    return evaluation if isinstance(evaluation, dict) else {}


def _persisted_recommendation(app: object) -> str | None:
    breakdown = getattr(app, "score_breakdown", None)

    if not isinstance(breakdown, dict):
        return None

    llm = breakdown.get("llm")

    if not isinstance(llm, dict):
        return None

    recommendation = llm.get("recommendation")

    return recommendation if recommendation in {
        "strong_match",
        "potential_match",
        "weak_match",
    } else None


def _assessment_summary(evaluation: dict, key: str) -> str | None:
    assessment = evaluation.get(key)

    if not isinstance(assessment, dict):
        return None

    summary = assessment.get("summary")

    return (
        summary.strip()
        if isinstance(summary, str) and summary.strip()
        else None
    )


def _string_list(evaluation: dict, key: str) -> list[str]:
    values = evaluation.get(key)

    if not isinstance(values, list):
        return []

    return [
        value
        for value in values
        if isinstance(value, str) and value.strip()
    ]


def allowed_next_statuses(
    current: ApplicationStatus,
) -> list[ApplicationStatus]:
    if current in FINAL_STATUSES:
        return []

    later = PIPELINE[PIPELINE.index(current) + 1:]

    return later + [ApplicationStatus.REJECTED]


# ==========================================
# HR REVIEW READER
# ==========================================

class HRReviewReader:
    """
    Read-only views of jobs and applicants.

    Used by HR Members, and by the HR Admin for oversight
    (Admin can look, not act).
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.jobs = JobService(session)
        self.applicants = ApplicantRepository(session)

    async def list_jobs(
        self,
        company_id: int,
        **filters,
    ) -> Page[JobOut]:
        return await self.jobs.list(company_id, **filters)

    async def get_job_or_404(
        self,
        company_id: int,
        job_id: int,
    ) -> Job:
        return await self.jobs.get_job_or_404(company_id, job_id)

    async def get_job(
        self,
        company_id: int,
        job_id: int,
    ) -> JobOut:
        return await self.jobs.get_job(company_id, job_id)

    async def list_applicants(
        self,
        company_id: int,
        job_id: int,
        *,
        status: ApplicationStatus | None,
        min_score: float | None = None,
        max_score: float | None = None,
        recommendation: str | None = None,
        experience_level: str | None = None,
        skills: list[str] | None = None,
        education_degree: str | None = None,
        education_field: str | None = None,
        sort: str = "ats_desc",
        limit: int,
        offset: int,
    ) -> Page[ApplicantSummaryOut]:

        await self.get_job_or_404(company_id, job_id)

        rows, total = await self.applicants.list_for_job(
            job_id,
            status=status,
            min_score=min_score,
            max_score=max_score,
            recommendation=recommendation,
            experience_level=experience_level,
            skills=skills,
            education_degree=education_degree,
            education_field=education_field,
            sort=sort,
            limit=limit,
            offset=offset,
        )

        items = [
            ApplicantSummaryOut(
                application_id=app.id,
                job_id=app.job_id,
                status=app.status,
                applied_at=app.created_at,
                updated_at=app.updated_at,
                cv_file_id=app.cv_file_id,
                candidate=_build_candidate_brief(candidate, app),
                ats_score=app.ats_score,
                ats_recommendation=_persisted_recommendation(app),
            )
            for app, candidate in rows
        ]

        return Page[ApplicantSummaryOut](
            items=items,
            total=total,
            limit=limit,
            offset=offset,
        )

    async def applicant_filter_options(
        self,
        company_id: int,
        job_id: int,
    ) -> dict:
        await self.get_job_or_404(company_id, job_id)

        return await self.applicants.filter_options(job_id)

    async def get_applicant(
        self,
        company_id: int,
        application_id: int,
    ) -> ApplicantDetailOut:

        app = await self.applicants.get(
            company_id,
            application_id,
        )

        if app is None:
            raise not_found("Applicant")

        # A form-submitted application may not have a linked CV file.
        cv_file = app.cv_file
        parsed = cv_file.parsed if cv_file else None

        snapshot = (
            CandidateSnapshot.model_validate(app.candidate_snapshot)
            if app.candidate_snapshot is not None
            else None
        )

        evaluation = _score_breakdown_evaluation(app)

        # Existing ATS evaluation logic - unchanged.
        score_is_valid = (
            isinstance(app.ats_score, (int, float))
            and not isinstance(app.ats_score, bool)
            and math.isfinite(float(app.ats_score))
            and 0 <= float(app.ats_score) <= 100
        )

        recommendation = _persisted_recommendation(app)

        core_evaluation_exists = (
            isinstance(evaluation, dict)
            and bool(
                set(evaluation).intersection({
                    "requirements_assessment",
                    "responsibilities_assessment",
                    "job_description_assessment",
                    "strengths",
                    "weaknesses",
                })
            )
        )

        if app.ats_score is None:
            ats_evaluation_status = "pending"

        elif (
            score_is_valid
            and recommendation is not None
            and core_evaluation_exists
        ):
            ats_evaluation_status = "completed"

        else:
            ats_evaluation_status = "unavailable"

        # Prefer the linked Candidate record.
        # Fall back to the submitted snapshot if no Candidate exists.
        candidate = (
            CandidateBrief.model_validate(cv_file.candidate)
            if cv_file and cv_file.candidate
            else _build_candidate_brief(None, app)
        )

        return ApplicantDetailOut(
            application_id=app.id,
            job_id=app.job_id,
            job_title=app.job.title,
            status=app.status,
            applied_at=app.created_at,
            updated_at=app.updated_at,
            cv_file_id=app.cv_file_id,
            cv_file_path=cv_file.file_path if cv_file else None,
            cv_parsing_status=parsed.status if parsed else None,
            cv_parsed_data=parsed.parsed_data if parsed else None,
            candidate=candidate,
            allowed_next_statuses=allowed_next_statuses(app.status),
            snapshot_status=(
                "available"
                if snapshot is not None
                else "legacy_missing"
            ),
            candidate_snapshot=snapshot,
            ats_score=app.ats_score,
            ats_recommendation=recommendation,
            ats_evaluation_status=ats_evaluation_status,
            llm_recommendation=recommendation,
            requirements_assessment_summary=_assessment_summary(
                evaluation,
                "requirements_assessment",
            ),
            responsibilities_assessment_summary=_assessment_summary(
                evaluation,
                "responsibilities_assessment",
            ),
            job_description_assessment_summary=_assessment_summary(
                evaluation,
                "job_description_assessment",
            ),
            llm_strengths=_string_list(evaluation, "strengths"),
            llm_weaknesses=_string_list(evaluation, "weaknesses"),
            submitted_full_name=(
                snapshot.full_name
                if snapshot
                else app.full_name_snapshot
            ),
            submitted_email=(
                snapshot.email
                if snapshot
                else app.email_snapshot
            ),
            submitted_phone=(
                snapshot.phone
                if snapshot
                else app.phone_snapshot
            ),
            submitted_education=app.education_snapshot,
            submitted_portfolio=app.portfolio_snapshot,
        )


# ==========================================
# HR MEMBER CONTROLLER
# ==========================================

class HRMemberController(HRReviewReader):
    """Operational actions: job titles, jobs and applicant review."""

    def __init__(self, session: AsyncSession):
        super().__init__(session)
        self.titles = JobTitleService(session)

    # ---------------- job titles ----------------

    async def create_job_title(
        self,
        user: HRUser,
        data: JobTitleCreateRequest,
    ) -> JobTitleOut:
        return await self.titles.create(user, data)

    async def list_job_titles(
        self,
        user: HRUser,
        *,
        search: str | None,
        limit: int,
        offset: int,
    ) -> Page[JobTitleOut]:
        return await self.titles.list(
            user, search=search, limit=limit, offset=offset
        )

    async def get_job_title(
        self,
        user: HRUser,
        title_id: int,
    ) -> JobTitleOut:
        return await self.titles.get(user, title_id)

    async def update_job_title(
        self,
        user: HRUser,
        title_id: int,
        data: JobTitleUpdateRequest,
    ) -> JobTitleOut:
        return await self.titles.update(user, title_id, data)

    async def delete_job_title(
        self,
        user: HRUser,
        title_id: int,
    ) -> None:
        await self.titles.delete(user, title_id)

    # ---------------- jobs ----------------

    async def create_job(
        self,
        user: HRUser,
        data: JobCreateRequest,
    ) -> JobOut:
        return await self.jobs.create(user, data)

    async def update_job(
        self,
        user: HRUser,
        job_id: int,
        data: JobUpdateRequest,
    ) -> JobOut:
        return await self.jobs.update(user, job_id, data)

    async def delete_job(
        self,
        user: HRUser,
        job_id: int,
    ) -> None:
        await self.jobs.delete(user, job_id)

    async def open_job(
        self,
        user: HRUser,
        job_id: int,
    ) -> JobOut:
        return await self.jobs.open(user, job_id)

    async def close_job(
        self,
        user: HRUser,
        job_id: int,
    ) -> JobOut:
        return await self.jobs.close(user, job_id)

    # ---------------- applicant review ----------------

    async def update_applicant_status(
        self,
        user: HRUser,
        application_id: int,
        data: ApplicationStatusUpdateRequest,
    ) -> ApplicantDetailOut:

        app = await self.applicants.get(
            user.company_id,
            application_id,
        )

        if app is None:
            raise not_found("Applicant")

        allowed = allowed_next_statuses(app.status)

        if data.status not in allowed:
            names = (
                ", ".join(s.value for s in allowed)
                or "none (final status)"
            )

            raise conflict(
                f"Cannot move applicant from '{app.status.value}' to "
                f"'{data.status.value}'. Allowed: {names}"
            )

        app.status = data.status
        app.updated_at = utcnow()

        await self.session.commit()

        return await self.get_applicant(
            user.company_id,
            application_id,
        )
