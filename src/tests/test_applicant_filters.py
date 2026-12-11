import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from models.enums import ApplicationStatus
from repositories.applicant_repository import ApplicantRepository
from helpers.applicant_filters import normalize_applicant_filters
from routes.application_router import admin_list_applications
from routes.application_router import list_applications as member_list_applications


class QueryResult:
    def all(self):
        return []

class ScalarRows:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class FilterOptionsSession:
    def __init__(self, rows_by_query):
        self.rows_by_query = rows_by_query
        self.queries = []

    async def scalars(self, query):
        self.queries.append(query)
        return ScalarRows(self.rows_by_query.pop(0))


class RecordingSession:
    def __init__(self):
        self.count_query = None
        self.items_query = None

    async def scalar(self, query):
        self.count_query = query
        return 0

    async def execute(self, query):
        self.items_query = query
        return QueryResult()


class ApplicantFilterTests(unittest.IsolatedAsyncioTestCase):
    async def test_skill_filter_options_come_from_job_requirements(self):
        session = FilterOptionsSession([
            [{
                "experience_level": "Mid Level",
                "skills": ["CV-only skill"],
                "education": [{
                    "degree": "BSc",
                    "field_of_study": "Computer Science",
                }],
            }],
            [{
                "skills": [
                    ["Python", True],
                    ["SQL", False],
                ],
            }],
        ])

        options = await ApplicantRepository(session).filter_options(17)

        self.assertEqual(options, {
            "experience_levels": ["Mid Level"],
            "skills": ["Python", "SQL"],
            "education_degrees": ["BSc"],
            "education_fields": ["Computer Science"],
        })
        self.assertEqual(len(session.queries), 2)

    def test_empty_and_all_values_are_inactive(self):
        filters = normalize_applicant_filters(
            status_filter=" All ",
            min_score=" ",
            max_score="ALL",
            recommendation="all",
            experience_level=" ",
            skills=[" Python ", " all ", "", "  "],
            education_degree=" All ",
            education_field="",
        )

        self.assertEqual(filters, {
            "status": None,
            "min_score": None,
            "max_score": None,
            "recommendation": None,
            "experience_level": None,
            "skills": ["Python"],
            "education_degree": None,
            "education_field": None,
        })

    def test_numeric_scores_and_independent_filters_are_preserved(self):
        filters = normalize_applicant_filters(
            status_filter=" received ",
            min_score="0",
            max_score="82.5",
            recommendation="potential_match",
            experience_level="Mid Level",
            skills=[],
            education_degree="BSc",
            education_field="Computer Science",
        )

        self.assertEqual(filters["status"], ApplicationStatus.RECEIVED)
        self.assertEqual(filters["min_score"], 0)
        self.assertEqual(filters["max_score"], 82.5)
        self.assertEqual(filters["recommendation"], "potential_match")
        self.assertEqual(filters["experience_level"], "Mid Level")
        self.assertIsNone(filters["skills"])
        self.assertEqual(filters["education_degree"], "BSc")
        self.assertEqual(filters["education_field"], "Computer Science")

    def test_invalid_score_range_is_rejected(self):
        with self.assertRaises(HTTPException) as raised:
            normalize_applicant_filters(
                status_filter=None,
                min_score="81",
                max_score="80",
                recommendation=None,
                experience_level=None,
                skills=None,
                education_degree=None,
                education_field=None,
            )
        self.assertEqual(raised.exception.status_code, 422)

    async def test_admin_route_normalizes_all_filters_before_dispatch(self):
        session = object()
        with patch("routes.application_router.HRReviewReader") as reader:
            reader.return_value.list_applicants = AsyncMock(return_value="page")
            result = await admin_list_applications(
                job_id=17,
                current=SimpleNamespace(company_id=9),
                session=session,
                status_filter="ALL",
                min_score="",
                max_score="  ",
                recommendation=" All ",
                experience_level="all",
                skills=[" Python ", "all"],
                education_degree="",
                education_field="ALL",
                sort="ats_desc",
                limit=50,
                offset=0,
            )

        self.assertEqual(result, "page")
        reader.return_value.list_applicants.assert_awaited_once_with(
            9,
            17,
            status=None,
            min_score=None,
            max_score=None,
            recommendation=None,
            experience_level=None,
            skills=["Python"],
            education_degree=None,
            education_field=None,
            sort="ats_desc",
            limit=50,
            offset=0,
        )

    async def test_member_route_passes_single_active_filter(self):
        session = object()
        with patch("routes.application_router.HRMemberController") as controller:
            controller.return_value.list_applicants = AsyncMock(return_value="page")
            result = await member_list_applications(
                job_id=17,
                current=SimpleNamespace(company_id=9),
                session=session,
                status_filter=" received ",
                min_score=None,
                max_score=None,
                recommendation="all",
                experience_level=None,
                skills=[],
                education_degree=None,
                education_field=None,
                sort="ats_desc",
                limit=50,
                offset=0,
            )

        self.assertEqual(result, "page")
        controller.return_value.list_applicants.assert_awaited_once_with(
            9,
            17,
            status=ApplicationStatus.RECEIVED,
            min_score=None,
            max_score=None,
            recommendation=None,
            experience_level=None,
            skills=None,
            education_degree=None,
            education_field=None,
            sort="ats_desc",
            limit=50,
            offset=0,
        )

    async def test_unfiltered_query_uses_only_job_membership_condition(self):
        session = RecordingSession()
        await ApplicantRepository(session).list_for_job(
            job_id=17,
            status=" All ",
            min_score="",
            max_score="  ",
            recommendation="ALL",
            experience_level="all",
            skills=["all", " ", ""],
            education_degree=" All ",
            education_field="",
        )

        self.assertEqual(len(session.count_query._where_criteria), 1)
        self.assertEqual(len(session.items_query._where_criteria), 1)
        sql = str(session.items_query.compile(dialect=postgresql.dialect()))
        self.assertIn("LEFT OUTER JOIN cv_files", sql)
        self.assertIn("LEFT OUTER JOIN candidates", sql)

    async def test_combined_filters_share_and_skills_use_or(self):
        session = RecordingSession()
        await ApplicantRepository(session).list_for_job(
            job_id=17,
            status=ApplicationStatus.RECEIVED,
            min_score=20,
            max_score=80,
            recommendation="potential_match",
            experience_level="Mid Level",
            skills=["Python", "SQL"],
            education_degree="BSc",
            education_field="Computer Science",
        )

        self.assertEqual(
            len(session.count_query._where_criteria),
            len(session.items_query._where_criteria),
        )
        sql = str(session.items_query.compile(dialect=postgresql.dialect()))
        self.assertIn(" OR ", sql)
        self.assertIn(" AND ", sql)


if __name__ == "__main__":
    unittest.main()
