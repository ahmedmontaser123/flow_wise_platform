"""Application submission use-case.

The public candidate submission lives here rather than in the router so the
HTTP layer only handles request parsing, background tasks and the response
shape.
"""
import os
from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from helpers import get_settings
from helpers.cv_storage import InvalidFileReference, hash_file, safe_file_id
from models.db.flow_wise.schema import Job
from models.enums import ApplicationStatus
from models.enums.job_status_enum import JobStatus
from repositories.application_repository import ApplicationRepository
from repositories.candidate_repository import CandidateRepository
from repositories.cv_file_repository import CvFileRepository
from schema.candidate_schema import CandidateSnapshot

from .project_controller import ProjectController


@dataclass(frozen=True)
class ApplicationSubmission:
    application_id: int
    candidate_id: int
    cv_file_id: int


class ApplicationController:

    def __init__(self, session: AsyncSession):
        self.session = session
        self.candidates = CandidateRepository(session)
        self.cv_files = CvFileRepository(session)
        self.applications = ApplicationRepository(session)

    async def submit(
        self,
        job_id: int,
        snapshot: CandidateSnapshot,
        file_id: str,
    ) -> ApplicationSubmission:
        job = await self.session.get(Job, job_id)
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job not found.",
            )
        if job.status != JobStatus.PUBLISHED:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Published job not found.",
            )

        candidate = await self.candidates.get_or_create_from_snapshot(snapshot)

        existing = await self.applications.get_by_candidate_and_job(
            candidate.id,
            job_id,
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You have already applied for this job.",
            )

        try:
            file_id = safe_file_id(file_id)
        except InvalidFileReference as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        if not file_id.lower().endswith(".pdf"):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="CV must have a .pdf file extension.",
            )

        # The frontend stages the PDF under assets/files/{job_id}/ via
        # POST /api/v1/cv/upload/{job_id}; file_id is the stored file name.
        project_path = ProjectController().get_project_path(project_id=str(job_id))
        staged_path = os.path.join(project_path, file_id) if project_path else None
        if not staged_path or not os.path.isfile(staged_path):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="CV upload not found. Please upload your CV again.",
            )

        settings = get_settings()
        file_hash = await run_in_threadpool(
            hash_file,
            staged_path,
            settings.CHUNK_SIZE,
        )

        cv_file = await self.cv_files.get_by_candidate_and_hash(
            candidate.id,
            file_hash,
        )
        if cv_file is None:
            cv_file = await self.cv_files.create(
                candidate.id,
                staged_path,
                file_hash,
            )

        application = await self.applications.create(
            job_id=job_id,
            cv_file_id=cv_file.id,
            status=ApplicationStatus.RECEIVED,
            candidate_snapshot=snapshot.model_dump(mode="json"),
        )

        try:
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        return ApplicationSubmission(
            application_id=application.id,
            candidate_id=candidate.id,
            cv_file_id=cv_file.id,
        )
