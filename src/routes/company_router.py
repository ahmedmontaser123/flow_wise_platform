"""Company profile endpoints (admin-only).

Kept at the existing ``/api/v1/hr/admin/company`` URLs so the frontend
contract is unchanged.
"""
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from controllers.hr_admin_controller import HRAdminController
from dependencies import require_roles
from models.db.connection_database import get_db_session
from models.db.flow_wise.schema import HRUser
from models.enums import HRRole
from schema.company_schema import CompanyResponse, CompanyUpdateRequest

require_admin = require_roles(HRRole.ADMIN)
CurrentAdmin = Annotated[HRUser, Depends(require_admin)]

company_router = APIRouter(
    prefix="/api/v1/hr/admin",
    tags=["HR - Admin"],
    dependencies=[Depends(require_admin)],
)


# ---------------- company profile (admin) ----------------
@company_router.get("/company", response_model=CompanyResponse)
async def get_company(
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRAdminController(session).get_company(current)


@company_router.patch("/company", response_model=CompanyResponse)
async def update_company(
    data: CompanyUpdateRequest,
    current: CurrentAdmin,
    session: AsyncSession = Depends(get_db_session),
):
    return await HRAdminController(session).update_company(current, data)
