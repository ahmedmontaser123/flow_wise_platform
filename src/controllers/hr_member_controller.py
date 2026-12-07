
import logging
import math

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from models.db.flow_wise.schema import HRUser, Job
from models.db.flow_wise.schema.job_title import JobTitle
from models.enums import ApplicationStatus, JobStatus

from helpers.hr_errors import conflict, not_found
from helpers.hr_utils import utcnow, utcnow_naive

from repositories.applicant_repository import ApplicantRepository
from repositories.job_title_repository import JobTitleRepository
from repositories.posting_repository import PostingRepository

from schema.applicant_review_schema import (
    ApplicantDetailOut,
    ApplicantSummaryOut,
    ApplicationStatusUpdateRequest,
    CandidateBrief,
)
from schema.candidate_schema import CandidateSnapshot
from schema.job_title_schema import (
    JobTitleCreateRequest,
    JobTitleOut,
    JobTitleUpdateRequest,
)
from schema.hr_common_schema import Page
from schema.posting_schema import (
    PostingCreateRequest,
    PostingOut,
    PostingUpdateRequest,
)

from services.job_requirement_service import JobRequirementService, DEFAULT_SCHEMA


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


def _posting_out(job: Job, applicants_count: int) -> PostingOut:
    requirements = getattr(job, "requirements", None) or []

    if len(requirements) > 1:
        raise conflict(
            f"Job {job.id} has multiple JobRequirement records"
        )

    if requirements:
        schema_definition = (
            requirements[0].schema_definition
            or DEFAULT_SCHEMA.model_dump(mode="json")
        )
        weight = requirements[0].weight
    else:
        schema_definition = DEFAULT_SCHEMA.model_dump(mode="json")
        weight = 1.0

    return PostingOut.model_validate(job).model_copy(
        update={
            "applicants_count": applicants_count,
            "schema_definition": schema_definition,
            "weight": weight,
        }
    )


# ==========================================
# HR REVIEW READER
# ==========================================

class HRReviewReader:
    """
    Read-only views of postings and applicants.

    Used by HR Members, and by the HR Admin for oversight
    (Admin can look, not act).
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.postings = PostingRepository(session)
        self.applicants = ApplicantRepository(session)

    async def list_postings(
        self,
        company_id: int,
        **filters,
    ) -> Page[PostingOut]:
        limit = filters.pop("limit")
        offset = filters.pop("offset")

        rows, total = await self.postings.list(
            company_id,
            limit=limit,
            offset=offset,
            **filters,
        )

        return Page[PostingOut](
            items=[
                _posting_out(job, n)
                for job, n in rows
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_posting_or_404(
        self,
        company_id: int,
        job_id: int,
    ) -> Job:
        job = await self.postings.get(company_id, job_id)

        if job is None:
            raise not_found("Posting")

        return job

    async def get_posting(
        self,
        company_id: int,
        job_id: int,
    ) -> PostingOut:
        job = await self.get_posting_or_404(company_id, job_id)

        return _posting_out(
            job,
            await self.postings.count_applicants(job.id),
        )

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

        await self.get_posting_or_404(company_id, job_id)

        rows, total = await self.applicants.list_for_posting(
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
        await self.get_posting_or_404(company_id, job_id)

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
    """Operational actions: job titles, postings and applicant review."""

    def __init__(self, session: AsyncSession):
        super().__init__(session)
        self.titles = JobTitleRepository(session)

    # ---------------- job titles ----------------

    async def _title_or_404(
        self,
        company_id: int,
        title_id: int,
    ) -> JobTitle:
        title = await self.titles.get(company_id, title_id)

        if title is None:
            raise not_found("Job title")

        return title

    async def create_job_title(
        self,
        user: HRUser,
        data: JobTitleCreateRequest,
    ) -> JobTitleOut:

        if await self.titles.name_taken(
            user.company_id,
            data.name,
        ):
            raise conflict(
                "A job title with this name already exists"
            )

        try:
            title = await self.titles.add(
                JobTitle(
                    company_id=user.company_id,
                    name=data.name,
                    department=data.department,
                    description=data.description,
                    created_by=user.id,
                )
            )

            await self.session.commit()

        except IntegrityError:
            await self.session.rollback()
            raise conflict(
                "A job title with this name already exists"
            )

        await self.session.refresh(title)

        return JobTitleOut.model_validate(title)

    async def list_job_titles(
        self,
        user: HRUser,
        *,
        search: str | None,
        limit: int,
        offset: int,
    ) -> Page[JobTitleOut]:

        items, total = await self.titles.list(
            user.company_id,
            search=search,
            limit=limit,
            offset=offset,
        )

        return Page[JobTitleOut](
            items=[
                JobTitleOut.model_validate(t)
                for t in items
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_job_title(
        self,
        user: HRUser,
        title_id: int,
    ) -> JobTitleOut:
        return JobTitleOut.model_validate(
            await self._title_or_404(
                user.company_id,
                title_id,
            )
        )

    async def update_job_title(
        self,
        user: HRUser,
        title_id: int,
        data: JobTitleUpdateRequest,
    ) -> JobTitleOut:

        title = await self._title_or_404(
            user.company_id,
            title_id,
        )

        updates = data.model_dump(exclude_unset=True)

        if "name" in updates:
            if updates["name"] is None:
                raise conflict("Name cannot be empty")

            if await self.titles.name_taken(
                user.company_id,
                updates["name"],
                exclude_id=title.id,
            ):
                raise conflict(
                    "A job title with this name already exists"
                )

        for key, value in updates.items():
            setattr(title, key, value)

        try:
            await self.session.commit()

        except IntegrityError:
            await self.session.rollback()
            raise conflict(
                "A job title with this name already exists"
            )

        await self.session.refresh(title)

        return JobTitleOut.model_validate(title)

    async def delete_job_title(
        self,
        user: HRUser,
        title_id: int,
    ) -> None:

        title = await self._title_or_404(
            user.company_id,
            title_id,
        )

        if await self.titles.count_postings(title.id) > 0:
            raise conflict(
                "This job title is used by postings and cannot be deleted"
            )

        await self.titles.delete(title)
        await self.session.commit()

    # ---------------- postings ----------------

    async def create_posting(
        self,
        user: HRUser,
        data: PostingCreateRequest,
    ) -> PostingOut:

        title = await self._title_or_404(
            user.company_id,
            data.job_title_id,
        )

        now = utcnow_naive()

        job = await self.postings.add(
            Job(
                job_title_id=title.id,
                title=data.title or title.name,
                description=data.description,
                location=data.location,
                employment_type=data.employment_type,
                experience_level=data.experience_level,
                status=JobStatus.DRAFT,
                created_by=user.id,
                created_at=now,
                updated_at=now,
            )
        )

        service = JobRequirementService(self.session)

        await service.create_initial(
            job,
            data.schema_definition,
            data.weight,
        )

        await self.session.commit()

        job = await self.session.scalar(
            select(Job)
            .options(selectinload(Job.requirements))
            .where(Job.id == job.id)
        )

        return _posting_out(job, 0)

    async def update_posting(
        self,
        user: HRUser,
        job_id: int,
        data: PostingUpdateRequest,
    ) -> PostingOut:

        job = await self.get_posting_or_404(
            user.company_id,
            job_id,
        )

        if job.status == JobStatus.CLOSED:
            raise conflict(
                "A closed posting cannot be edited. Open it again first"
            )

        updates = data.model_dump(exclude_unset=True)

        updates.pop("schema_definition", None)
        updates.pop("weight", None)

        for required in (
            "job_title_id",
            "title",
            "description",
            "employment_type",
        ):
            if required in updates and updates[required] is None:
                raise conflict(f"{required} cannot be empty")

        if "job_title_id" in updates:
            await self._title_or_404(
                user.company_id,
                updates["job_title_id"],
            )

        for key, value in updates.items():
            setattr(job, key, value)

        job.updated_at = utcnow_naive()

        schema_supplied = "schema_definition" in updates
        weight_supplied = "weight" in updates

        if schema_supplied or weight_supplied:
            service = JobRequirementService(self.session)

            requirement = await service.update_state(
                job,
                schema_definition=(
                    data.schema_definition
                    if schema_supplied
                    else None
                ),
                weight=data.weight if weight_supplied else None,
            )

            if requirement is not None:
                job.requirements = [requirement]

        await self.session.commit()

        return _posting_out(
            job,
            await self.postings.count_applicants(job.id),
        )

    async def delete_posting(
        self,
        user: HRUser,
        job_id: int,
    ) -> None:

        try:
            job = await self.postings.get_for_update(
                user.company_id,
                job_id,
            )

            if job is None:
                raise not_found("Posting")

            if await self.postings.count_applicants(job.id):
                await self.session.rollback()

                raise conflict(
                    "A posting with applications cannot be deleted. "
                    "Close the posting instead."
                )

            await self.postings.delete(job)
            await self.session.commit()

        except HTTPException:
            raise

        except IntegrityError as error:
            await self.session.rollback()

            raise conflict(
                "The posting cannot be deleted because it is still referenced."
            ) from error

        except SQLAlchemyError as error:
            await self.session.rollback()

            logger.exception(
                "Could not delete posting %s",
                job_id,
            )

            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Unable to delete posting.",
            ) from error

    async def open_posting(
        self,
        user: HRUser,
        job_id: int,
    ) -> PostingOut:

        job = await self.get_posting_or_404(
            user.company_id,
            job_id,
        )

        if job.status == JobStatus.PUBLISHED:
            raise conflict("Posting is already open")

        job.status = JobStatus.PUBLISHED
        job.updated_at = utcnow_naive()

        await self.session.commit()

        return _posting_out(
            job,
            await self.postings.count_applicants(job.id),
        )

    async def close_posting(
        self,
        user: HRUser,
        job_id: int,
    ) -> PostingOut:

        job = await self.get_posting_or_404(
            user.company_id,
            job_id,
        )

        if job.status != JobStatus.PUBLISHED:
            raise conflict(
                "Only an open (published) posting can be closed"
            )

        job.status = JobStatus.CLOSED
        job.updated_at = utcnow_naive()

        await self.session.commit()

        return _posting_out(
            job,
            await self.postings.count_applicants(job.id),
        )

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
