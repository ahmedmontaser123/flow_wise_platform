"""Data access for ``job_requirements``.

This repository only reads and writes rows. Rules such as "a job has exactly
one requirement", default schemas and conflict handling live in
``services.job_requirement_service``.
"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.db.flow_wise.schema import JobRequirement


class JobRequirementRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_for_job(
        self, job_id: int, *, for_update: bool = False
    ) -> list[JobRequirement]:
        query = select(JobRequirement).where(JobRequirement.job_id == job_id)
        if for_update:
            query = query.with_for_update()
        return list((await self.session.execute(query)).scalars().all())

    async def add(
        self,
        job_id: int,
        schema_definition: dict,
        weight: float,
    ) -> JobRequirement:
        requirement = JobRequirement(
            job_id=job_id,
            schema_definition=schema_definition,
            weight=weight,
        )
        self.session.add(requirement)
        await self.session.flush()
        return requirement

    async def delete(self, requirement: JobRequirement) -> None:
        await self.session.delete(requirement)
        await self.session.flush()
