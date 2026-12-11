import unittest

from pydantic import ValidationError

from schema.criterion_schema import Criterion


def make_criterion(**overrides):
    data = {
        "key": "years_experience",
        "name": "Years of experience",
        "required": True,
        "score": 1.0,
        "detail": "5 | range 3-10",
    }
    data.update(overrides)
    return Criterion(**data)


class CriterionStatusTests(unittest.TestCase):
    def test_none_score_is_not_provided(self):
        self.assertEqual(make_criterion(score=None).status, "not_provided")

    def test_full_score_is_met(self):
        self.assertEqual(make_criterion(score=1).status, "met")
        self.assertEqual(make_criterion(score=1.0).status, "met")

    def test_partial_score_is_near_miss(self):
        self.assertEqual(make_criterion(score=0.5).status, "near_miss")

    def test_zero_score_is_not_met(self):
        self.assertEqual(make_criterion(score=0.0).status, "not_met")


class CriterionSerializationTests(unittest.TestCase):
    def test_as_dict_matches_ats_output_shape(self):
        criterion = make_criterion(
            note="Above the requested range.",
            match_type="direct",
        )

        self.assertEqual(
            criterion.as_dict(),
            {
                "key": "years_experience",
                "field": "Years of experience",
                "required": True,
                "status": "met",
                "score": 1.0,
                "detail": "5 | range 3-10",
                "match_type": "direct",
            },
        )

    def test_as_dict_omits_note(self):
        self.assertNotIn("note", make_criterion().as_dict())

    def test_status_is_in_model_dump(self):
        self.assertEqual(make_criterion(score=0.5).model_dump()["status"], "near_miss")

    def test_unknown_field_is_rejected(self):
        with self.assertRaises(ValidationError):
            make_criterion(unexpected=True)


if __name__ == "__main__":
    unittest.main()
