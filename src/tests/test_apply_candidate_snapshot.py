import asyncio
import io
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import fitz
from fastapi import HTTPException, UploadFile

from models.db.flow_wise.schema.application import Application
from models.db.flow_wise.schema.candidate import Candidate
from models.db.flow_wise.schema.cv_file import CvFile
from models.enums.job_status_enum import JobStatus
from routes.apply_router import apply_for_job


def candidate_payload():
    return {
        "full_name": "Current Submitted Name",
        "email": "candidate@example.com",
        "phone": "+123456789",
        "location": "Cairo",
        "summary": "Submitted summary",
        "education": [
            {
                "degree": "BSc",
                "University": "University A",
                "field_of_study": "Data Science",
                "graduation_year": "2020",
            }
        ],
        "experience_level": "Mid-level",
        "experience_years": 5,
        "skills": ["Python", "Python"],
        "languages": [
            {"language": "English", "proficiency": "Fluent"},
            {"language": "English", "proficiency": "Fluent"},
        ],
        "portfolio": ["github:current", "linkedin:current"],
    }


class ScalarResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value


class FakeSession:
    def __init__(self, existing_candidate):
        self.existing_candidate = existing_candidate
        self.added = []
        self.query_number = 0

    async def get(self, model, item_id):
        return SimpleNamespace(status=JobStatus.PUBLISHED)

    async def execute(self, query):
        self.query_number += 1
        value = self.existing_candidate if self.query_number == 1 else None
        return ScalarResult(value)

    def add(self, item):
        self.added.append(item)

    async def flush(self):
        for item in self.added:
            if isinstance(item, Candidate) and item.id is None:
                item.id = 41
            elif isinstance(item, CvFile) and item.id is None:
                item.id = 51

    async def commit(self):
        for item in self.added:
            if isinstance(item, Application):
                item.id = 61

    async def rollback(self):
        pass


def make_pdf_upload():
    document = fitz.open()
    document.new_page()
    content = document.tobytes()
    document.close()
    return UploadFile(filename="resume.pdf", file=io.BytesIO(content))


class ApplyCandidateSnapshotTests(unittest.IsolatedAsyncioTestCase):
    async def submit(self, session, payload):
        replaced_sources = []

        def fake_replace(source, destination):
            replaced_sources.append(source)
            os.unlink(source)

        with (
            patch(
                "routes.apply_router.get_settings",
                return_value=SimpleNamespace(
                    MAX_CV_UPLOAD_SIZE_BYTES=1024 * 1024,
                    CHUNK_SIZE=1024,
                ),
            ),
            patch("routes.apply_router.os.makedirs"),
            patch("routes.apply_router.os.replace", side_effect=fake_replace),
        ):
            result = await apply_for_job(
                job_id=7,
                session=session,
                candidate_data=json.dumps(payload),
                cv_file=make_pdf_upload(),
            )
        return result, replaced_sources

    async def test_submission_snapshots_request_without_updating_reused_candidate(self):
        existing_candidate = Candidate(
            id=41,
            full_name="Old Candidate Name",
            email="candidate@example.com",
            phone="old-phone",
        )
        session = FakeSession(existing_candidate)
        payload = candidate_payload()
        result, replaced_sources = await self.submit(session, payload)

        application = next(item for item in session.added if isinstance(item, Application))
        self.assertEqual(result["application_id"], 61)
        self.assertEqual(application.candidate_snapshot, payload)
        self.assertIsNone(application.full_name_snapshot)
        self.assertEqual(existing_candidate.full_name, "Old Candidate Name")
        self.assertEqual(existing_candidate.phone, "old-phone")
        self.assertEqual(len(replaced_sources), 1)

    async def test_new_candidate_application_stores_empty_portfolio_list(self):
        session = FakeSession(None)
        payload = candidate_payload()
        payload["portfolio"] = []

        result, _ = await self.submit(session, payload)

        candidate = next(item for item in session.added if isinstance(item, Candidate))
        application = next(item for item in session.added if isinstance(item, Application))
        self.assertEqual(result["candidate_id"], candidate.id)
        self.assertEqual(candidate.full_name, payload["full_name"])
        self.assertEqual(candidate.email, payload["email"])
        self.assertEqual(application.candidate_snapshot["portfolio"], [])
        self.assertEqual(application.candidate_snapshot["education"], payload["education"])

    async def test_missing_portfolio_rejected_before_database_access(self):
        payload = candidate_payload()
        del payload["portfolio"]

        class NoDatabaseAccess:
            async def get(self, *args):
                raise AssertionError("Database accessed before candidate validation")

        with self.assertRaises(HTTPException) as raised:
            await apply_for_job(
                job_id=7,
                session=NoDatabaseAccess(),
                candidate_data=json.dumps(payload),
                cv_file=None,
            )

        self.assertEqual(raised.exception.status_code, 422)

    async def test_old_education_shape_rejected_without_aliasing(self):
        payload = candidate_payload()
        payload["education"] = [
            {"degree": "BSc", "institution": "University A", "year": "2020"}
        ]

        class NoDatabaseAccess:
            async def get(self, *args):
                raise AssertionError("Database accessed before candidate validation")

        with self.assertRaises(HTTPException) as raised:
            await apply_for_job(
                job_id=7,
                session=NoDatabaseAccess(),
                candidate_data=json.dumps(payload),
                cv_file=None,
            )

        self.assertEqual(raised.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
