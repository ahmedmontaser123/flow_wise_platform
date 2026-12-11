import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import fitz
from fastapi import BackgroundTasks, HTTPException

from models.db.flow_wise.schema.application import Application
from models.db.flow_wise.schema.candidate import Candidate
from models.db.flow_wise.schema.cv_file import CvFile
from models.enums.job_status_enum import JobStatus
from routes.application_router import apply_for_job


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
    def __init__(self, existing_candidate, existing_cv=None):
        self.existing_candidate = existing_candidate
        self.existing_cv = existing_cv
        self.added = []
        self.query_number = 0

    async def get(self, model, item_id):
        return SimpleNamespace(status=JobStatus.PUBLISHED)

    async def execute(self, query):
        self.query_number += 1
        if self.query_number == 1:
            return ScalarResult(self.existing_candidate)
        if self.query_number == 3:
            return ScalarResult(self.existing_cv)
        return ScalarResult(None)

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


class FakeProjectController:
    def __init__(self, project_path):
        self.project_path = project_path

    def get_project_path(self, project_id):
        return self.project_path


def write_staged_pdf(project_path, name="staged.pdf"):
    document = fitz.open()
    document.new_page()
    content = document.tobytes()
    document.close()
    with open(os.path.join(project_path, name), "wb") as staged:
        staged.write(content)


class ApplyCandidateSnapshotTests(unittest.IsolatedAsyncioTestCase):
    async def submit(self, session, payload, file_id="staged.pdf"):
        with tempfile.TemporaryDirectory() as project_path:
            write_staged_pdf(project_path)
            with (
                patch(
                    "controllers.application_controller.get_settings",
                    return_value=SimpleNamespace(CHUNK_SIZE=1024),
                ),
                patch(
                    "controllers.application_controller.ProjectController",
                    return_value=FakeProjectController(project_path),
                ),
            ):
                result = await apply_for_job(
                    job_id=7,
                    background_tasks=BackgroundTasks(),
                    session=session,
                    candidate_data=json.dumps(payload),
                    file_id=file_id,
                )
        return result

    async def test_submission_snapshots_request_without_updating_reused_candidate(self):
        existing_candidate = Candidate(
            id=41,
            full_name="Old Candidate Name",
            email="candidate@example.com",
            phone="old-phone",
        )
        session = FakeSession(existing_candidate)
        payload = candidate_payload()
        result = await self.submit(session, payload)

        application = next(item for item in session.added if isinstance(item, Application))
        new_cv = next(item for item in session.added if isinstance(item, CvFile))
        self.assertEqual(result["application_id"], 61)
        self.assertEqual(application.candidate_snapshot, payload)
        self.assertIsNone(application.full_name_snapshot)
        self.assertEqual(existing_candidate.full_name, "Old Candidate Name")
        self.assertEqual(existing_candidate.phone, "old-phone")
        self.assertTrue(new_cv.file_path.endswith("staged.pdf"))
        self.assertEqual(len(new_cv.file_hash), 64)

    async def test_new_candidate_application_stores_empty_portfolio_list(self):
        session = FakeSession(None)
        payload = candidate_payload()
        payload["portfolio"] = []

        result = await self.submit(session, payload)

        candidate = next(item for item in session.added if isinstance(item, Candidate))
        application = next(item for item in session.added if isinstance(item, Application))
        self.assertEqual(result["candidate_id"], candidate.id)
        self.assertEqual(candidate.full_name, payload["full_name"])
        self.assertEqual(candidate.email, payload["email"])
        self.assertEqual(application.candidate_snapshot["portfolio"], [])
        self.assertEqual(application.candidate_snapshot["education"], payload["education"])

    async def test_existing_cv_with_same_hash_is_reused(self):
        existing_candidate = Candidate(
            id=41,
            full_name="Candidate",
            email="candidate@example.com",
            phone="+123456789",
        )
        existing_cv = CvFile(
            id=77,
            candidate_id=41,
            file_path="old/path.pdf",
            file_hash="a" * 64,
        )
        session = FakeSession(existing_candidate, existing_cv=existing_cv)

        result = await self.submit(session, candidate_payload())

        self.assertEqual(result["cv_file_id"], 77)
        self.assertFalse(any(isinstance(item, CvFile) for item in session.added))

    async def test_unsafe_file_id_is_rejected(self):
        session = FakeSession(None)
        with tempfile.TemporaryDirectory() as project_path:
            with (
                patch(
                    "controllers.application_controller.get_settings",
                    return_value=SimpleNamespace(CHUNK_SIZE=1024),
                ),
                patch(
                    "controllers.application_controller.ProjectController",
                    return_value=FakeProjectController(project_path),
                ),
            ):
                with self.assertRaises(HTTPException) as raised:
                    await apply_for_job(
                        job_id=7,
                        background_tasks=BackgroundTasks(),
                        session=session,
                        candidate_data=json.dumps(candidate_payload()),
                        file_id="../evil.pdf",
                    )

        self.assertEqual(raised.exception.status_code, 400)

    async def test_missing_staged_cv_is_rejected(self):
        session = FakeSession(None)
        with tempfile.TemporaryDirectory() as project_path:
            with (
                patch(
                    "controllers.application_controller.get_settings",
                    return_value=SimpleNamespace(CHUNK_SIZE=1024),
                ),
                patch(
                    "controllers.application_controller.ProjectController",
                    return_value=FakeProjectController(project_path),
                ),
            ):
                with self.assertRaises(HTTPException) as raised:
                    await apply_for_job(
                        job_id=7,
                        background_tasks=BackgroundTasks(),
                        session=session,
                        candidate_data=json.dumps(candidate_payload()),
                        file_id="missing.pdf",
                    )

        self.assertEqual(raised.exception.status_code, 404)

    async def test_missing_portfolio_rejected_before_database_access(self):
        payload = candidate_payload()
        del payload["portfolio"]

        class NoDatabaseAccess:
            async def get(self, *args):
                raise AssertionError("Database accessed before candidate validation")

        with self.assertRaises(HTTPException) as raised:
            await apply_for_job(
                job_id=7,
                background_tasks=BackgroundTasks(),
                session=NoDatabaseAccess(),
                candidate_data=json.dumps(payload),
                file_id="staged.pdf",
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
                background_tasks=BackgroundTasks(),
                session=NoDatabaseAccess(),
                candidate_data=json.dumps(payload),
                file_id="staged.pdf",
            )

        self.assertEqual(raised.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
