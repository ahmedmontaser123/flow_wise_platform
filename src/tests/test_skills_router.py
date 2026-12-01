import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from routes.skills_router import skills_router
from services.skills_catalog_service import SkillsCatalog


class SkillsRouterTests(unittest.TestCase):
    def setUp(self):
        self.app = FastAPI()
        self.app.state.skills_catalog = SkillsCatalog(
            ["Python", "PyTorch", "JavaScript"]
        )
        self.app.include_router(skills_router)

    def test_public_search_returns_matching_skill_names(self):
        with TestClient(self.app) as client:
            response = client.get("/api/skills/search", params={"q": "  PYT "})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), ["Python", "PyTorch"])

    def test_empty_and_unknown_queries_return_empty_list(self):
        with TestClient(self.app) as client:
            empty_response = client.get("/api/skills/search")
            unknown_response = client.get(
                "/api/skills/search", params={"q": "not-in-catalog"}
            )

        self.assertEqual(empty_response.json(), [])
        self.assertEqual(unknown_response.json(), [])

    def test_search_limit_is_capped_by_query_validation(self):
        with TestClient(self.app) as client:
            response = client.get(
                "/api/skills/search", params={"q": "py", "limit": 21}
            )

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
