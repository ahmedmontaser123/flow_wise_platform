"""Job endpoints.

This router owns every job-domain endpoint:

* the public published-job feed (``/api/v1/jobs``),
* the company-scoped HR lifecycle, job titles and job-scoped applicant review
  (``/api/v1/hr/...``),
* the read-only admin oversight routes (``/api/v1/hr/admin/jobs...``).

URLs are unchanged from the previous split; authorization is applied per
sub-router so the public feed stays unauthenticated.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from controllers.hr_member_controller import HRMemberController, HRReviewReader
from dependencies import require_roles
from models.db.connection_database import get_db_session
from models.db.flow_wise.schema import HRUser
from models.enums import HRRole, JobStatus
from schema.hr_common_schema import Page
from schema.job_schema import JobCreateRequest, JobOut, JobUpdateRequest
from schema.job_title_schema import (
    JobTitleCreateRequest,
    JobTitleOut,
    JobTitleUpdateRequest,
)
from services.job_service import JobService

require_member = require_roles(HRRole.MEMBER, HRRole.ADMIN)
require_admin = require_roles(HRRole.ADMIN)

CurrentMember = Annotated[HRUser, Depends(require_member)]
CurrentAdmin = Annotated[HRUser, Depends(require_admin)]

job_router = APIRouter(prefix="/api/v1")
public_jobs_router = APIRouter(prefix="/jobs", tags=["Jobs (Public)"])
hr_jobs_router = APIRouter(
    prefix="/hr",
    tags=["HR - Jobs"],
    dependencies=[Depends(require_member)],
)
admin_jobs_router = APIRouter(
    prefix="/hr/admin",
    tags=["HR - Admin"],
    dependencies=[Depends(require_admin)],
)


# ---------------- public jobs ----------------
@public_jobs_router.get(
    "",
    response_model=list[JobOut],
    status_code=status.HTTP_200_OK,
    summary="List published jobs",
    description="Returns every published job. No HR authentication required.",
)
async def list_public_jobs(
    session: AsyncSession = Depends(get_db_session),
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return await JobService(session).list_public(limit=limit, offset=offset)


@public_jobs_router.get(
    "/{job_id}",
    response_model=JobOut,
    status_code=status.HTTP_200_OK,
    summary="Get a published job",
)
async def get_public_job(
    job_id: int,
    session: AsyncSession = Depends(get_db_session),
):
    return await JobService(session).get_public(job_id)


# ---------------- job titles (member + admin) ----------------
@hr_jobs_router.post(
    "/job-titles",
    response_model=JobTitleOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_job_title(
    data: JobTitleCreateRequest,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRMemberController(session).create_job_title(current, data)


@hr_jobs_router.get("/job-titles", response_model=Page[JobTitleOut])
async def list_job_titles(
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return await HRMemberController(session).list_job_titles(
        current, search=search, limit=limit, offset=offset
    )


@hr_jobs_router.get("/job-titles/{title_id}", response_model=JobTitleOut)
async def get_job_title(
    title_id: int,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRMemberController(session).get_job_title(current, title_id)


@hr_jobs_router.patch("/job-titles/{title_id}", response_model=JobTitleOut)
async def update_job_title(
    title_id: int,
    data: JobTitleUpdateRequest,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRMemberController(session).update_job_title(current, title_id, data)


@hr_jobs_router.delete(
    "/job-titles/{title_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_job_title(
    title_id: int,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    await HRMemberController(session).delete_job_title(current, title_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------- jobs (member + admin) ----------------
@hr_jobs_router.post(
    "/jobs",
    response_model=JobOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a job (DRAFT)",
)
async def create_job(
    data: JobCreateRequest,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRMemberController(session).create_job(current, data)


@hr_jobs_router.get("/jobs", response_model=Page[JobOut])
async def list_jobs(
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
    status_filter: JobStatus | None = Query(default=None, alias="status"),
    job_title_id: int | None = None,
    mine: bool = Query(default=False, description="Only jobs I created"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return await HRMemberController(session).list_jobs(
        current.company_id,
        status=status_filter,
        job_title_id=job_title_id,
        created_by=current.id if mine else None,
        limit=limit,
        offset=offset,
    )


@hr_jobs_router.get("/jobs/{job_id}", response_model=JobOut)
async def get_job(
    job_id: int,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRMemberController(session).get_job(current.company_id, job_id)


@hr_jobs_router.patch("/jobs/{job_id}", response_model=JobOut)
async def update_job(
    job_id: int,
    data: JobUpdateRequest,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRMemberController(session).update_job(current, job_id, data)


@hr_jobs_router.delete(
    "/jobs/{job_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_job(
    job_id: int,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    await HRMemberController(session).delete_job(current, job_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@hr_jobs_router.post(
    "/jobs/{job_id}/open",
    response_model=JobOut,
    summary="Publish a job",
)
async def open_job(
    job_id: int,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRMemberController(session).open_job(current, job_id)


@hr_jobs_router.post("/jobs/{job_id}/close", response_model=JobOut)
async def close_job(
    job_id: int,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRMemberController(session).close_job(current, job_id)


# ---------------- job oversight (admin) ----------------
@admin_jobs_router.get(
    "/jobs",
    response_model=Page[JobOut],
    summary="View jobs (read-only)",
)
async def admin_list_jobs(
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
    status_filter: JobStatus | None = Query(default=None, alias="status"),
    job_title_id: int | None = None,
    created_by: int | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return await HRReviewReader(session).list_jobs(
        current.company_id,
        status=status_filter,
        job_title_id=job_title_id,
        created_by=created_by,
        limit=limit,
        offset=offset,
    )


@admin_jobs_router.get("/jobs/{job_id}", response_model=JobOut)
async def admin_get_job(
    job_id: int,
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRReviewReader(session).get_job(current.company_id, job_id)


job_router.include_router(public_jobs_router)
job_router.include_router(hr_jobs_router)
job_router.include_router(admin_jobs_router)
