from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from helpers.hr_utils import utcnow_naive
from models.db.flow_wise.schema import Job, JobRequirement
from repositories.job_requirement_repository import JobRequirementRepository
from schema.job_requirement_schema import JobRequirementSchema


DEFAULT_SCHEMA = JobRequirementSchema()


class JobRequirementService:
    """Rules for a job's single requirement row.

    The database enforces one row per job; the ``len > 1`` guard is kept as a
    defensive error for databases that have not run the unique-index migration.
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.requirements = JobRequirementRepository(session)

    async def _rows(self, job_id: int, *, for_update: bool = False) -> list[JobRequirement]:
        rows = await self.requirements.list_for_job(job_id, for_update=for_update)
        if len(rows) > 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Job {job_id} has multiple JobRequirement records; "
                    "conflict resolution is required."
                ),
            )
        return rows

    async def _lock_job(self, job_id: int) -> None:
        await self.session.execute(
            select(Job.id).where(Job.id == job_id).with_for_update()
        )

    async def create_initial(
        self, job: Job, schema_definition=None, weight: float = 1.0
    ) -> JobRequirement:
        await self._lock_job(job.id)
        if await self._rows(job.id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Job {job.id} already has a JobRequirement record.",
            )

        normalized = schema_definition or DEFAULT_SCHEMA
        if hasattr(normalized, "model_dump"):
            normalized = normalized.model_dump(mode="json")

        requirement = await self.requirements.add(job.id, normalized, weight)
        await self.session.refresh(requirement)
        return requirement

    async def get_state(self, job_id: int) -> tuple[dict, float]:
        rows = await self._rows(job_id)
        if not rows:
            return DEFAULT_SCHEMA.model_dump(mode="json"), 1.0
        requirement = rows[0]
        return (
            requirement.schema_definition
            or DEFAULT_SCHEMA.model_dump(mode="json"),
            requirement.weight,
        )

    async def update_state(
        self,
        job: Job,
        *,
        schema_definition=None,
        weight: float | None = None,
    ) -> JobRequirement | None:
        await self._lock_job(job.id)
        rows = await self._rows(job.id)

        if not rows:
            if schema_definition is None and weight is None:
                return None
            return await self.create_initial(job, schema_definition, weight or 1.0)

        requirement = rows[0]
        if weight is not None:
            requirement.weight = weight
        if hasattr(schema_definition, "model_dump"):
            requirement.schema_definition = schema_definition.model_dump(mode="json")
        elif schema_definition is not None:
            requirement.schema_definition = schema_definition
        requirement.last_edited = utcnow_naive()

        await self.session.flush()
        await self.session.refresh(requirement)
        return requirement
