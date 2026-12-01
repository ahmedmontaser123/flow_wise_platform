import os
import uuid
import hashlib
import tempfile
import fitz
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import Annotated

from models.db.connection_database import get_db_session
from models.db.flow_wise.schema.candidate import Candidate
from models.db.flow_wise.schema.cv_file import CvFile
from models.db.flow_wise.schema.application import Application
from models.db.flow_wise.schema.job import Job  
from models.enums import ApplicationStatus
from models.enums.job_status_enum import JobStatus
from helpers import get_settings
from schema.candidate_schema import CandidateSnapshot

DBSession = Annotated[AsyncSession, Depends(get_db_session)]

candidate_apply_router = APIRouter(prefix="/api/v1/jobs", tags=["Public - Job Application"])

@candidate_apply_router.post("/{job_id}/apply", status_code=status.HTTP_201_CREATED)
async def apply_for_job(
    job_id: int,
    session: DBSession,
    candidate_data: str = Form(...),
    cv_file: UploadFile = File(...)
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
    
    # 4. Validate and hash CV in bounded chunks
    settings = get_settings()
    max_size = settings.MAX_CV_UPLOAD_SIZE_BYTES
    original_name = cv_file.filename or ""
    if not original_name.lower().endswith(".pdf"):
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="CV must have a .pdf file extension.")

    temp_path = None
    final_path = None
    created_new_file = False
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp:
            temp_path = temp.name
            file_hash = hashlib.sha256()
            total = 0
            while True:
                chunk = await cv_file.read(settings.CHUNK_SIZE)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_size:
                    raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=f"CV exceeds the {max_size} byte upload limit.")
                file_hash.update(chunk)
                temp.write(chunk)

        if total == 0:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="The CV PDF is empty.")

        try:
            pdf = fitz.open(temp_path)
            if pdf.is_encrypted:
                pdf.close()
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Encrypted CV PDFs are not accepted.")
            if pdf.page_count == 0:
                pdf.close()
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="The CV PDF contains no pages.")
            pdf.close()
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="The uploaded file is not a readable PDF.")

        file_hash_hex = file_hash.hexdigest()
    except HTTPException:
        if temp_path:
            try:
                os.unlink(temp_path)
            except FileNotFoundError:
                pass
        raise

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
        if temp_path:
            try:
                os.unlink(temp_path)
            except FileNotFoundError:
                pass
            temp_path = None
    else:
        upload_dir = "uploads/cvs"
        os.makedirs(upload_dir, exist_ok=True)
        unique_filename = f"{uuid.uuid4()}.pdf"
        final_path = os.path.join(upload_dir, unique_filename)
        try:
            os.replace(temp_path, final_path)
        except Exception:
            if temp_path:
                try:
                    os.unlink(temp_path)
                except FileNotFoundError:
                    pass
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not store the CV file.")
        temp_path = None
        new_cv = CvFile(
            candidate_id=candidate.id,
            file_path=final_path,
            file_hash=file_hash_hex
        )
        session.add(new_cv)
        await session.flush()
        cv_id = new_cv.id
        created_new_file = True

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
        if created_new_file and final_path:
            try:
                os.unlink(final_path)
            except FileNotFoundError:
                pass
        raise

    return {
        "message": "Application submitted successfully.",
        "application_id": new_application.id,
        "candidate_id": candidate.id,
        "cv_file_id": cv_id
    }