from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload  
from datetime import datetime, timezone

from models.db.flow_wise.schema import Job, JobRequirement, HRUser
from schema import JobCreateRequest, JobUpdateRequest
from services.job_requirement_service import JobRequirementService, DEFAULT_SCHEMA
from models.enums import JobStatus
from fastapi import HTTPException, status

class JobRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_job(self, job_data: JobCreateRequest) -> Job:
        job_dict = job_data.model_dump(exclude={"schema_definition", "weight"})
        
        db_job = Job(**job_dict)

        now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
        db_job.created_at = now_naive
        db_job.updated_at = now_naive

        try:
            self.session.add(db_job)
            await self.session.flush() 
            db_requirement = await JobRequirementService(self.session).create_initial(
                db_job,
                job_data.schema_definition,
                job_data.weight,
            )

            await self.session.commit()
            await self.session.refresh(db_job)

            setattr(db_job, "schema_definition", db_requirement.schema_definition)
            setattr(db_job, "weight", db_requirement.weight)

            return db_job

        except Exception:
            await self.session.rollback()
            raise

    async def get_job_by_id(self, job_id: int) -> Job | None:
        query = select(Job).options(selectinload(Job.requirements)).where(Job.id == job_id)
        result = await self.session.execute(query)
        job = result.scalar_one_or_none()

        if job and len(job.requirements) > 1:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Job {job.id} has multiple JobRequirement records")
        if job and job.requirements:
            setattr(job, "schema_definition", job.requirements[0].schema_definition)
            setattr(job, "weight", job.requirements[0].weight)
        elif job:
            setattr(job, "schema_definition", DEFAULT_SCHEMA.model_dump(mode="json"))
            setattr(job, "weight", 1.0)
            
        return job

    async def get_all_jobs(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Job]:
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")

        if offset < 0:
            raise ValueError("offset cannot be negative")

        query = (
            select(Job)
            .options(selectinload(Job.requirements)) 
            .order_by(Job.id)
            .limit(limit)
            .offset(offset)
        )

        result = await self.session.execute(query)
        jobs = list(result.scalars().all())

        for job in jobs:
            if len(job.requirements) > 1:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Job {job.id} has multiple JobRequirement records")
            if job.requirements:
                setattr(job, "schema_definition", job.requirements[0].schema_definition)
                setattr(job, "weight", job.requirements[0].weight)
            else:
                setattr(job, "schema_definition", DEFAULT_SCHEMA.model_dump(mode="json"))
                setattr(job, "weight", 1.0)
                
        return jobs

    async def get_active_jobs(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Job]:
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")

        if offset < 0:
            raise ValueError("offset cannot be negative")

        query = (
            select(Job)
            .options(
                selectinload(Job.requirements),
                selectinload(Job.hr_user).selectinload(HRUser.company),
            )
            .where(Job.status == JobStatus.PUBLISHED)
            .order_by(Job.id)
            .limit(limit)
            .offset(offset)
        )

        result = await self.session.execute(query)
        jobs = list(result.scalars().all())
        
        for job in jobs:
            if len(job.requirements) > 1:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Job {job.id} has multiple JobRequirement records")
            if job.requirements:
                setattr(job, "schema_definition", job.requirements[0].schema_definition)
                setattr(job, "weight", job.requirements[0].weight)
            else:
                setattr(job, "schema_definition", DEFAULT_SCHEMA.model_dump(mode="json"))
                setattr(job, "weight", 1.0)
            company = getattr(getattr(job, "hr_user", None), "company", None)
            setattr(job, "company_name", company.company_name if company else None)
                
        return jobs

    async def get_public_job(self, job_id: int) -> Job | None:
        query = (
            select(Job)
            .options(
                selectinload(Job.requirements),
                selectinload(Job.hr_user).selectinload(HRUser.company)
            )
            .where(Job.id == job_id, Job.status == JobStatus.PUBLISHED)
        )
        result = await self.session.execute(query)
        job = result.scalar_one_or_none()
        if job and len(job.requirements) > 1:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Job {job.id} has multiple JobRequirement records")
        if job and job.requirements:
            setattr(job, "schema_definition", job.requirements[0].schema_definition)
            setattr(job, "weight", job.requirements[0].weight)
        elif job:
            setattr(job, "schema_definition", DEFAULT_SCHEMA.model_dump(mode="json"))
            setattr(job, "weight", 1.0)
        if job:
            company = getattr(getattr(job, "hr_user", None), "company", None)
            setattr(job, "company_name", company.company_name if company else None)
        return job

    async def update_job(
        self,
        job: Job,
        job_data: JobUpdateRequest,
    ) -> Job:
        updates = job_data.model_dump(exclude_unset=True)
        updates.pop("schema_definition", None)
        updates.pop("weight", None)

        for key, value in updates.items():
            setattr(job, key, value)

        job.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)

        try:
            fields_set = job_data.model_fields_set
            if "schema_definition" in fields_set or "weight" in fields_set:
                await JobRequirementService(self.session).update_state(
                    job,
                    schema_definition=job_data.schema_definition if "schema_definition" in fields_set else None,
                    weight=job_data.weight if "weight" in fields_set else None,
                )
            await self.session.commit()
            await self.session.refresh(job)
            return job
        except Exception:
            await self.session.rollback()
            raise

    async def delete_job(self, job: Job) -> bool:
        try:
            await self.session.delete(job)
            await self.session.commit()
            return True
        except Exception:
            await self.session.rollback()
            raise


    async def get_job_with_applications(self, job_id: int) -> Job | None:
        query = (
            select(Job)
            .options(
                selectinload(Job.requirements),
                selectinload(Job.applications) 
            )
            .where(Job.id == job_id)
        )
        result = await self.session.execute(query)
        job = result.scalar_one_or_none()
        if job and len(job.requirements) > 1:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Job {job.id} has multiple JobRequirement records")

        if job and job.requirements:
            setattr(job, "schema_definition", job.requirements[0].schema_definition)
            setattr(job, "weight", job.requirements[0].weight)
        elif job:
            setattr(job, "schema_definition", DEFAULT_SCHEMA.model_dump(mode="json"))
            setattr(job, "weight", 1.0)

        return job    
