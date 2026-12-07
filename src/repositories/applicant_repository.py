"""Applicant queries are application-centered; related candidate data is optional.

When present, candidate data is reached through applications.cv_file_id ->
cv_files.candidate_id -> candidates.
"""
from sqlalchemy import cast, func, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from helpers.applicant_filters import normalize_applicant_filters
from models.db.flow_wise.schema import (
    Application,
    Candidate,
    CvFile,
    HRUser,
    Job,
    JobRequirement,
)
from models.enums import ApplicationStatus


class ApplicantRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def filter_options(self, job_id: int) -> dict:
        snapshots = (
            await self.session.scalars(
                select(Application.candidate_snapshot).where(
                    Application.job_id == job_id,
                    Application.candidate_snapshot.is_not(None),
                )
            )
        ).all()
        requirement_schemas = (
            await self.session.scalars(
                select(JobRequirement.schema_definition).where(
                    JobRequirement.job_id == job_id,
                )
            )
        ).all()

        experience_levels = set()
        skills = set()
        education_degrees = set()
        education_fields = set()

        for schema in requirement_schemas:
            if not isinstance(schema, dict):
                continue
            required_and_preferred_skills = schema.get("skills")
            if not isinstance(required_and_preferred_skills, list):
                continue
            for entry in required_and_preferred_skills:
                if (
                    not isinstance(entry, (list, tuple))
                    or len(entry) != 2
                    or not isinstance(entry[0], str)
                    or not isinstance(entry[1], bool)
                    or not entry[0].strip()
                ):
                    continue
                skills.add(entry[0].strip())

        for snapshot in snapshots:
            if not isinstance(snapshot, dict):
                continue
            experience_level = snapshot.get("experience_level")
            if isinstance(experience_level, str) and experience_level.strip():
                experience_levels.add(experience_level.strip())
            education = snapshot.get("education")
            if isinstance(education, list):
                for item in education:
                    if not isinstance(item, dict):
                        continue
                    degree = item.get("degree")
                    field = item.get("field_of_study")
                    if isinstance(degree, str) and degree.strip():
                        education_degrees.add(degree.strip())
                    if isinstance(field, str) and field.strip():
                        education_fields.add(field.strip())

        return {
            "experience_levels": sorted(experience_levels),
            "skills": sorted(skills, key=str.casefold),
            "education_degrees": sorted(education_degrees, key=str.casefold),
            "education_fields": sorted(education_fields, key=str.casefold),
        }

    async def list_for_posting(
        self,
        job_id: int,
        *,
        status: ApplicationStatus | None = None,
        min_score: float | None = None,
        max_score: float | None = None,
        recommendation: str | None = None,
        experience_level: str | None = None,
        skills: list[str] | None = None,
        education_degree: str | None = None,
        education_field: str | None = None,
        sort: str = "ats_desc",
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[tuple[Application, Candidate | None]], int]:
        filters = normalize_applicant_filters(
            status_filter=status,
            min_score=min_score,
            max_score=max_score,
            recommendation=recommendation,
            experience_level=experience_level,
            skills=skills,
            education_degree=education_degree,
            education_field=education_field,
        )
        status = filters["status"]
        min_score = filters["min_score"]
        max_score = filters["max_score"]
        recommendation = filters["recommendation"]
        experience_level = filters["experience_level"]
        skills = filters["skills"]
        education_degree = filters["education_degree"]
        education_field = filters["education_field"]

        conditions = [Application.job_id == job_id]
        if status is not None:
            conditions.append(Application.status == status)
        if min_score is not None:
            conditions.append(Application.ats_score.is_not(None))
            conditions.append(Application.ats_score >= min_score)
        if max_score is not None:
            conditions.append(Application.ats_score.is_not(None))
            conditions.append(Application.ats_score <= max_score)
        if recommendation is not None:
            score_jsonb = cast(Application.score_breakdown, JSONB)
            conditions.append(
                score_jsonb["llm"]["recommendation"].as_string() == recommendation
            )
        if experience_level is not None:
            conditions.append(
                Application.candidate_snapshot["experience_level"].as_string()
                == experience_level
            )
        if skills:
            conditions.append(
                or_(
                    *[
                        Application.candidate_snapshot["skills"].contains([skill])
                        for skill in skills
                    ]
                )
            )
        if education_degree is not None:
            conditions.append(
                Application.candidate_snapshot["education"].contains(
                    [{"degree": education_degree}]
                )
            )
        if education_field is not None:
            conditions.append(
                Application.candidate_snapshot["education"].contains(
                    [{"field_of_study": education_field}]
                )
            )

        total = await self.session.scalar(
            select(func.count()).select_from(Application).where(*conditions)
        )
        query = (
            select(Application, Candidate)
            .outerjoin(CvFile, Application.cv_file_id == CvFile.id)
            .outerjoin(Candidate, CvFile.candidate_id == Candidate.id)
            .where(*conditions)
        )
        if sort == "ats_asc":
            query = query.order_by(
                Application.ats_score.asc().nulls_last(),
                Application.created_at.desc(),
                Application.id.desc(),
            )
        elif sort == "applied_asc":
            query = query.order_by(
                Application.created_at.asc(),
                Application.id.asc(),
            )
        elif sort == "applied_desc":
            query = query.order_by(
                Application.created_at.desc(),
                Application.id.desc(),
            )
        else:
            query = query.order_by(
                Application.ats_score.desc().nulls_last(),
                Application.created_at.desc(),
                Application.id.desc(),
            )
        query = query.limit(limit).offset(offset)
        rows = (await self.session.execute(query)).all()
        return [(row[0], row[1]) for row in rows], int(total or 0)

    async def get(self, company_id: int, application_id: int) -> Application | None:
        """Application only if its posting belongs to this company."""
        query = (
            select(Application)
            .join(Job, Application.job_id == Job.id)
            .join(HRUser, Job.created_by == HRUser.id)
            .where(Application.id == application_id, HRUser.company_id == company_id)
            .options(
                selectinload(Application.job),
                selectinload(Application.cv_file).selectinload(CvFile.candidate),
                selectinload(Application.cv_file).selectinload(CvFile.parsed),
            )
        )
        return (await self.session.execute(query)).scalar_one_or_none()
