import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from helpers.hr_errors import conflict, not_found
from models.db.flow_wise.schema import HRUser
from models.db.flow_wise.schema.job_title import JobTitle
from repositories.job_title_repository import JobTitleRepository
from schema.hr_common_schema import Page
from schema.job_title_schema import (
    JobTitleCreateRequest,
    JobTitleOut,
    JobTitleUpdateRequest,
)

logger = logging.getLogger(__name__)

_NAME_TAKEN = "A job title with this name already exists"


class JobTitleService:
    """Company-scoped catalog of reusable job titles."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.titles = JobTitleRepository(session)

    async def _title_or_404(self, company_id: int, title_id: int) -> JobTitle:
        title = await self.titles.get(company_id, title_id)
        if title is None:
            raise not_found("Job title")
        return title

    async def create(
        self, user: HRUser, data: JobTitleCreateRequest
    ) -> JobTitleOut:
        if await self.titles.name_taken(user.company_id, data.name):
            raise conflict(_NAME_TAKEN)

        try:
            title = await self.titles.add(
                JobTitle(
                    company_id=user.company_id,
                    name=data.name,
                    department=data.department,
                    description=data.description,
                    created_by=user.id,
                )
            )
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            raise conflict(_NAME_TAKEN)

        await self.session.refresh(title)
        return JobTitleOut.model_validate(title)

    async def list(
        self,
        user: HRUser,
        *,
        search: str | None,
        limit: int,
        offset: int,
    ) -> Page[JobTitleOut]:
        items, total = await self.titles.list(
            user.company_id, search=search, limit=limit, offset=offset
        )
        return Page[JobTitleOut](
            items=[JobTitleOut.model_validate(t) for t in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get(self, user: HRUser, title_id: int) -> JobTitleOut:
        return JobTitleOut.model_validate(
            await self._title_or_404(user.company_id, title_id)
        )

    async def update(
        self,
        user: HRUser,
        title_id: int,
        data: JobTitleUpdateRequest,
    ) -> JobTitleOut:
        title = await self._title_or_404(user.company_id, title_id)
        updates = data.model_dump(exclude_unset=True)

        if "name" in updates:
            if updates["name"] is None:
                raise conflict("Name cannot be empty")
            if await self.titles.name_taken(
                user.company_id, updates["name"], exclude_id=title.id
            ):
                raise conflict(_NAME_TAKEN)

        try:
            await self.titles.update(title, data)
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            raise conflict(_NAME_TAKEN)

        await self.session.refresh(title)
        return JobTitleOut.model_validate(title)

    async def delete(self, user: HRUser, title_id: int) -> None:
        title = await self._title_or_404(user.company_id, title_id)

        if await self.titles.count_jobs(title.id) > 0:
            raise conflict(
                "This job title is used by jobs and cannot be deleted"
            )

        await self.titles.delete(title)
        await self.session.commit()
