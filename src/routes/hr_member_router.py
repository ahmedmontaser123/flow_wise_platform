"""HR Member only: job titles, postings, applicant review."""
from fastapi import APIRouter, Depends, Query, Response, status
from typing import Annotated

from models.enums import JobStatus
from helpers.applicant_filters import normalize_applicant_filters

from controllers.hr_member_controller import HRMemberController
from models.db.flow_wise.schema import HRUser
from models.db.connection_database import get_db_session

from sqlalchemy.ext.asyncio import AsyncSession
from models.enums.hr_role_enum import HRRole

from helpers.hr_utils import   require_roles
from dependencies import get_current_hr
from schema.applicant_review_schema import ApplicantDetailOut, ApplicantSummaryOut, ApplicationStatusUpdateRequest
from schema.job_title_schema import JobTitleCreateRequest, JobTitleOut, JobTitleUpdateRequest
from schema.hr_common_schema import Page
from schema.posting_schema import PostingCreateRequest, PostingOut, PostingUpdateRequest


'''
crud operations on job titles and postings
update the applicant status and view the applicant details
puplish ----draft--- delete

'''
require_member = require_roles(HRRole.MEMBER, HRRole.ADMIN) 
hr_member_router = APIRouter(
    prefix="/api/v1/hr",
    tags=["HR - Member"],
    dependencies=[Depends(require_member)],
)
CurrentMember = Annotated[
    HRUser,
    Depends(get_current_hr)
]

# ---------------- job titles ----------------
@hr_member_router.post("/job-titles", response_model=JobTitleOut, status_code=status.HTTP_201_CREATED)
async def create_job_title(data: JobTitleCreateRequest, current: CurrentMember, session: AsyncSession = Depends(get_db_session)):
    return await HRMemberController(session).create_job_title(current, data)


@hr_member_router.get("/job-titles", response_model=Page[JobTitleOut])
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


@hr_member_router.get("/job-titles/{title_id}", response_model=JobTitleOut)
async def get_job_title(title_id: int, current: CurrentMember, session: AsyncSession = Depends(get_db_session)):
    return await HRMemberController(session).get_job_title(current, title_id)


@hr_member_router.patch("/job-titles/{title_id}", response_model=JobTitleOut)
async def update_job_title(
    title_id: int, data: JobTitleUpdateRequest, current: CurrentMember, session: AsyncSession = Depends(get_db_session)
):
    return await HRMemberController(session).update_job_title(current, title_id, data)


@hr_member_router.delete("/job-titles/{title_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job_title(title_id: int, current: CurrentMember, session: AsyncSession = Depends(get_db_session)):
    await HRMemberController(session).delete_job_title(current, title_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------- postings ----------------
@hr_member_router.post(
    "/postings",
    response_model=PostingOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a posting (DRAFT)",
)
async def create_posting(data: PostingCreateRequest, current: CurrentMember, session: AsyncSession = Depends(get_db_session)):
    return await HRMemberController(session).create_posting(current, data)


@hr_member_router.get("/postings", response_model=Page[PostingOut])
async def list_postings(
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
    status_filter: JobStatus | None = Query(default=None, alias="status"),
    job_title_id: int | None = None,
    mine: bool = Query(default=False, description="Only postings I created"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return await HRMemberController(session).list_postings(
        current.company_id,
        status=status_filter,
        job_title_id=job_title_id,
        created_by=current.id if mine else None,
        limit=limit,
        offset=offset,
    )


@hr_member_router.get("/postings/{job_id}", response_model=PostingOut)
async def get_posting(job_id: int, current: CurrentMember, session: AsyncSession = Depends(get_db_session)):
    return await HRMemberController(session).get_posting(current.company_id, job_id)


@hr_member_router.patch("/postings/{job_id}", response_model=PostingOut)
async def update_posting(
    job_id: int, data: PostingUpdateRequest, current: CurrentMember, session: AsyncSession = Depends(get_db_session)
):
    return await HRMemberController(session).update_posting(current, job_id, data)


@hr_member_router.delete("/postings/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_posting(
    job_id: int,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    await HRMemberController(session).delete_posting(current, job_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@hr_member_router.post("/postings/{job_id}/open", response_model=PostingOut, summary="Publish a posting")
async def open_posting(job_id: int, current: CurrentMember, session: AsyncSession = Depends(get_db_session)):
    return await HRMemberController(session).open_posting(current, job_id)


@hr_member_router.post("/postings/{job_id}/close", response_model=PostingOut)
async def close_posting(job_id: int, current: CurrentMember, session: AsyncSession = Depends(get_db_session)):
    return await HRMemberController(session).close_posting(current, job_id)


# ---------------- applicant review ----------------
@hr_member_router.get("/postings/{job_id}/applicants", response_model=Page[ApplicantSummaryOut])
async def list_applicants(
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


@hr_member_router.get("/postings/{job_id}/applicant-filter-options")
async def applicant_filter_options(
    job_id: int,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRMemberController(session).applicant_filter_options(
        current.company_id,
        job_id,
    )


@hr_member_router.get("/applicants/{application_id}", response_model=ApplicantDetailOut)
async def get_applicant(application_id: int, current: CurrentMember, session: AsyncSession = Depends(get_db_session)):
    return await HRMemberController(session).get_applicant(current.company_id, application_id)


@hr_member_router.patch("/applicants/{application_id}/status", response_model=ApplicantDetailOut)
async def update_applicant_status(
    application_id: int,
    data: ApplicationStatusUpdateRequest,
    current: CurrentMember,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRMemberController(session).update_applicant_status(current, application_id, data)
