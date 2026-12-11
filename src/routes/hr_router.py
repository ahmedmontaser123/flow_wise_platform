"""HR router.

HR member account management lives here, under the admin-only
``/api/v1/hr/admin`` prefix. The company profile is owned by
``company_router`` and application endpoints by ``application_router``.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from controllers.hr_admin_controller import HRAdminController
from dependencies import require_roles
from models.db.connection_database import get_db_session
from models.db.flow_wise.schema import HRUser
from models.enums import HRRole
from models.enums.hr_account_status_enum import HRAccountStatus
from schema.hr_common_schema import Page
from schema.hr_member_schema import (
    MemberCreateRequest,
    MemberOut,
    MemberUpdateRequest,
)

require_admin = require_roles(HRRole.ADMIN)

CurrentAdmin = Annotated[HRUser, Depends(require_admin)]

hr_router = APIRouter(prefix="/api/v1/hr")
admin_router = APIRouter(
    prefix="/admin",
    tags=["HR - Admin"],
    dependencies=[Depends(require_admin)],
)


# ---------------- HR member accounts (admin) ----------------
@admin_router.post(
    "/members",
    response_model=MemberOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create an HR Member (starts as PENDING)",
)
async def create_member(
    data: MemberCreateRequest,
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRAdminController(session).create_member(current, data)


@admin_router.get("/members", response_model=Page[MemberOut])
async def list_members(
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
    status_filter: HRAccountStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return await HRAdminController(session).list_members(
        current, status=status_filter, search=search, limit=limit, offset=offset
    )


@admin_router.get("/members/{member_id}", response_model=MemberOut)
async def get_member(
    member_id: int,
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRAdminController(session).get_member(current, member_id)


@admin_router.patch("/members/{member_id}", response_model=MemberOut)
async def update_member(
    member_id: int,
    data: MemberUpdateRequest,
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRAdminController(session).update_member(current, member_id, data)


@admin_router.post("/members/{member_id}/active", response_model=MemberOut)
async def active_member(
    member_id: int,
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRAdminController(session).active_member(current, member_id)


@admin_router.post("/members/{member_id}/disable", response_model=MemberOut)
async def disable_member(
    member_id: int,
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRAdminController(session).disable_member(current, member_id)


@admin_router.delete("/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_member(
    member_id: int,
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
):
    await HRAdminController(session).disable_member(current, member_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


hr_router.include_router(admin_router)
