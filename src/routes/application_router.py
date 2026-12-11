"""Application endpoints.

Every endpoint that acts on an Application lives here:

* the public candidate submission (``POST /api/v1/jobs/{job_id}/applications``),
* HR review: list, detail and status updates under ``/api/v1/hr/applications``,
* read-only admin oversight under ``/api/v1/hr/admin/applications``.

URLs follow the ``applications`` resource rather than the previous
``applicants`` / ``apply`` names.
"""
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Query, status
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from controllers.application_controller import ApplicationController
from controllers.hr_member_controller import HRMemberController, HRReviewReader
from dependencies import require_roles
from helpers.applicant_filters import normalize_applicant_filters
from models.db.connection_database import get_db_session
from models.db.flow_wise.schema import HRUser
from models.enums import HRRole
from schema.applicant_review_schema import (
    ApplicantDetailOut,
    ApplicantSummaryOut,
    ApplicationStatusUpdateRequest,
)
from schema.candidate_schema import CandidateSnapshot
from schema.hr_common_schema import Page
from services.ats_application_service import score_application_background

DBSession = Annotated[AsyncSession, Depends(get_db_session)]

require_member = require_roles(HRRole.MEMBER, HRRole.ADMIN)
require_admin = require_roles(HRRole.ADMIN)

CurrentMember = Annotated[HRUser, Depends(require_member)]
CurrentAdmin = Annotated[HRUser, Depends(require_admin)]

application_router = APIRouter(prefix="/api/v1")
public_applications_router = APIRouter(
    prefix="/jobs",
    tags=["Public - Applications"],
)
hr_applications_router = APIRouter(
    prefix="/hr",
    tags=["HR - Applications"],
    dependencies=[Depends(require_member)],
)
admin_applications_router = APIRouter(
    prefix="/hr/admin",
    tags=["HR - Admin"],
    dependencies=[Depends(require_admin)],
)


# ---------------- public submission ----------------
@public_applications_router.post(
    "/{job_id}/applications",
    status_code=status.HTTP_201_CREATED,
)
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

    submission = await ApplicationController(session).submit(
        job_id,
        candidate_snapshot,
        file_id,
    )
    background_tasks.add_task(
        score_application_background,
        submission.application_id,
    )

    return {
        "message": "Application submitted successfully.",
        "application_id": submission.application_id,
        "candidate_id": submission.candidate_id,
        "cv_file_id": submission.cv_file_id,
    }


# ---------------- HR review ----------------
@hr_applications_router.get(
    "/jobs/{job_id}/applications",
    response_model=Page[ApplicantSummaryOut],
)
async def list_applications(
    job_id: int,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
    status_filter: str | None = Query(default=None, alias="status", max_length=32),
    min_score: str | None = Query(default=None, max_length=64),
    max_score: str | None = Query(default=None, max_length=64),
    recommendation: str | None = Query(default=None, max_length=32),
    experience_level: str | None = Query(default=None, max_length=32),
    skills: list[str] | None = Query(default=None),
    education_degree: str | None = Query(default=None, max_length=150),
    education_field: str | None = Query(default=None, max_length=150),
    sort: str = Query(
        default="ats_desc",
        pattern="^(ats_desc|ats_asc|applied_desc|applied_asc)$",
    ),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    filters = normalize_applicant_filters(
        status_filter=status_filter,
        min_score=min_score,
        max_score=max_score,
        recommendation=recommendation,
        experience_level=experience_level,
        skills=skills,
        education_degree=education_degree,
        education_field=education_field,
    )
    return await HRMemberController(session).list_applicants(
        current.company_id,
        job_id,
        **filters,
        sort=sort,
        limit=limit,
        offset=offset,
    )


@hr_applications_router.get("/applications/filter-options")
async def application_filter_options(
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
    job_id: int = Query(..., gt=0),
):
    return await HRMemberController(session).applicant_filter_options(
        current.company_id,
        job_id,
    )


@hr_applications_router.get(
    "/applications/{application_id}",
    response_model=ApplicantDetailOut,
)
async def get_application(
    application_id: int,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRMemberController(session).get_applicant(
        current.company_id,
        application_id,
    )


@hr_applications_router.patch(
    "/applications/{application_id}",
    response_model=ApplicantDetailOut,
)
async def update_application_status(
    application_id: int,
    data: ApplicationStatusUpdateRequest,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRMemberController(session).update_applicant_status(
        current,
        application_id,
        data,
    )


# ---------------- admin oversight (read-only) ----------------
@admin_applications_router.get(
    "/jobs/{job_id}/applications",
    response_model=Page[ApplicantSummaryOut],
)
async def admin_list_applications(
    job_id: int,
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
    status_filter: str | None = Query(default=None, alias="status", max_length=32),
    min_score: str | None = Query(default=None, max_length=64),
    max_score: str | None = Query(default=None, max_length=64),
    recommendation: str | None = Query(default=None, max_length=32),
    experience_level: str | None = Query(default=None, max_length=32),
    skills: list[str] | None = Query(default=None),
    education_degree: str | None = Query(default=None, max_length=150),
    education_field: str | None = Query(default=None, max_length=150),
    sort: str = Query(
        default="ats_desc",
        pattern="^(ats_desc|ats_asc|applied_desc|applied_asc)$",
    ),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    filters = normalize_applicant_filters(
        status_filter=status_filter,
        min_score=min_score,
        max_score=max_score,
        recommendation=recommendation,
        experience_level=experience_level,
        skills=skills,
        education_degree=education_degree,
        education_field=education_field,
    )
    return await HRReviewReader(session).list_applicants(
        current.company_id,
        job_id,
        **filters,
        sort=sort,
        limit=limit,
        offset=offset,
    )


@admin_applications_router.get("/applications/filter-options")
async def admin_application_filter_options(
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
    job_id: int = Query(..., gt=0),
):
    return await HRReviewReader(session).applicant_filter_options(
        current.company_id,
        job_id,
    )


@admin_applications_router.get(
    "/applications/{application_id}",
    response_model=ApplicantDetailOut,
)
async def admin_get_application(
    application_id: int,
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRReviewReader(session).get_applicant(
        current.company_id,
        application_id,
    )


application_router.include_router(public_applications_router)
application_router.include_router(hr_applications_router)
application_router.include_router(admin_applications_router)
