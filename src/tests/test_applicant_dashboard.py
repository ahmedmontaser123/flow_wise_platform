import unittest
from datetime import datetime, timezone
from types import SimpleNamespace

from controllers.hr_member_controller import (
    _assessment_summary,
    _build_candidate_brief,
    _persisted_recommendation,
    _score_breakdown_evaluation,
    _string_list,
)
from models.enums import ApplicationStatus
from schema.applicant_review_schema import ApplicantDetailOut, CandidateBrief
from schema.candidate_schema import CandidateSnapshot


def candidate_snapshot():
    return {
        "full_name": "Test Candidate",
        "email": "candidate@example.com",
        "phone": None,
        "location": "Cairo",
        "summary": None,
        "education": [{
            "degree": "BSc",
            "University": "Test University",
            "field_of_study": "Computer Science",
            "graduation_year": "2024",
        }],
        "experience_level": "Mid Level",
        "experience_years": 3,
        "skills": ["Python", "SQL"],
        "languages": [],
        "portfolio": [],
    }


class ApplicantDashboardTests(unittest.TestCase):
    def test_completed_evaluation_paths(self):
        app = SimpleNamespace(score_breakdown={
            "llm": {
                "recommendation": "potential_match",
                "evaluation": {
                    "requirements_assessment": {"summary": "Requirements summary"},
                    "responsibilities_assessment": {"summary": "Responsibilities summary"},
                    "job_description_assessment": {"summary": "Job summary"},
                    "strengths": ["Python"],
                    "weaknesses": [],
                },
            },
        })
        evaluation = _score_breakdown_evaluation(app)
        self.assertEqual(
            _persisted_recommendation(app),
            "potential_match",
        )
        self.assertEqual(
            _assessment_summary(evaluation, "requirements_assessment"),
            "Requirements summary",
        )
        self.assertEqual(_string_list(evaluation, "strengths"), ["Python"])
        self.assertEqual(_string_list(evaluation, "weaknesses"), [])

    def test_missing_summaries_do_not_change_evaluation_values(self):
        evaluation = {
            "requirements_assessment": {"summary": ""},
            "responsibilities_assessment": {},
            "strengths": None,
            "weaknesses": None,
        }
        self.assertIsNone(
            _assessment_summary(evaluation, "requirements_assessment")
        )
        self.assertIsNone(
            _assessment_summary(evaluation, "responsibilities_assessment")
        )
        self.assertEqual(_string_list(evaluation, "strengths"), [])
        self.assertEqual(_string_list(evaluation, "weaknesses"), [])

    def test_invalid_recommendation_is_not_exposed(self):
        app = SimpleNamespace(score_breakdown={
            "llm": {
                "recommendation": "unknown",
                "evaluation": {},
            },
        })
        self.assertIsNone(_persisted_recommendation(app))

    def test_zero_score_is_preserved(self):
        response = ApplicantDetailOut(
            application_id=1,
            job_id=2,
            status=ApplicationStatus.RECEIVED,
            applied_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            candidate=CandidateBrief(
                id=3,
                full_name="Test Candidate",
                email="candidate@example.com",
            ),
            cv_file_id=4,
            job_title="Engineer",
            cv_file_path="internal/path.pdf",
            allowed_next_statuses=[],
            snapshot_status="available",
            candidate_snapshot=CandidateSnapshot.model_validate(
                candidate_snapshot()
            ),
            ats_score=0,
        )
        self.assertEqual(response.ats_score, 0)

    def test_candidate_snapshot_fallback_does_not_fabricate_candidate_id(self):
        application = SimpleNamespace(
            candidate_snapshot=candidate_snapshot(),
            full_name_snapshot=None,
            email_snapshot=None,
            phone_snapshot=None,
        )

        candidate = _build_candidate_brief(None, application)

        self.assertIsNone(candidate.id)
        self.assertEqual(candidate.full_name, "Test Candidate")
        self.assertEqual(candidate.email, "candidate@example.com")


if __name__ == "__main__":
    unittest.main()
