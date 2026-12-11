import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql

from dependencies import get_current_hr
from models.db.connection_database import get_db_session
from repositories.job_repository import JobRepository
from routes.job_router import job_router
from controllers.hr_member_controller import HRMemberController


class DeleteJobControllerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = AsyncMock()
        self.controller = HRMemberController(self.session)
        # controller.jobs is the JobService; controller.jobs.jobs is its repo.
        self.controller.jobs.jobs.get_for_update = AsyncMock()
        self.controller.jobs.jobs.count_applicants = AsyncMock(return_value=0)
        self.controller.jobs.jobs.delete = AsyncMock()
        self.user = SimpleNamespace(company_id=18, id=7)
        self.job = SimpleNamespace(id=42)

    async def test_deletes_owned_job_and_commits(self):
        self.controller.jobs.jobs.get_for_update.return_value = self.job

        await self.controller.delete_job(self.user, self.job.id)

        self.controller.jobs.jobs.get_for_update.assert_awaited_once_with(18, 42)
        self.controller.jobs.jobs.count_applicants.assert_awaited_once_with(42)
        self.controller.jobs.jobs.delete.assert_awaited_once_with(self.job)
        self.session.commit.assert_awaited_once()

    async def test_missing_or_unowned_job_returns_404(self):
        self.controller.jobs.jobs.get_for_update.return_value = None

        with self.assertRaises(HTTPException) as raised:
            await self.controller.delete_job(self.user, 42)

        self.assertEqual(raised.exception.status_code, 404)
        self.controller.jobs.jobs.get_for_update.assert_awaited_once_with(18, 42)
        self.controller.jobs.jobs.delete.assert_not_awaited()
        self.session.commit.assert_not_awaited()

    async def test_job_with_applications_is_preserved(self):
        self.controller.jobs.jobs.get_for_update.return_value = self.job
        self.controller.jobs.jobs.count_applicants.return_value = 2

        with self.assertRaises(HTTPException) as raised:
            await self.controller.delete_job(self.user, self.job.id)

        self.assertEqual(raised.exception.status_code, 409)
        self.assertIn("applications", raised.exception.detail)
        self.session.rollback.assert_awaited_once()
        self.controller.jobs.jobs.delete.assert_not_awaited()
        self.session.commit.assert_not_awaited()

    async def test_database_integrity_error_is_not_exposed(self):
        from sqlalchemy.exc import IntegrityError

        self.controller.jobs.jobs.get_for_update.return_value = self.job
        self.session.commit.side_effect = IntegrityError(
            "DELETE jobs", {}, Exception("database constraint internals")
        )

        with self.assertRaises(HTTPException) as raised:
            await self.controller.delete_job(self.user, self.job.id)

        self.assertEqual(raised.exception.status_code, 409)
        self.assertNotIn("database constraint internals", raised.exception.detail)
        self.session.rollback.assert_awaited_once()

    async def test_database_error_returns_generic_internal_error(self):
        from sqlalchemy.exc import SQLAlchemyError

        self.controller.jobs.jobs.get_for_update.side_effect = SQLAlchemyError(
            "database connection internals"
        )

        with self.assertRaises(HTTPException) as raised:
            await self.controller.delete_job(self.user, self.job.id)

        self.assertEqual(raised.exception.status_code, 500)
        self.assertEqual(raised.exception.detail, "Unable to delete job.")
        self.assertNotIn("database connection internals", raised.exception.detail)
        self.session.rollback.assert_awaited_once()


class JobRepositoryDeleteScopeTests(unittest.IsolatedAsyncioTestCase):
    async def test_locking_lookup_is_company_scoped(self):
        session = AsyncMock()
        result = SimpleNamespace(scalar_one_or_none=lambda: None)
        session.execute.return_value = result
        repository = JobRepository(session)

        await repository.get_for_update(company_id=18, job_id=42)

        statement = session.execute.await_args.args[0]
        sql = str(statement.compile(dialect=postgresql.dialect()))
        self.assertIn("hr_users.company_id", sql)
        self.assertIn("FOR UPDATE OF jobs", sql)


class DeleteJobRouteTests(unittest.TestCase):
    def setUp(self):
        self.app = FastAPI()
        self.user = SimpleNamespace(company_id=18, id=7, role="member")
        self.session = AsyncMock()

        async def current_user():
            return self.user

        async def get_session():
            yield self.session

        self.app.dependency_overrides[get_current_hr] = current_user
        self.app.dependency_overrides[get_db_session] = get_session
        self.app.include_router(job_router)

    def test_delete_route_returns_204_and_calls_controller(self):
        with patch("routes.job_router.HRMemberController") as controller_type:
            controller = controller_type.return_value
            controller.delete_job = AsyncMock(return_value=None)
            with TestClient(self.app) as client:
                response = client.delete("/api/v1/hr/jobs/42")

        self.assertEqual(response.status_code, 204)
        controller.delete_job.assert_awaited_once_with(self.user, 42)
        self.assertEqual(response.content, b"")

    def test_delete_route_preserves_controller_404_response(self):
        with patch("routes.job_router.HRMemberController") as controller_type:
            controller = controller_type.return_value
            controller.delete_job = AsyncMock(
                side_effect=HTTPException(status_code=404, detail="Job not found")
            )
            with TestClient(self.app) as client:
                response = client.delete("/api/v1/hr/jobs/42")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["detail"], "Job not found")

    def test_delete_route_rejects_non_hr_roles(self):
        self.user.role = "candidate"
        with patch("routes.job_router.HRMemberController") as controller_type:
            with TestClient(self.app) as client:
                response = client.delete("/api/v1/hr/jobs/42")

        self.assertEqual(response.status_code, 403)
        controller_type.assert_not_called()
