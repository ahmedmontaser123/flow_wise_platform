import unittest

from helpers.ats_config import LEVELS
from helpers.extract_unmatched import extract_unmatched
from services.ats_service import run_ats
from services.ats_application_service import (
    calculate_final_ats_score,
    normalize_rule_score,
)


class ATSApplicationServiceTests(unittest.TestCase):
    def test_experience_labels_match_flowwise_order(self):
        self.assertEqual(
            LEVELS,
            [
                "Entry Level",
                "Mid Level",
                "Senior Level",
                "Director Level",
                "Executive Level",
            ],
        )

    def test_experience_criterion_reaches_unmatched_llm_input(self):
        rule_result = {
            "criteria": [
                {
                    "key": "experience_level",
                    "field": "Experience level",
                    "required": True,
                    "status": "near_miss",
                    "score": 0.5,
                    "detail": "Mid Level | required: Senior Level (closest)",
                    "match_type": "direct",
                }
            ],
            "missing": [
                {
                    "key": "experience_level",
                    "field": "Experience level",
                    "required": True,
                    "status": "near_miss",
                    "score": 0.5,
                    "detail": "Mid Level | required: Senior Level (closest)",
                    "match_type": "direct",
                }
            ],
        }

        unmatched = extract_unmatched(rule_result)
        llm_ats_input = {
            "rule_based": rule_result,
            "unmatched": unmatched,
        }

        experience_items = [
            item
            for item in llm_ats_input["unmatched"]
            if item.get("key") == "experience_level"
        ]
        self.assertTrue(experience_items)
        self.assertIn(
            "Mid Level",
            experience_items[0]["detail"],
        )

    def test_real_rule_matcher_produces_experience_criterion_for_llm(self):
        rule_result = run_ats(
            {
                "title": "Engineering Manager",
                "description": "Lead engineering teams",
                "experience_level": ["Senior Level", True],
                "skills": [],
            },
            {
                "full_name": "Test Candidate",
                "email": "test@example.com",
                "experience_level": "Mid Level",
                "skills": [],
            },
            cv_text="",
        )

        experience = [
            criterion
            for criterion in rule_result["criteria"]
            if criterion["key"] == "experience_level"
        ]
        self.assertEqual(len(experience), 1)
        self.assertEqual(experience[0]["score"], 0.5)
        self.assertEqual(experience[0]["status"], "near_miss")

        unmatched = extract_unmatched(rule_result)
        llm_ats_input = {
            "rule_based": rule_result,
            "unmatched": unmatched,
        }
        experience_items = [
            item
            for item in llm_ats_input["unmatched"]
            if item.get("key") == "experience_level"
        ]
        self.assertTrue(experience_items)

    def test_combined_score_uses_exact_unrounded_formula(self):
        rule_score = 82.4
        llm_score = 76.25
        expected = rule_score * 0.50 + llm_score * 0.50

        self.assertEqual(
            calculate_final_ats_score(rule_score, llm_score),
            expected,
        )

    def test_unexpected_zero_to_one_rule_score_is_normalized(self):
        self.assertEqual(normalize_rule_score(0.75), 75.0)

    def test_zero_to_one_normalization_does_not_change_over_100(self):
        self.assertEqual(normalize_rule_score(82.4), 82.4)


if __name__ == "__main__":
    unittest.main()
