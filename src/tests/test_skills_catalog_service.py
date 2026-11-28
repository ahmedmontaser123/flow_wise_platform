import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from services.skills_catalog_service import SkillsCatalog


class SkillsCatalogServiceTests(unittest.TestCase):
    def make_workbook(self, path: Path, headers, rows):
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = "Skills"
        worksheet.append(headers)
        for row in rows:
            worksheet.append(row)
        workbook.save(path)
        workbook.close()

    def test_loads_catalog_and_deduplicates_without_losing_display_name(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "skills.xlsx"
            self.make_workbook(
                path,
                ["Title", "Workplace Example"],
                [
                    ["Engineer", " Python "],
                    ["Analyst", "python"],
                    ["Engineer", None],
                    ["Engineer", "SQL"],
                ],
            )

            catalog = SkillsCatalog.from_xlsx(path)

        self.assertEqual(catalog.skills, ("Python", "SQL"))

    def test_search_is_case_insensitive_trimmed_and_prefix_ranked(self):
        catalog = SkillsCatalog(["JavaScript", "Java", "Build tools for Java"])

        self.assertEqual(catalog.search("  jAvA ", limit=2), ["JavaScript", "Java"])

    def test_empty_and_unknown_queries_return_empty_lists(self):
        catalog = SkillsCatalog(["Python"])

        self.assertEqual(catalog.search("  "), [])
        self.assertEqual(catalog.search("unlisted custom skill"), [])

    def test_search_limit_is_applied(self):
        catalog = SkillsCatalog(["Python", "PyTorch", "Pyramid"])

        self.assertEqual(catalog.search("py", limit=2), ["Python", "PyTorch"])

    def test_default_catalog_loads_from_backend_relative_asset_path(self):
        catalog = SkillsCatalog.from_xlsx()

        self.assertIn("Adobe Acrobat", catalog.search("Adobe Acrobat"))

    def test_missing_workbook_has_clear_error(self):
        with self.assertRaisesRegex(FileNotFoundError, "Skills catalog not found"):
            SkillsCatalog.from_xlsx(Path("missing-skills.xlsx"))

    def test_invalid_workbook_has_clear_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.xlsx"
            path.write_text("not an Excel workbook", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "Could not read skills workbook"):
                SkillsCatalog.from_xlsx(path)

    def test_workbook_without_expected_column_has_clear_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wrong-structure.xlsx"
            self.make_workbook(path, ["Title"], [["Engineer"]])

            with self.assertRaisesRegex(ValueError, "Workplace Example"):
                SkillsCatalog.from_xlsx(path)


if __name__ == "__main__":
    unittest.main()
