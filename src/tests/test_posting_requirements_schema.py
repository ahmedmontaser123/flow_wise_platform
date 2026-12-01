import unittest

from pydantic import ValidationError

from schema.posting_schema import JobRequirementSchema


class JobRequirementSchemaTests(unittest.TestCase):
    def test_skill_duplicates_are_normalized_within_each_category(self):
        schema = JobRequirementSchema.model_validate({
            "skills": [
                [" Python ", False],
                ["python", True],
                ["PYTHON", False],
                ["RAG", False],
                ["rag", False],
            ]
        })
        self.assertEqual(
            schema.model_dump(mode="json")["skills"],
            [["Python", False], ["python", True], ["RAG", False]],
        )

    def test_empty_values_are_normalized(self):
        schema = JobRequirementSchema.model_validate({
            "responsibilities": " ",
            "requirements": "",
            "education": [],
            "skills": [],
        })
        self.assertIsInstance(schema, JobRequirementSchema)

    def test_invalid_responsibilities_type_is_rejected(self):
        with self.assertRaises(ValueError):
            JobRequirementSchema.model_validate({"responsibilities": ["invalid"]})

    def test_invalid_skill_flag_is_rejected(self):
        with self.assertRaises(ValidationError):
            JobRequirementSchema.model_validate({"skills": [["Python", "true"]]})

    def test_education_structure_is_validated(self):
        schema = JobRequirementSchema.model_validate({
            "education": [{
                "degree": ["Bachelor's", True],
                "field_of_study": [
                    [" Computer Science ", True],
                    ["computer science", False],
                ],
            }]
        })
        entry = schema.education[0]
        self.assertEqual(entry.degree, ("Bachelor's", True))
        self.assertEqual(entry.model_dump(mode="json")["field_of_study"], [["Computer Science", True]])


if __name__ == "__main__":
    unittest.main()
