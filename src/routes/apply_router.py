import os
import hashlib
from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, status
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import Annotated
from starlette.concurrency import run_in_threadpool

from models.db.connection_database import get_db_session
from models.db.flow_wise.schema.candidate import Candidate
from models.db.flow_wise.schema.cv_file import CvFile
from models.db.flow_wise.schema.application import Application
from models.db.flow_wise.schema.job import Job
from models.enums import ApplicationStatus
from models.enums.job_status_enum import JobStatus
from controllers.project_controller import ProjectController
from helpers import get_settings
from schema.candidate_schema import CandidateSnapshot
from services.ats_application_service import score_application_background

DBSession = Annotated[AsyncSession, Depends(get_db_session)]

candidate_apply_router = APIRouter(prefix="/api/v1/jobs", tags=["Public - Job Application"])


def _hash_stored_cv(file_path: str, chunk_size: int) -> str:
    file_hash = hashlib.sha256()
    with open(file_path, "rb") as stored_file:
        while chunk := stored_file.read(chunk_size):
            file_hash.update(chunk)
    return file_hash.hexdigest()


@candidate_apply_router.post("/{job_id}/apply", status_code=status.HTTP_201_CREATED)
async def apply_for_job(
    job_id: int,
    background_tasks: BackgroundTasks,
    session: DBSession,
    candidate_data: str = Form(...),
    file_id: str = Form(...),
):
    try:
        candidate_snapshot = CandidateSnapshot.model_validate_json(candidate_data)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(include_url=False, include_input=False),
        ) from exc

    # 1. Validate Job Exists and is published
    job = await session.get(Job, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found."
        )
    if job.status != JobStatus.PUBLISHED:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published job not found.",
        )

    # 2. Get or Create Candidate
    query = select(Candidate).where(Candidate.email == candidate_snapshot.email)
    result = await session.execute(query)
    candidate = result.scalar_one_or_none()

    if not candidate:
        candidate = Candidate(
            full_name=candidate_snapshot.full_name,
            email=candidate_snapshot.email,
            phone=candidate_snapshot.phone,
        )
        session.add(candidate)
        await session.flush()

    # 3. Check for Existing Application (Prevent double apply for same job)
    app_query = select(Application).join(CvFile, Application.cv_file_id == CvFile.id).where(
        and_(
            CvFile.candidate_id == candidate.id,
            Application.job_id == job_id
        )
    )
    app_result = await session.execute(app_query)
    existing_application = app_result.scalar_one_or_none()

    if existing_application:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already applied for this job."
        )

    # 4. Resolve the CV staged by the cv upload endpoint.
    #    The frontend uploads the PDF to /api/v1/cv/upload/{job_id}, so the
    #    project folder is the job id and file_id is the stored file name.
    project_id = str(job_id)
    file_id = (file_id or "").strip()
    if not file_id or os.path.basename(file_id) != file_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid CV file reference.",
        )
    if not file_id.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="CV must have a .pdf file extension.",
        )

    project_path = ProjectController().get_project_path(project_id=project_id)
    staged_path = os.path.join(project_path, file_id) if project_path else None
    if not staged_path or not os.path.isfile(staged_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CV upload not found. Please upload your CV again.",
        )

    settings = get_settings()
    file_hash_hex = await run_in_threadpool(
        _hash_stored_cv, staged_path, settings.CHUNK_SIZE
    )

    cv_query = select(CvFile).where(
        and_(
            CvFile.candidate_id == candidate.id,
            CvFile.file_hash == file_hash_hex
        )
    )
    cv_result = await session.execute(cv_query)
    existing_cv = cv_result.scalar_one_or_none()

    if existing_cv:
        cv_id = existing_cv.id
    else:
        new_cv = CvFile(
            candidate_id=candidate.id,
            file_path=staged_path,
            file_hash=file_hash_hex
        )
        session.add(new_cv)
        await session.flush()
        cv_id = new_cv.id

    # 5. Create the Application Record
    new_application = Application(
        job_id=job_id,
        cv_file_id=cv_id,
        status=ApplicationStatus.RECEIVED,
        candidate_snapshot=candidate_snapshot.model_dump(mode="json"),
    )

    session.add(new_application)
    try:
        await session.commit()
    except Exception:
        await session.rollback()
        raise

    background_tasks.add_task(score_application_background, new_application.id)

    return {
        "message": "Application submitted successfully.",
        "application_id": new_application.id,
        "candidate_id": candidate.id,
        "cv_file_id": cv_id
    }
