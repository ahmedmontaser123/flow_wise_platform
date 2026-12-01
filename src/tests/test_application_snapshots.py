import unittest

from sqlalchemy.dialects.postgresql import JSONB

from models.db.flow_wise.schema.application import Application


class ApplicationSnapshotTests(unittest.TestCase):
    def test_candidate_snapshot_is_nullable_jsonb(self):
        column = Application.__table__.c.candidate_snapshot

        self.assertIsInstance(column.type, JSONB)
        self.assertTrue(column.nullable)

    def test_legacy_snapshot_columns_remain_available(self):
        for name in (
            "full_name_snapshot",
            "email_snapshot",
            "phone_snapshot",
            "education_snapshot",
            "portfolio_snapshot",
        ):
            self.assertIn(name, Application.__table__.c)

    def test_ats_score_remains_nullable(self):
        self.assertTrue(Application.__table__.c.ats_score.nullable)


if __name__ == "__main__":
    unittest.main()
