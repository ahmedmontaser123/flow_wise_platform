from pathlib import Path

import pymupdf


class ATSInputError(ValueError):
    pass


def extract_cv_text(file_path: str | Path) -> str:
    path = Path(file_path)

    if not path.is_file():
        raise ATSInputError("CV file is missing")

    if path.suffix.lower() != ".pdf":
        raise ATSInputError("CV file is not a PDF")

    try:
        with pymupdf.open(path) as pdf:
            text = "\n".join(
                page.get_text()
                for page in pdf
            ).strip()
    except Exception as exc:
        raise ATSInputError("CV PDF could not be read") from exc

    if not text:
        raise ATSInputError("CV PDF contains no extractable text")

    return text
