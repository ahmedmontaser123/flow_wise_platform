from __future__ import annotations

import logging

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from helpers.hr_errors import conflict, not_found
from helpers.hr_utils import utcnow_naive
from models.db.flow_wise.schema import HRUser, Job
from models.enums import JobStatus
from repositories.job_repository import JobRepository
from repositories.job_title_repository import JobTitleRepository
from schema.hr_common_schema import Page
from schema.job_schema import JobCreateRequest, JobOut, JobUpdateRequest
from services.job_requirement_service import DEFAULT_SCHEMA, JobRequirementService

logger = logging.getLogger(__name__)

_REQUIREMENT_FIELDS = {"schema_definition", "weight"}


def job_out(job: Job, applicants_count: int = 0) -> JobOut:
    """Serialize a Job and its (single) requirement into the API contract."""
    requirement = getattr(job, "requirement", None)
    schema_definition = (
        requirement.schema_definition
        if requirement is not None and requirement.schema_definition
        else DEFAULT_SCHEMA.model_dump(mode="json")
    )
    weight = requirement.weight if requirement is not None else 1.0

    return JobOut(
        id=job.id,
        job_title_id=job.job_title_id,
        title=job.title,
        description=job.description,
        location=job.location,
        employment_type=job.employment_type,
        experience_level=job.experience_level,
        status=job.status,
        created_by=job.created_by,
        created_at=job.created_at,
        updated_at=job.updated_at,
        applicants_count=applicants_count,
        weight=weight,
        schema_definition=schema_definition,
    )


class JobService:
    """Company-scoped job lifecycle and its requirement row."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.jobs = JobRepository(session)
        self.titles = JobTitleRepository(session)
        self.requirements = JobRequirementService(session)

    async def _title_or_404(self, company_id: int, title_id: int):
        title = await self.titles.get(company_id, title_id)
        if title is None:
            raise not_found("Job title")
        return title

    async def get_job_or_404(self, company_id: int, job_id: int) -> Job:
        job = await self.jobs.get(company_id, job_id)
        if job is None:
            raise not_found("Job")
        return job

    async def create(self, user: HRUser, data: JobCreateRequest) -> JobOut:
        title = await self._title_or_404(user.company_id, data.job_title_id)
        now = utcnow_naive()

        job = await self.jobs.add(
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
        await self.requirements.create_initial(job, data.schema_definition, data.weight)
        await self.session.commit()

        job = await self.jobs.get(user.company_id, job.id)
        return job_out(job, 0)

    async def list(
        self,
        company_id: int,
        *,
        status: JobStatus | None = None,
        job_title_id: int | None = None,
        created_by: int | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Page[JobOut]:
        rows, total = await self.jobs.list(
            company_id,
            status=status,
            job_title_id=job_title_id,
            created_by=created_by,
            limit=limit,
            offset=offset,
        )
        return Page[JobOut](
            items=[job_out(job, count) for job, count in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_job(self, company_id: int, job_id: int) -> JobOut:
        job = await self.get_job_or_404(company_id, job_id)
        return job_out(job, await self.jobs.count_applicants(job.id))

    async def update(
        self, user: HRUser, job_id: int, data: JobUpdateRequest
    ) -> JobOut:
        job = await self.get_job_or_404(user.company_id, job_id)

        if job.status == JobStatus.CLOSED:
            raise conflict("A closed job cannot be edited. Open it again first")

        fields_set = data.model_fields_set
        updates = data.model_dump(exclude_unset=True)
        plain_updates = {
            key: value
            for key, value in updates.items()
            if key not in _REQUIREMENT_FIELDS
        }

        for required in (
            "job_title_id",
            "title",
            "description",
            "employment_type",
        ):
            if required in plain_updates and plain_updates[required] is None:
                raise conflict(f"{required} cannot be empty")

        if "job_title_id" in plain_updates:
            await self._title_or_404(user.company_id, plain_updates["job_title_id"])

        for key, value in plain_updates.items():
            setattr(job, key, value)

        job.updated_at = utcnow_naive()

        if fields_set & _REQUIREMENT_FIELDS:
            await self.requirements.update_state(
                job,
                schema_definition=(
                    data.schema_definition
                    if "schema_definition" in fields_set
                    else None
                ),
                weight=data.weight if "weight" in fields_set else None,
            )

        await self.session.commit()

        job = await self.jobs.get(user.company_id, job.id)
        return job_out(job, await self.jobs.count_applicants(job.id))

    async def delete(self, user: HRUser, job_id: int) -> None:
        try:
            job = await self.jobs.get_for_update(user.company_id, job_id)

            if job is None:
                raise not_found("Job")

            if await self.jobs.count_applicants(job.id):
                await self.session.rollback()
                raise conflict(
                    "A job with applications cannot be deleted. "
                    "Close the job instead."
                )

            await self.jobs.delete(job)
            await self.session.commit()

        except HTTPException:
            raise

        except IntegrityError as error:
            await self.session.rollback()
            raise conflict(
                "The job cannot be deleted because it is still referenced."
            ) from error

        except SQLAlchemyError as error:
            await self.session.rollback()
            logger.exception("Could not delete job %s", job_id)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Unable to delete job.",
            ) from error

    async def open(self, user: HRUser, job_id: int) -> JobOut:
        job = await self.get_job_or_404(user.company_id, job_id)

        if job.status == JobStatus.PUBLISHED:
            raise conflict("Job is already open")

        job.status = JobStatus.PUBLISHED
        job.updated_at = utcnow_naive()
        await self.session.commit()

        job = await self.jobs.get(user.company_id, job.id)
        return job_out(job, await self.jobs.count_applicants(job.id))

    async def close(self, user: HRUser, job_id: int) -> JobOut:
        job = await self.get_job_or_404(user.company_id, job_id)

        if job.status != JobStatus.PUBLISHED:
            raise conflict("Only an open (published) job can be closed")

        job.status = JobStatus.CLOSED
        job.updated_at = utcnow_naive()
        await self.session.commit()

        job = await self.jobs.get(user.company_id, job.id)
        return job_out(job, await self.jobs.count_applicants(job.id))

    async def list_public(self, *, limit: int = 100, offset: int = 0) -> list[JobOut]:
        jobs = await self.jobs.list_published(limit=limit, offset=offset)
        return [job_out(job) for job in jobs]

    async def get_public(self, job_id: int) -> JobOut:
        job = await self.jobs.get_published(job_id)
        if job is None:
            raise not_found("Published job")
        return job_out(job, await self.jobs.count_applicants(job.id))
