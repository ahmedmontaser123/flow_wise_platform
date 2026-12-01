from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.db.flow_wise.schema import Job, JobRequirement
from models.enums import JobStatus
from schema.posting_schema import JobRequirementSchema


DEFAULT_SCHEMA = JobRequirementSchema()


class JobRequirementService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_initial(self, job: Job, schema_definition=None, weight=1.0) -> JobRequirement:
        await self.session.execute(select(Job).where(Job.id == job.id).with_for_update())
        rows = (await self.session.execute(
            select(JobRequirement).where(JobRequirement.job_id == job.id)
        )).scalars().all()
        if len(rows) > 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Job {job.id} has multiple JobRequirement records; conflict resolution is required.",
            )
        if rows:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Job {job.id} already has a JobRequirement record.",
            )

        normalized = schema_definition or DEFAULT_SCHEMA
        if hasattr(normalized, "model_dump"):
            normalized = normalized.model_dump(mode="json")
        requirement = JobRequirement(
            job_id=job.id,
            schema_definition=normalized,
            weight=weight,
        )
        self.session.add(requirement)
        await self.session.flush()
        await self.session.refresh(requirement)
        return requirement

    async def get_state(self, job_id: int) -> tuple[dict, float]:
        rows = (await self.session.execute(
            select(JobRequirement).where(JobRequirement.job_id == job_id)
        )).scalars().all()
        if not rows:
            return DEFAULT_SCHEMA.model_dump(mode="json"), 1.0
        if len(rows) > 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Job {job_id} has multiple JobRequirement records; conflict resolution is required.",
            )
        return rows[0].schema_definition or DEFAULT_SCHEMA.model_dump(mode="json"), rows[0].weight

    async def update_state(
        self,
        job: Job,
        *,
        schema_definition=None,
        weight=None,
    ) -> JobRequirement:
        await self.session.execute(select(Job).where(Job.id == job.id).with_for_update())
        rows = (await self.session.execute(
            select(JobRequirement).where(JobRequirement.job_id == job.id)
        )).scalars().all()
        if len(rows) > 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Job {job.id} has multiple JobRequirement records; conflict resolution is required.",
            )
        if not rows:
            if schema_definition is None and weight is None:
                return None
            new_schema = DEFAULT_SCHEMA.model_dump(mode="json")
            if hasattr(schema_definition, "model_dump"):
                new_schema = schema_definition.model_dump(mode="json")
            return await self.create_initial(job, new_schema, weight or 1.0)

        requirement = rows[0]
        if weight is not None:
            requirement.weight = weight
        if hasattr(schema_definition, "model_dump"):
            requirement.schema_definition = schema_definition.model_dump(mode="json")
        elif schema_definition is not None:
            requirement.schema_definition = schema_definition
        await self.session.flush()
        await self.session.refresh(requirement)
        return requirement
