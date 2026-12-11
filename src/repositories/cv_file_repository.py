from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.db.flow_wise.schema import CvFile


class CvFileRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_candidate_and_hash(
        self,
        candidate_id: int,
        file_hash: str,
    ) -> CvFile | None:
        query = select(CvFile).where(
            and_(
                CvFile.candidate_id == candidate_id,
                CvFile.file_hash == file_hash,
            )
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def create(
        self,
        candidate_id: int,
        file_path: str,
        file_hash: str,
    ) -> CvFile:
        cv_file = CvFile(
            candidate_id=candidate_id,
            file_path=file_path,
            file_hash=file_hash,
        )
        self.session.add(cv_file)
        await self.session.flush()
        return cv_file
