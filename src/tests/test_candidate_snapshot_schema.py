import unittest
from datetime import datetime, timezone

from pydantic import ValidationError

from models.enums import ApplicationStatus
from schema.candidate_schema import CandidateSnapshot
from schema.applicant_review_schema import ApplicantDetailOut, CandidateBrief


def valid_candidate_data():
    return {
        "full_name": " Ada Lovelace ",
        "email": "ada@example.com",
        "phone": None,
        "location": None,
        "summary": None,
        "education": [
            {
                "degree": "BSc",
                "University": "University A",
                "field_of_study": "Mathematics",
                "graduation_year": "1830",
            }
        ],
        "experience_level": None,
        "experience_years": None,
        "skills": ["Python", "Python"],
        "languages": [
            {"language": "English", "proficiency": "Fluent"},
            {"language": "English", "proficiency": "Fluent"},
        ],
        "portfolio": ["github:ada", "linkedin:ada"],
    }


class CandidateSnapshotSchemaTests(unittest.TestCase):
    def test_preserves_submitted_values_and_duplicate_entries(self):
        data = valid_candidate_data()

        snapshot = CandidateSnapshot.model_validate(data).model_dump(mode="json")

        self.assertEqual(snapshot, data)
        self.assertEqual(snapshot["skills"], ["Python", "Python"])
        self.assertEqual(len(snapshot["languages"]), 2)
        self.assertEqual(snapshot["portfolio"], ["github:ada", "linkedin:ada"])

    def test_no_links_are_represented_as_an_empty_portfolio_list(self):
        data = valid_candidate_data()
        data["portfolio"] = []

        snapshot = CandidateSnapshot.model_validate(data)

        self.assertEqual(snapshot.portfolio, [])

    def test_portfolio_is_required_and_must_be_a_list_of_strings(self):
        data = valid_candidate_data()
        del data["portfolio"]
        with self.assertRaises(ValidationError):
            CandidateSnapshot.model_validate(data)

        data["portfolio"] = ["valid", 4]
        with self.assertRaises(ValidationError):
            CandidateSnapshot.model_validate(data)

    def test_rejects_invalid_nested_types_without_coercion(self):
        data = valid_candidate_data()
        data["education"] = [
            {
                "degree": "BSc",
                "University": "University A",
                "field_of_study": "Mathematics",
                "graduation_year": 1830,
            }
        ]

        with self.assertRaises(ValidationError):
            CandidateSnapshot.model_validate(data)

    def test_rejects_old_education_keys_without_aliasing(self):
        data = valid_candidate_data()
        data["education"] = [
            {"degree": "BSc", "institution": "University A", "year": "1830"}
        ]

        with self.assertRaises(ValidationError):
            CandidateSnapshot.model_validate(data)

    def test_rejects_unknown_nested_fields(self):
        data = valid_candidate_data()
        data["languages"][0]["native"] = True

        with self.assertRaises(ValidationError):
            CandidateSnapshot.model_validate(data)

    def test_hr_detail_response_preserves_zero_ats_score(self):
        response = ApplicantDetailOut(
            application_id=1,
            job_id=2,
            status=ApplicationStatus.RECEIVED,
            applied_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            candidate=CandidateBrief(id=3, full_name="Current profile", email="current@example.com"),
            cv_file_id=4,
            job_title="Engineer",
            cv_file_path="internal/path.pdf",
            allowed_next_statuses=[],
            snapshot_status="available",
            candidate_snapshot=CandidateSnapshot.model_validate(valid_candidate_data()),
            ats_score=0,
        )

        self.assertEqual(response.ats_score, 0)
        self.assertEqual(response.candidate_snapshot.full_name, " Ada Lovelace ")


if __name__ == "__main__":
    unittest.main()
