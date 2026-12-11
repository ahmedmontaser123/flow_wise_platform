from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.db.flow_wise.schema import Application, CvFile
from models.enums import ApplicationStatus


class ApplicationRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_candidate_and_job(
        self,
        candidate_id: int,
        job_id: int,
    ) -> Application | None:
        query = (
            select(Application)
            .join(CvFile, Application.cv_file_id == CvFile.id)
            .where(
                and_(
                    CvFile.candidate_id == candidate_id,
                    Application.job_id == job_id,
                )
            )
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def create(
        self,
        job_id: int,
        cv_file_id: int,
        status: ApplicationStatus,
        candidate_snapshot: dict,
    ) -> Application:
        application = Application(
            job_id=job_id,
            cv_file_id=cv_file_id,
            status=status,
            candidate_snapshot=candidate_snapshot,
        )
        self.session.add(application)
        return application
