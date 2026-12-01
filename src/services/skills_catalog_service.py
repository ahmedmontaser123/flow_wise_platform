from pathlib import Path
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException


class SkillsCatalog:
    def __init__(self, skills: list[str]):
        unique_skills = []
        seen = set()
        for value in skills:
            if not isinstance(value, str):
                continue
            display_name = value.strip()
            normalized_name = display_name.casefold()
            if not normalized_name or normalized_name in seen:
                continue
            seen.add(normalized_name)
            unique_skills.append((display_name, normalized_name))

        self._skills = tuple(unique_skills)
        self.skills = tuple(display_name for display_name, _ in unique_skills)

    @classmethod
    def default_workbook_path(cls) -> Path:
        return Path(__file__).resolve().parents[1] / "assets" / "Software Skills.xlsx"

    @classmethod
    def from_xlsx(cls, path: Path | None = None) -> "SkillsCatalog":
        workbook_path = Path(path) if path is not None else cls.default_workbook_path()
        workbook_path = workbook_path.resolve()
        if not workbook_path.is_file():
            raise FileNotFoundError(f"Skills catalog not found: {workbook_path}")

        try:
            workbook = load_workbook(
                workbook_path,
                read_only=True,
                data_only=True,
            )
        except (BadZipFile, InvalidFileException, OSError, ValueError) as error:
            raise ValueError(
                f"Could not read skills workbook '{workbook_path}': {error}"
            ) from error

        skill_values = []
        found_skill_column = False
        try:
            for worksheet in workbook.worksheets:
                header_row = next(
                    worksheet.iter_rows(min_row=1, max_row=1, values_only=True),
                    None,
                )
                if header_row is None:
                    continue
                headers = [
                    str(value).strip() if value is not None else ""
                    for value in header_row
                ]
                if "Workplace Example" not in headers:
                    continue

                found_skill_column = True
                skill_column = headers.index("Workplace Example")
                for row in worksheet.iter_rows(min_row=2, values_only=True):
                    if skill_column < len(row):
                        skill_values.append(row[skill_column])
        except (BadZipFile, InvalidFileException, OSError, ParseError) as error:
            raise ValueError(
                f"Could not read skills workbook '{workbook_path}': {error}"
            ) from error
        finally:
            workbook.close()

        if not found_skill_column:
            raise ValueError(
                f"Skills workbook '{workbook_path}' has no 'Workplace Example' column."
            )

        catalog = cls(skill_values)
        if not catalog.skills:
            raise ValueError(
                f"Skills workbook '{workbook_path}' contains no skill suggestions."
            )
        return catalog

    def search(self, query: str, limit: int = 10) -> list[str]:
        normalized_query = query.strip().casefold()
        if not normalized_query:
            return []

        prefix_matches = []
        other_matches = []
        for display_name, normalized_name in self._skills:
            if normalized_name.startswith(normalized_query):
                if len(prefix_matches) < limit:
                    prefix_matches.append(display_name)
            elif normalized_query in normalized_name and len(other_matches) < limit:
                other_matches.append(display_name)

        return (prefix_matches + other_matches)[:limit]
